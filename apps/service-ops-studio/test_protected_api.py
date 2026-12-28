"""Real loopback HTTP integration tests for protected role/portal boundaries."""
import http.client
import json
import secrets
import threading
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import app
import auth as A
import engine as E


class Client:
    def __init__(self, port):
        self.port = port
        self.origin = f"http://127.0.0.1:{port}"
        self.cookie = None
        self.csrf = None

    def call(self, method, path, data=None, *, origin=None, csrf=True, cookie=True):
        headers = {}
        if origin is not None:
            headers["Origin"] = origin
        if cookie and self.cookie:
            headers["Cookie"] = self.cookie
        if method == "POST":
            headers["Content-Type"] = "application/json"
            if csrf is True and self.csrf:
                headers["X-Studio-Token"] = self.csrf
            elif isinstance(csrf, str):
                headers["X-Studio-Token"] = csrf
        raw = json.dumps(data).encode() if data is not None else None
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=raw, headers=headers)
            response = conn.getresponse()
            body = json.loads(response.read())
            return response.status, body, dict(response.getheaders())
        finally:
            conn.close()

    def get(self, path, **kwargs):
        return self.call("GET", path, **kwargs)

    def post(self, path, data, **kwargs):
        kwargs.setdefault("origin", self.origin)
        return self.call("POST", path, data, **kwargs)

    def sign_in(self, name, password):
        status, result, headers = self.post("/api/login", {"username": name, "password": password}, csrf=False)
        if status != 200:
            raise AssertionError((status, result))
        if "token" in result or "csrf" in result:
            raise AssertionError("Login leaked session value to JSON")
        self.cookie = headers["Set-Cookie"].split(";", 1)[0]
        status, state, _ = self.get("/api/state")
        if status != 200:
            raise AssertionError((status, state))
        self.csrf = state["token"]
        return state, headers["Set-Cookie"]


class ProtectedApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.passwords = {
            n: secrets.token_urlsafe(24)
            for n in ("admin-user", "operator-user", "approver-user", "viewer-user", "requester-one", "requester-two")
        }
        roles = {
            "operator-user": "operator", "approver-user": "approver", "viewer-user": "viewer",
            "requester-one": "requester", "requester-two": "requester",
        }
        ready = threading.Event()
        cls.error = None

        def run():
            db = E.connect(Path(cls.tmp.name) / "protected.db")
            try:
                store = A.AuthStore(db)
                store.bootstrap_admin("admin-user", cls.passwords["admin-user"])
                for name, role in roles.items():
                    store.create_user(name, cls.passwords[name], role, actor="admin-user")
                cls.server = app.make_server(db, 0, auth_store=store)
                ready.set()
                cls.server.serve_forever()
                cls.server.server_close()
            except Exception as exc:
                cls.error = exc
                ready.set()
            finally:
                db.close()

        cls.thread = threading.Thread(target=run, daemon=True)
        cls.thread.start()
        if not ready.wait(12):
            raise RuntimeError("Protected server startup timed out")
        if cls.error:
            raise cls.error
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(10)
        cls.tmp.cleanup()

    def client(self, name):
        c = Client(self.port)
        c.sign_in(name, self.passwords[name])
        return c

    def ok(self, result):
        status, body, _ = result
        self.assertEqual(status, 200, body)
        return body

    def record(self, client, kind, title, **data):
        return self.ok(client.post("/api/record", {"kind": kind, "title": title, **data}))

    def transition(self, client, row, target):
        return self.ok(client.post("/api/transition", {
            "id":row["id"],"target":target,"version":row["version"],"note":"Synthetic workflow step"
        }))

    def get_record(self, client, ident):
        return next(r for r in self.ok(client.get("/api/state"))["records"] if r["id"] == ident)

    def test_anonymous_login_origin_csrf_and_logout(self):
        c = Client(self.port)
        self.assertEqual(self.ok(c.get("/api/session")), {"protected":True,"authenticated":False})
        self.assertEqual(c.get("/api/state")[0], 401)
        self.assertEqual(c.get("/api/catalog")[0], 401)
        credentials = {"username":"admin-user","password":self.passwords["admin-user"]}
        self.assertEqual(c.post("/api/login", credentials, origin=None, csrf=False)[0], 403)
        self.assertEqual(c.post("/api/login", credentials, origin="https://example.invalid", csrf=False)[0], 403)
        state, cookie = c.sign_in("admin-user", self.passwords["admin-user"])
        self.assertEqual(state["role"], "admin")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        body = {"kind":"incident","title":"Protected CSRF boundary"}
        self.assertEqual(c.post("/api/record", body, csrf=False)[0], 403)
        self.assertEqual(c.post("/api/record", body, csrf=secrets.token_urlsafe(32))[0], 403)
        self.assertEqual(c.post("/api/record", body, origin="https://example.invalid")[0], 403)
        self.assertEqual(c.post("/api/record", body, cookie=False)[0], 401)
        self.ok(c.post("/api/record", body))
        self.ok(c.post("/api/logout", {}))
        self.assertEqual(c.get("/api/state")[0], 401)

    def test_csrf_mismatch_between_sessions(self):
        a = self.client("operator-user")
        b = self.client("operator-user")
        self.assertNotEqual(a.csrf, b.csrf)
        self.assertEqual(a.post("/api/record", {
            "kind":"incident","title":"Cross-session CSRF attempt"
        }, csrf=b.csrf)[0], 403)

    def test_viewer_writes_and_privileged_routes_denied(self):
        v = self.client("viewer-user")
        self.assertEqual(self.ok(v.get("/api/state"))["role"], "viewer")
        self.assertEqual(v.post("/api/record", {"kind":"incident","title":"Denied"})[0], 403)
        self.assertEqual(v.post("/api/edit", {})[0], 403)
        self.assertEqual(v.post("/api/link", {})[0], 403)
        self.assertEqual(v.post("/api/policy", {})[0], 403)
        self.assertEqual(v.post("/api/approval/request", {})[0], 403)
        self.assertEqual(v.post("/api/approval/decide", {})[0], 403)
        self.assertEqual(v.get("/api/users")[0], 403)
        self.assertEqual(v.post("/api/users/create", {})[0], 403)
        self.ok(v.post("/api/assistant", {"agent":"triage"}))

    def test_operator_and_approver_workflow_roles(self):
        operator = self.client("operator-user")
        approver = self.client("approver-user")
        incident = self.record(operator, "incident", "Role gated incident")
        incident = self.transition(operator, incident, "review")
        payload = {"id":incident["id"],"target":"approved","version":incident["version"],"note":"Synthetic approval"}
        self.assertEqual(operator.post("/api/transition", payload)[0], 403)
        self.assertEqual(approver.post("/api/record", {"kind":"incident","title":"Denied"})[0], 403)
        approved = self.ok(approver.post("/api/transition", payload))
        self.assertEqual(approver.post("/api/transition", {
            "id":approved["id"],"target":"in_progress","version":approved["version"],"note":"Denied execution"
        })[0], 403)
        self.assertEqual(self.transition(operator, approved, "in_progress")["status"], "in_progress")

    def test_requester_portal_isolation_and_owner_tamper(self):
        admin = self.client("admin-user")
        first = self.client("requester-one")
        second = self.client("requester-two")
        service = self.record(admin, "service", "Synthetic published service", fields={
            "Service offering":"Fictional published offering", "Service target":"Example only"
        }, description="INTERNAL_TEST_DESCRIPTION")
        service = self.transition(admin, self.transition(admin, service, "review"), "approved")
        draft = self.record(admin, "service", "Synthetic unpublished service", fields={
            "Service offering":"Not offered yet"
        })
        catalog = self.ok(first.get("/api/catalog"))["items"]
        published = next(item for item in catalog if item["id"]==service["id"])
        self.assertNotIn("description", published)
        self.assertNotIn("owner", published)
        self.assertNotIn(draft["id"], {item["id"] for item in catalog})
        self.assertEqual(first.post("/api/catalog/preview", {
            "service_id":draft["id"],"request_text":"Synthetic draft test"
        })[0], 400)
        preview = self.ok(first.post("/api/catalog/preview", {
            "service_id":service["id"],"request_text":"Synthetic request preview"
        }))
        self.assertTrue(preview["requires_confirmation"])
        self.assertEqual(first.post("/api/catalog/submit", {
            "service_id":service["id"],"request_text":"Unconfirmed"
        })[0], 400)
        a = self.ok(first.post("/api/catalog/submit", {
            "service_id":service["id"],"request_text":"First user's fictional request","confirmation":True
        }))["record"]
        b = self.ok(second.post("/api/catalog/submit", {
            "service_id":service["id"],"request_text":"Second user's fictional request","confirmation":True
        }))["record"]
        for requester, own, other in ((first,a,b),(second,b,a)):
            state = self.ok(requester.get("/api/state"))
            self.assertIn(own["id"], {item["id"] for item in state["requests"]})
            self.assertNotIn(other["id"], {item["id"] for item in state["requests"]})
            for private in ("records","metrics","links","audit","agents","modules"):
                self.assertNotIn(private, state)
            for path in (f"/api/impact/{other['id']}", f"/api/change/{other['id']}",
                         f"/api/approval/{other['id']}", "/api/review/operations",
                         "/api/sla", "/api/policy", "/api/risk", "/api/users", "/api/plugins"):
                self.assertEqual(requester.get(path)[0], 403, path)
            for path in ("/api/assistant","/api/chat","/api/orchestrate","/api/record",
                         "/api/edit","/api/link","/api/unlink","/api/transition"):
                self.assertEqual(requester.post(path,{})[0], 403, path)
        tamper = dict(a, fields={**a["fields"],"Requester":"requester-two"})
        self.assertEqual(admin.post("/api/edit", tamper)[0], 403)
        self.assertEqual(admin.post("/api/record", {
            "kind":"request","title":"Forged","fields":{"Requester":"requester-one"}
        })[0], 403)
        # Malformed request fields must be a controlled error, not a crashed handler.
        self.assertEqual(admin.post("/api/record", {
            "kind":"request","title":"Malformed","fields":[]
        })[0], 400)
        self.assertEqual(admin.post("/api/edit", dict(a, fields=None))[0], 400)
        self.assertEqual(self.get_record(admin,a["id"])["fields"]["Requester"],"requester-one")

    def test_cab_cannot_bypass_or_self_vote(self):
        admin = self.client("admin-user")
        operator = self.client("operator-user")
        approver = self.client("approver-user")
        ci = self.record(admin, "ci", "CAB synthetic component")
        start = E.now()+timedelta(days=10)
        end = start+timedelta(hours=1)
        fields = {control:"Synthetic control evidence" for control in E.CONTROLS}
        fields.update({"Recovery deadline":E.iso(end+timedelta(hours=1)),
                       "Proposed change class":"normal"})
        change = self.record(admin, "change", "CAB synthetic change", owner="Synthetic operator",
                             fields=fields, start=E.iso(start), end=E.iso(end))
        self.ok(admin.post("/api/link", {"source":change["id"],"target":ci["id"],"relation":"affects"}))
        change = self.transition(operator, self.get_record(admin,change["id"]), "review")
        target = {"id":change["id"],"target":"approved","version":change["version"],"note":"Attempted approval"}
        self.assertEqual(admin.post("/api/transition",target)[0], 400, "CAB cannot be bypassed")
        self.assertEqual(approver.post("/api/transition",target)[0], 400)
        requested = self.ok(admin.post("/api/approval/request", {
            "id":change["id"],"version":change["version"]
        }))
        vote = {"id":change["id"],"version":change["version"],
                "approval_version":requested["approval"]["version"],"decision":"approve","note":"Synthetic review"}
        self.assertEqual(admin.post("/api/approval/decide", vote)[0], 400, "self-vote denied")
        self.assertEqual(operator.post("/api/approval/decide", vote)[0], 403)
        reviewed = self.ok(approver.post("/api/approval/decide", vote))
        self.assertEqual(reviewed["approval"]["effective_status"],"approved")
        self.assertEqual(operator.post("/api/transition",target)[0], 403)
        approved = self.ok(approver.post("/api/transition",target))
        self.assertEqual(self.transition(operator, approved, "in_progress")["status"], "in_progress")

    def test_admin_reset_revokes_existing_http_session(self):
        admin = self.client("admin-user")
        password = secrets.token_urlsafe(24)
        replacement = secrets.token_urlsafe(24)
        self.ok(admin.post("/api/users/create", {
            "username":"reset-test-user","password":password,"role":"viewer"
        }))
        target = Client(self.port)
        target.sign_in("reset-test-user", password)
        users = self.ok(admin.get("/api/users"))
        row = next(user for user in users if user["username"]=="reset-test-user")
        self.assertEqual(set(row), {"username","role","enabled","created_at"})
        self.ok(admin.post("/api/users/reset", {"username":"reset-test-user","password":replacement}))
        self.assertEqual(target.get("/api/state")[0], 401)
        target.sign_in("reset-test-user", replacement)
        self.ok(admin.post("/api/users/disable", {"username":"reset-test-user"}))
        self.assertEqual(target.get("/api/state")[0], 401)


class ProtectedDowngradeTests(unittest.TestCase):
    def test_protected_db_never_starts_demo_listener(self):
        with TemporaryDirectory() as tmp:
            db = E.connect(Path(tmp) / "protected.db")
            try:
                A.AuthStore(db).bootstrap_admin("synthetic-admin", secrets.token_urlsafe(24))
                self.assertRaisesRegex(ValueError,"Protected database",app.make_server,db,0)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
