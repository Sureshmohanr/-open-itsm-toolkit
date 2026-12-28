"""Regression tests from the v0.1.2 QA/security review.

All data and local test traffic are fictional. Tests require only Python's
standard library; model traffic is mocked and never sent to a real server.
"""
import http.client
import io
import json
import sqlite3
import threading
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import app
import engine as E


class TransactionRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        self.db = E.connect(self.path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def make(self, kind, **kwargs):
        return E.save(self.db, {"kind": kind, "title": "Synthetic example", **kwargs})

    def test_failed_seed_is_atomic_and_retryable(self):
        # The original seed wrote records before its first link was committed.
        # An interrupted seed could therefore leave duplicates on restart.
        with patch.object(E, "link", side_effect=RuntimeError("simulated link failure")):
            with self.assertRaises(RuntimeError):
                E.seed(self.db)
        self.assertEqual(E.list_records(self.db), [])
        self.assertEqual(E.links(self.db), [])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 0)
        self.assertIsNone(self.db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone())
        E.seed(self.db)
        n = len(E.list_records(self.db))
        E.seed(self.db)
        self.assertEqual(len(E.list_records(self.db)), n)

    def test_concurrent_seed_once(self):
        # Each thread starts with its own connection as two local launches might.
        start = threading.Barrier(2, timeout=5)
        errors = []

        def seed_other():
            db = None
            try:
                db = E.connect(self.path)
                start.wait()
                E.seed(db)
            except Exception as exc:
                errors.append(exc)
            finally:
                if db is not None:
                    db.close()

        workers = [threading.Thread(target=seed_other, daemon=True) for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(7)
            self.assertFalse(worker.is_alive(), "seed worker did not finish")
        self.assertEqual(errors, [])
        records = E.list_records(self.db)
        self.assertEqual(len(records), len({r["title"] for r in records}))
        self.assertGreaterEqual(len(records), 24)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM settings WHERE key='seeded'").fetchone()[0], 1)

    def test_nested_save_failure_preserves_outer_transaction(self):
        with E.write_transaction(self.db):
            self.make("incident", title="Before")
            with patch.object(E, "log", side_effect=RuntimeError("audit failure")):
                with self.assertRaises(RuntimeError):
                    self.make("incident", title="Rolled back")
            self.make("incident", title="After")
        self.assertEqual({r["title"] for r in E.list_records(self.db)}, {"Before", "After"})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 2)

    def test_change_relationship_approval_serializes(self):
        # Pause after link protection was checked, before its INSERT. A competing
        # approval from another DB connection must not slip through and permit
        # the formerly validated link to modify the now-controlled record.
        ci = self.make("ci")
        extra_ci = self.make("ci", title="Another managed component")
        start = E.now() + timedelta(days=1)
        end = start + timedelta(hours=1)
        fields = {control: "Synthetic evidence" for control in E.CONTROLS}
        fields["Recovery deadline"] = E.iso(end + timedelta(hours=1))
        change = self.make("change", owner="Synthetic owner", fields=fields,
                           start=E.iso(start), end=E.iso(end))
        E.link(self.db, change["id"], ci["id"], "affects")
        change = E.get(self.db, change["id"])
        change = E.transition(self.db, change["id"], "review", change["version"], "Synthetic review")
        link_checked = threading.Event()
        release_link = threading.Event()
        transition_started = threading.Event()
        transition_finished = threading.Event()
        errors = {}
        original = E._validate_link

        def delayed_link_validation(db, s, t, relation):
            original(db, s, t, relation)
            link_checked.set()
            if not release_link.wait(5):
                raise RuntimeError("test did not release link")

        def link_worker():
            db = E.connect(self.path)
            try:
                E.link(db, change["id"], extra_ci["id"], "affects")
            except Exception as exc:
                errors["link"] = exc
            finally:
                db.close()

        def approval_worker():
            db = E.connect(self.path)
            try:
                transition_started.set()
                E.transition(db, change["id"], "approved", change["version"], "Synthetic approval")
            except Exception as exc:
                errors["approval"] = exc
            finally:
                transition_finished.set()
                db.close()

        linker = threading.Thread(target=link_worker, daemon=True)
        approver = threading.Thread(target=approval_worker, daemon=True)
        with patch.object(E, "_validate_link", side_effect=delayed_link_validation):
            linker.start()
            try:
                self.assertTrue(link_checked.wait(5))
                approver.start()
                self.assertTrue(transition_started.wait(5))
                self.assertFalse(transition_finished.wait(0.15),
                                 "approval escaped while relationship transaction was paused")
            finally:
                release_link.set()
                linker.join(7)
                if approver.ident is not None:
                    approver.join(7)
        self.assertFalse(linker.is_alive())
        self.assertFalse(approver.is_alive())
        self.assertNotIn("link", errors)
        self.assertIsInstance(errors.get("approval"), ValueError)
        self.assertIn("Stale version", str(errors["approval"]))
        latest = E.get(self.db, change["id"])
        self.assertEqual(latest["status"], "review")
        self.assertEqual(latest["version"], change["version"] + 1)

    def test_engine_releases_lock_after_failed_change_protection(self):
        change = self.make("change")
        change = E.transition(self.db, change["id"], "review", change["version"], "Review")
        with self.assertRaises(ValueError):
            E.transition(self.db, change["id"], "approved", change["version"], "Attempt")
        self.assertFalse(self.db.in_transaction)
        # A second writer can proceed instead of being held by the failed check.
        other = E.connect(self.path)
        try:
            row = E.save(other, {"kind":"incident", "title":"Independent synthetic write"})
            self.assertEqual(E.get(self.db, row["id"])["title"], row["title"])
        finally:
            other.close()


class HttpRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        ready = threading.Event()

        def run():
            db = E.connect(Path(self.tmp.name) / "http.db")
            self.server = app.make_server(db, 0)
            ready.set()
            self.server.serve_forever()
            self.server.server_close()
            db.close()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        self.assertTrue(ready.wait(5))
        self.port = self.server.server_port
        self.token = self.request("GET", "/api/state")[1]["token"]

    def tearDown(self):
        self.server.shutdown()
        self.thread.join(5)
        self.tmp.cleanup()

    def request(self, method, target, raw=None, headers=()):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest(method, target, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", f"127.0.0.1:{self.port}")
            for k, v in headers:
                conn.putheader(k, v)
            conn.endheaders(raw)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def post(self, raw, headers=(), length=None, content_type=True):
        standard = [("X-Studio-Token", self.token),
                    ("Content-Length", str(len(raw)) if length is None else length)]
        if content_type:
            standard += [("Content-Type", "application/json")]
        return self.request("POST", "/api/record", raw, standard + list(headers))

    def assert_empty(self):
        self.assertEqual(self.request("GET", "/api/state")[1]["records"], [])

    def test_duplicate_json_keys_nested_and_root(self):
        for raw in (
            b'{"kind":"incident","kind":"change","title":"Demo"}',
            b'{"kind":"incident","title":"Demo","fields":{"Symptoms":"a","Symptoms":"b"}}'
        ):
            self.assertEqual(self.post(raw)[0], 400)
        self.assert_empty()

    def test_duplicate_content_type_rejected(self):
        raw = b'{"kind":"incident","title":"Demo"}'
        self.assertEqual(self.post(raw, [("Content-Type", "text/plain")])[0], 400)
        self.assert_empty()

    def test_transfer_encoding_header_rejected_even_if_empty(self):
        raw = b'{"kind":"incident","title":"Demo"}'
        self.assertEqual(self.post(raw, [("Transfer-Encoding", "")])[0], 400)
        self.assert_empty()

    def test_non_decimal_content_length_rejected(self):
        raw = b'{"kind":"incident","title":"Demo"}'
        self.assertEqual(self.post(raw, length="+" + str(len(raw)))[0], 400)
        self.assert_empty()

    def test_unsupported_content_encoding_rejected(self):
        raw = b'{"kind":"incident","title":"Demo"}'
        self.assertEqual(self.post(raw, [("Content-Encoding", "gzip")])[0], 400)
        self.assert_empty()

    def test_malformed_absolute_target_is_400_and_server_survives(self):
        self.assertEqual(self.request("GET", "http://[broken/")[0], 400)
        self.assertEqual(self.request("GET", "/api/state")[0], 200)

    def test_route_ids_are_decimal(self):
        status, record = self.post(b'{"kind":"incident","title":"Demo"}')
        self.assertEqual(status, 200)
        self.assertEqual(self.request("GET", f"/api/impact/{record['id']}")[0], 200)
        self.assertEqual(self.request("GET", f"/api/impact/+{record['id']}")[0], 400)

    def test_get_database_failure_returns_generic_json(self):
        with patch.object(E, "list_records", side_effect=sqlite3.OperationalError("private-test-path")):
            status, message = self.request("GET", "/api/state")
        self.assertEqual(status, 500)
        self.assertEqual(message, {"error": "Database operation failed"})
        self.assertEqual(self.request("GET", "/api/state")[0], 200)


class OptionalModelRegression(unittest.TestCase):
    def test_oversized_report_rejected_before_network(self):
        opener = Mock()
        with self.assertRaisesRegex(ValueError,"request too large"):
            app.explain_local("synthetic", {"findings":["x" * app.MAX_MODEL_BODY]}, opener)
        opener.open.assert_not_called()

    def test_oversized_response_rejected(self):
        opener = Mock()
        opener.open.return_value = io.BytesIO(b"x" * 65537)
        with self.assertRaisesRegex(ValueError, "response too large"):
            app.explain_local("synthetic", {"findings":["Synthetic finding"]}, opener)


if __name__ == "__main__":
    unittest.main(verbosity=2)
