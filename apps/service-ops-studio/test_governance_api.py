"""Real loopback HTTP integration tests for the governance workflow and roles."""
import http.client
import json
from pathlib import Path
import queue
import secrets
from tempfile import TemporaryDirectory
import threading
import unittest

import app
import auth
import engine as E


# Exact default examples shown in the browser's JSON editors.
SAMPLE_MANIFEST = {
    "id": "example-review", "name": "Example review integration", "version": "1.0.0",
    "capabilities": ["records.read"], "description": "Fictional interface manifest",
}


def ci_payload(title="Fictional workstation"):
    return {"records": [{"ref": "sample-ci", "kind": "ci", "title": title,
                        "owner": "Demo operator", "fields": {"CI class": "Workstation",
                                                                     "Criticality": "Low",
                                                                     "Environment": "Training"}}], "links": []}


class ServerFixture:
    """Use the same HTTPServer and SQLite thread ownership as production CLI."""
    protected = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.password = secrets.token_urlsafe(24)
        available = queue.Queue()

        def run():
            db = None
            server = None
            try:
                db = E.connect(Path(cls.tmp.name) / "fixture.db")
                auth_store = None
                if cls.protected:
                    auth_store = auth.AuthStore(db)
                    auth_store.bootstrap_admin("admin1", cls.password)
                    for role in ("operator", "approver", "viewer", "requester"):
                        auth_store.create_user(role + "1", cls.password, role, actor="admin1")
                server = app.make_server(db, 0, auth_store=auth_store)
                available.put(server)
                server.serve_forever(poll_interval=0.05)
            except BaseException as exc:
                available.put(exc)
            finally:
                if server:
                    server.server_close()
                if db:
                    db.close()

        cls.thread = threading.Thread(target=run, daemon=True)
        cls.thread.start()
        cls.server = available.get(timeout=10)
        if isinstance(cls.server, BaseException):
            raise cls.server
        cls.addClassCleanup(cls.stop_server)
        cls.origin = f"http://127.0.0.1:{cls.server.server_port}"
        cls.sessions = {}
        if cls.protected:
            for role in ("admin", "operator", "approver", "viewer", "requester"):
                code, user, headers = cls.request("/api/login", {"username": role + "1", "password": cls.password})
                if code != 200:
                    raise AssertionError(user)
                cookie = headers["Set-Cookie"].split(";", 1)[0]
                cls.sessions[role] = {"Cookie": cookie}
                code, state, _ = cls.request("/api/state", role=role)
                if code != 200 or state["role"] != role:
                    raise AssertionError(state)
                cls.sessions[role]["X-Studio-Token"] = state["token"]
        else:
            code, state, _ = cls.request("/api/state")
            if code != 200:
                raise AssertionError(state)
            cls.sessions["demo"] = {"X-Studio-Token": state["token"]}

    @classmethod
    def stop_server(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)

    @classmethod
    def request(cls, path, body=None, role=None, **extra):
        headers = {"Origin": cls.origin, **cls.sessions.get(role, {}), **extra}
        encoded = None if body is None else json.dumps(body).encode("utf-8")
        if encoded is not None:
            headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection("127.0.0.1", cls.server.server_port, timeout=5)
        try:
            connection.request("GET" if body is None else "POST", path, encoded, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read()), dict(response.getheaders())
        finally:
            connection.close()

    def check(self, expected, path, body=None, role=None, **extra):
        code, output, _ = self.request(path, body, role, **extra)
        self.assertEqual(code, expected, (path, output))
        return output

    def post(self, path, body, role="demo", expected=200):
        return self.check(expected, path, body, role)

    def state(self, role="demo"):
        return self.check(200, "/api/state", role=role)

    def policy(self, role="demo"):
        return self.check(200, "/api/policy", role=role)

    def record(self, title, role="demo", **fields):
        return self.post("/api/record", {"kind": "release", "title": title, "fields": fields}, role)

    def transition(self, record, target, role, expected=200):
        return self.post("/api/transition", {"id": record["id"], "version": record["version"],
                                            "target": target, "note": "Fictional workflow test"}, role, expected)

    def approval(self, record, role):
        return self.check(200, f"/api/approval/{record['id']}", role=role)


class DemoGovernanceHTTPTests(ServerFixture, unittest.TestCase):
    def test_policy_designer_full_module_shape_and_validation(self):
        old = self.policy()
        modules = self.state()["modules"]
        complete_gates = {
            kind: old["policy"]["gates"].get(kind, {"cab_required": False, "required_fields": []})
            for kind in modules
        }
        proposed = {"cab_quorum": 5, "gates": complete_gates}
        saved = self.post("/api/policy", {"version": old["version"], "policy": proposed})
        self.assertEqual(saved["policy"], proposed)
        self.assertEqual(saved["version"], old["version"] + 1)
        self.assertEqual(saved["updated_by"], "demo-local")
        self.post("/api/policy", {"version": old["version"], "policy": proposed}, expected=400)
        for invalid in (0, 6, True, 2.5):
            self.post("/api/policy", {"version": saved["version"], "policy": {**proposed, "cab_quorum": invalid}}, expected=400)
        self.assertEqual(saved, self.policy())

    def test_sample_cmdb_import_preview_and_commit(self):
        payload = ci_payload()
        before = self.state()
        preview = self.post("/api/cmdb/preview", {"payload": payload})
        self.assertTrue(preview["ready"], preview)
        self.assertEqual(self.state()["records"], before["records"])
        self.assertEqual(self.state()["audit"], before["audit"])
        self.post("/api/cmdb/commit", {"payload": ci_payload("Changed workstation"), "preview_digest": preview["preview_digest"]}, expected=400)
        result = self.post("/api/cmdb/commit", {"payload": payload, "preview_digest": preview["preview_digest"]})
        item = next(r for r in self.state()["records"] if r["id"] == result["record_ids"]["sample-ci"])
        self.assertEqual(item["title"], payload["records"][0]["title"])
        self.assertEqual(item["fields"], payload["records"][0]["fields"])
        self.assertFalse(self.post("/api/cmdb/preview", {"payload": payload})["ready"])
        self.post("/api/cmdb/commit", {"payload": payload, "preview_digest": preview["preview_digest"]}, expected=400)

    def test_plugin_manifest_is_data_only_and_duplicate_rejected(self):
        before = self.state()["records"]
        result = self.post("/api/plugins/register", {"manifest": SAMPLE_MANIFEST})
        self.assertEqual(result["manifest"], SAMPLE_MANIFEST)
        self.assertEqual(self.check(200, "/api/plugins")["manifests"], [SAMPLE_MANIFEST])
        self.post("/api/plugins/register", {"manifest": SAMPLE_MANIFEST}, expected=400)
        for unsafe in ({"entrypoint": "unsafe.py"}, {"url": "https://example.invalid"}, {"secret": "fictional"}, {"capabilities": ["records.write"]}):
            self.post("/api/plugins/register", {"manifest": {**SAMPLE_MANIFEST, "id": "invalid-example", **unsafe}}, expected=400)
        self.assertEqual(self.state()["records"], before)
        self.assertEqual(self.check(200, "/api/plugins")["manifests"], [SAMPLE_MANIFEST])

    def test_demo_cannot_claim_human_cab_and_remains_compatible(self):
        r = self.transition(self.record("Demonstration release"), "review", "demo")
        self.assertIsNone(self.approval(r, "demo")["approval"])
        self.post("/api/approval/request", {"id": r["id"], "version": r["version"]}, expected=403)
        self.post("/api/approval/decide", {"id": r["id"], "version": r["version"], "approval_version": 1,
                                           "decision": "approve", "note": "Fictional"}, expected=403)
        self.assertEqual(self.transition(r, "approved", "demo")["status"], "approved")


class ProtectedGovernanceHTTPTests(ServerFixture, unittest.TestCase):
    protected = True

    def configure_release_gate(self, quorum=1):
        old = self.policy("admin")
        policy = {"cab_quorum": quorum, "gates": {"release": {"cab_required": True, "required_fields": ["Acceptance"]}}}
        return self.post("/api/policy", {"policy": policy, "version": old["version"], "actor": "spoofed"}, "admin")

    def test_authorization_matrix_and_cross_origin_csrf(self):
        previous_manifests = self.check(200, "/api/plugins", role="viewer")["manifests"]
        for path in ("/api/policy", "/api/plugins", "/api/approval/1"):
            self.check(401, path)
            self.check(403, path, role="requester")
        for role in ("operator", "approver", "viewer"):
            p = self.policy(role)
            self.post("/api/policy", {"policy": p["policy"], "version": p["version"]}, role, 403)
            self.post("/api/plugins/register", {"manifest": SAMPLE_MANIFEST}, role, 403)
            self.post("/api/cmdb/commit", {}, role, 403)
        self.post("/api/cmdb/preview", {"payload": ci_payload("Private sample")}, "viewer", 403)
        self.post("/api/cmdb/preview", {"payload": ci_payload("Private sample")}, "requester", 403)
        self.check(403, "/api/plugins/register", {"manifest": SAMPLE_MANIFEST}, role="admin", **{"X-Studio-Token": "wrong"})
        self.check(403, "/api/plugins", role="admin", Origin="https://example.invalid")
        self.assertEqual(self.check(200, "/api/plugins", role="viewer")["manifests"], previous_manifests)

    def test_protected_cab_evidence_identity_quorum_and_transition(self):
        p = self.configure_release_gate(2)
        self.assertEqual(p["updated_by"], "admin1")
        r = self.transition(self.record("Protected release missing acceptance", "operator"), "review", "operator")
        a = self.approval(r, "viewer")
        self.assertEqual(a["missing_fields"], ["Acceptance"])
        self.post("/api/approval/request", {"id": r["id"], "version": r["version"]}, "operator", 400)
        self.transition(r, "approved", "approver", 400)
        r = self.transition(self.record("Protected release ready", "operator", Acceptance="Fictional acceptance"), "review", "operator")
        req = {"id": r["id"], "version": r["version"], "actor": "forged"}
        self.transition(r, "approved", "operator", 403)
        self.transition(r, "approved", "approver", 400)
        self.post("/api/approval/request", req, "viewer", 403)
        # Admin makes the request, cannot self-vote, and cannot impersonate another user.
        a = self.post("/api/approval/request", req, "admin")["approval"]
        self.assertEqual(a["requested_by"], "admin1")
        vote = {**req, "approval_version": a["version"], "decision": "approve", "note": "Fictional review"}
        self.post("/api/approval/decide", vote, "admin", 400)
        self.post("/api/approval/decide", vote, "operator", 403)
        a = self.post("/api/approval/decide", vote, "approver")["approval"]
        self.assertEqual(a["effective_status"], "pending")
        self.assertEqual(a["votes"][0]["reviewer"], "approver1")
        self.post("/api/approval/decide", {**vote, "approval_version": a["version"]}, "approver", 400)
        self.transition(r, "approved", "approver", 400)
        # Add another distinct reviewer through the real protected user API.
        self.post("/api/users/create", {"username": "approver2", "password": self.password, "role": "approver"}, "admin")
        code, _, headers = self.request("/api/login", {"username": "approver2", "password": self.password})
        self.assertEqual(code, 200)
        self.sessions["approver2"] = {"Cookie": headers["Set-Cookie"].split(";", 1)[0]}
        self.sessions["approver2"]["X-Studio-Token"] = self.state("approver2")["token"]
        a = self.post("/api/approval/decide", {**vote, "approval_version": a["version"]}, "approver2")["approval"]
        self.assertEqual(a["effective_status"], "approved")
        approved = self.transition(r, "approved", "approver")
        implementing = self.transition(approved, "in_progress", "operator")
        self.assertEqual(implementing["status"], "in_progress")
        # Reopen into review directly, not via a fictitious closure. Old CAB
        # evidence must not authorize another implementation.
        resolved = self.transition(implementing, "resolved", "operator")
        self.transition(resolved, "in_progress", "operator", 400)
        review = self.transition(resolved, "review", "operator")
        self.assertEqual(self.approval(review, "viewer")["approval"]["effective_status"], "stale")
        self.transition(review, "approved", "approver", 400)
        fresh = self.post("/api/approval/request", {"id": review["id"], "version": review["version"]}, "operator")["approval"]
        self.assertEqual(fresh["effective_status"], "pending")
        self.assertGreater(fresh["version"], a["version"])

    def test_protected_import_operator_preview_admin_commit_and_actor(self):
        payload = ci_payload("Protected synthetic CI")
        before = self.state("viewer")
        preview = self.post("/api/cmdb/preview", {"payload": payload}, "operator")
        self.assertTrue(preview["ready"])
        self.assertEqual(before["records"], self.state("viewer")["records"])
        self.assertEqual(before["audit"], self.state("viewer")["audit"])
        body = {"payload": payload, "preview_digest": preview["preview_digest"], "actor": "spoofed"}
        self.post("/api/cmdb/commit", body, "operator", 403)
        self.post("/api/cmdb/commit", body, "admin")
        audit = self.state("viewer")["audit"]
        events = [e["detail"] for e in audit if e["action"] == "cmdb_import"]
        self.assertIn("CMDB import by admin1: 1 records, 0 links", events)

    def test_protected_plugin_registration_authorized_and_audited(self):
        manifest = {**SAMPLE_MANIFEST, "id": "protected-example"}
        body = {"manifest": manifest, "actor": "spoofed"}
        self.post("/api/plugins/register", body, "operator", 403)
        result = self.post("/api/plugins/register", body, "admin")
        self.assertEqual(result["manifest"], manifest)
        self.assertIn(manifest, self.check(200, "/api/plugins", role="viewer")["manifests"])
        audit = self.state("viewer")["audit"]
        self.assertIn("Registered declarative manifest protected-example by admin1",
                      [e["detail"] for e in audit if e["action"] == "plugin_manifest"])
        self.post("/api/plugins/register", body, "admin", 400)

    def test_protected_policy_revision_invalidates_approval(self):
        self.configure_release_gate()
        r = self.transition(self.record("Protected stale-policy release", "operator", Acceptance="Synthetic"), "review", "operator")
        req = {"id": r["id"], "version": r["version"]}
        a = self.post("/api/approval/request", req, "operator")["approval"]
        self.post("/api/approval/decide", {**req, "approval_version": a["version"], "decision": "approve", "note": "Synthetic"}, "approver")
        approved = self.transition(r, "approved", "approver")
        self.configure_release_gate()
        self.assertEqual(self.approval(approved, "viewer")["approval"]["effective_status"], "stale")
        self.transition(approved, "in_progress", "operator", 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
