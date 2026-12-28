"""Negative and functional tests for opt-in loopback account protection."""
import secrets
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import auth
import engine as E


class Clock:
    def __init__(self):
        self.value = 1000

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class AuthStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.path = Path(self.tmp.name) / "accounts.db"
        self.db = E.connect(self.path)
        self.clock = Clock()
        self.password = secrets.token_urlsafe(24)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def store(self, seconds=auth.DEFAULT_SESSION_SECONDS):
        return auth.AuthStore(self.db, session_seconds=seconds, clock=self.clock)

    def initial(self):
        store = self.store()
        store.bootstrap_admin("SyntheticAdmin", self.password)
        return store

    def test_opt_in_and_marker_survives_restart(self):
        self.assertFalse(auth.is_protected(self.db))
        store = self.store()
        self.assertTrue(auth.is_protected(self.db))
        self.assertFalse(store.has_users(), "no default accounts")
        self.db.close()
        self.db = E.connect(self.path)
        self.assertTrue(auth.is_protected(self.db))
        # Presence of security tables is a fail-closed fallback if the marker
        # was removed by mistake in local maintenance.
        with self.db:
            self.db.execute("DELETE FROM settings WHERE key='auth_enabled'")
        self.assertTrue(auth.is_protected(self.db))

    def test_first_admin_only_and_role_validation(self):
        store = self.store()
        with self.assertRaisesRegex(ValueError, "Initial administrator"):
            store.create_user("SyntheticViewer", self.password, "viewer")
        created = store.bootstrap_admin("SyntheticAdmin", self.password)
        self.assertEqual(created["role"], "admin")
        self.assertEqual(created["username"], "syntheticadmin")
        self.assertTrue(created["enabled"])
        with self.assertRaisesRegex(ValueError, "already exists"):
            store.bootstrap_admin("ReplacementAdmin", self.password)
        with self.assertRaisesRegex(ValueError, "Unknown role"):
            store.create_user("ExampleUser", self.password, "superuser")
        with self.assertRaisesRegex(ValueError, "already exists"):
            store.create_user("SYNTHETICADMIN", self.password, "viewer")

    def test_hashes_salted_and_never_in_public_user_projection(self):
        store = self.initial()
        store.create_user("ExampleOperator", self.password, "operator", actor="SyntheticAdmin")
        saved = self.db.execute(
            "SELECT salt,password_hash,iterations FROM auth_users ORDER BY username"
        ).fetchall()
        self.assertEqual(len(saved), 2)
        self.assertNotEqual(saved[0][0], saved[1][0])
        self.assertNotEqual(saved[0][1], saved[1][1])
        for salt, digest, iterations in saved:
            self.assertEqual(len(salt), 16)
            self.assertEqual(len(digest), 32)
            self.assertEqual(iterations, 600_000)
            self.assertNotIn(self.password.encode(), digest)
        public = store.list_users()
        self.assertEqual(len(public), 2)
        for user in public:
            self.assertEqual(set(user), {"username", "role", "enabled", "created_at"})
        history = [r[0] for r in self.db.execute("SELECT detail FROM audit")]
        self.assertTrue(any("syntheticadmin" in r for r in history))
        self.assertFalse(any(self.password in r for r in history))

    def test_login_session_token_hash_and_logout(self):
        store = self.initial()
        result = store.login("SYNTHETICADMIN", self.password)
        self.assertEqual(result["username"], "syntheticadmin")
        self.assertEqual(result["role"], "admin")
        self.assertEqual(store.session(result["token"])["csrf"], result["csrf"])
        saved = self.db.execute("SELECT token_hash FROM auth_sessions").fetchone()[0]
        self.assertEqual(len(saved), 32)
        self.assertNotEqual(saved, result["token"].encode())
        for bogus in (None, 1, "abc", secrets.token_urlsafe(32)):
            self.assertIsNone(store.session(bogus))
        store.logout(result["token"])
        self.assertIsNone(store.session(result["token"]))
        store.logout(result["token"])  # idempotent

    def test_session_expiry_and_per_session_csrf(self):
        store = self.store(seconds=10)
        store.bootstrap_admin("SyntheticAdmin", self.password)
        first = store.login("SyntheticAdmin", self.password)
        second = store.login("SyntheticAdmin", self.password)
        self.assertNotEqual(first["token"], second["token"])
        self.assertNotEqual(first["csrf"], second["csrf"])
        self.assertTrue(auth.valid_csrf(store.session(first["token"]), first["csrf"]))
        self.assertFalse(auth.valid_csrf(store.session(first["token"]), second["csrf"]))
        self.assertFalse(auth.valid_csrf(store.session(first["token"]), None))
        self.clock.advance(9)
        self.assertIsNotNone(store.session(first["token"]))
        self.clock.advance(1)
        self.assertIsNone(store.session(first["token"]))
        self.assertIsNone(store.session(second["token"]))

    def test_generic_invalid_credentials_and_throttle(self):
        store = self.initial()
        wrong = secrets.token_urlsafe(24)
        with self.assertRaises(auth.AuthenticationError) as absent:
            store.login("AbsentAccount", wrong)
        with self.assertRaises(auth.AuthenticationError) as bad:
            store.login("SyntheticAdmin", wrong)
        self.assertEqual(str(absent.exception), str(bad.exception))
        self.assertEqual(absent.exception.code, 401)
        # Invalid password input is also counted; no unbounded PBKDF2 attempts.
        for _ in range(auth.MAX_FAILURES - 2):
            with self.assertRaises(auth.AuthenticationError):
                store.login("SyntheticAdmin", "short")
        with self.assertRaises(auth.RateLimitError) as limited:
            store.login("SyntheticAdmin", self.password)
        self.assertEqual(limited.exception.code, 429)
        self.clock.advance(auth.RATE_WINDOW_SECONDS)
        self.assertEqual(store.login("SyntheticAdmin", self.password)["role"], "admin")

    def test_disable_and_reenable_revokes_sessions(self):
        store = self.initial()
        store.create_user("ExampleViewer", self.password, "viewer", actor="SyntheticAdmin")
        first = store.login("ExampleViewer", self.password)
        second = store.login("ExampleViewer", self.password)
        self.assertFalse(store.disable_user("ExampleViewer", actor="SyntheticAdmin")["enabled"])
        self.assertIsNone(store.session(first["token"]))
        self.assertIsNone(store.session(second["token"]))
        with self.assertRaisesRegex(auth.AuthenticationError, "Invalid credentials"):
            store.login("ExampleViewer", self.password)
        self.assertTrue(store.enable_user("ExampleViewer", actor="SyntheticAdmin")["enabled"])
        self.assertIsNone(store.session(first["token"]))
        self.assertEqual(store.login("ExampleViewer", self.password)["role"], "viewer")

    def test_last_admin_guard(self):
        store = self.initial()
        with self.assertRaisesRegex(ValueError, "last active administrator"):
            store.disable_user("SyntheticAdmin")
        store.create_user("BackupAdmin", self.password, "admin")
        self.assertFalse(store.disable_user("SyntheticAdmin")["enabled"])
        with self.assertRaisesRegex(ValueError, "last active administrator"):
            store.disable_user("BackupAdmin")

    def test_password_reset_revokes_sessions(self):
        store = self.initial()
        first = store.login("SyntheticAdmin", self.password)
        replacement = secrets.token_urlsafe(24)
        store.reset_password("SyntheticAdmin", replacement, actor="SyntheticAdmin")
        self.assertIsNone(store.session(first["token"]))
        with self.assertRaisesRegex(auth.AuthenticationError, "Invalid credentials"):
            store.login("SyntheticAdmin", self.password)
        self.assertEqual(store.login("SyntheticAdmin", replacement)["role"], "admin")

    def test_session_lookup_checks_current_role_and_enabled(self):
        store = self.initial()
        store.create_user("ExampleOperator", self.password, "operator")
        result = store.login("ExampleOperator", self.password)
        # Simulate out-of-band authorized account maintenance.
        with self.db:
            self.db.execute("UPDATE auth_users SET role='viewer' WHERE username='exampleoperator'")
        self.assertEqual(store.session(result["token"])["role"], "viewer")
        with self.db:
            self.db.execute("UPDATE auth_users SET enabled=0 WHERE username='exampleoperator'")
        self.assertIsNone(store.session(result["token"]))

    def test_input_boundaries(self):
        store = self.store()
        for username in (None, [], "ab", "a b", "example/evil", "éxample", "x"*65):
            with self.subTest(username=username), self.assertRaises(ValueError):
                store.bootstrap_admin(username, self.password)
        for password in (None, [], "short", "x"*1025, "validprefix\x00suffix", "validprefix\ud800suffix"):
            with self.subTest(password=repr(password)), self.assertRaises(ValueError):
                store.bootstrap_admin("SyntheticAdmin", password)
        self.assertFalse(store.has_users())


class PolicyTests(unittest.TestCase):
    def test_requester_isolated(self):
        for action in ("catalog", "request", "my_requests"):
            self.assertTrue(auth.allowed("requester", action))
        for action in ("read", "assistant", "record", "edit", "link", "unlink", "transition", "users"):
            self.assertFalse(auth.allowed("requester", action, "approved"))

    def test_reader_advisory_only(self):
        self.assertTrue(auth.allowed("viewer", "read"))
        self.assertTrue(auth.allowed("viewer", "assistant"))
        for action in ("record", "edit", "link", "unlink", "transition", "users"):
            self.assertFalse(auth.allowed("viewer", action, "review"))

    def test_operator_and_approver_separate(self):
        self.assertTrue(auth.allowed("operator", "record"))
        self.assertTrue(auth.allowed("operator", "transition", "in_progress"))
        self.assertFalse(auth.allowed("operator", "transition", "approved"))
        self.assertFalse(auth.allowed("operator", "users"))
        self.assertTrue(auth.allowed("approver", "transition", "approved"))
        self.assertTrue(auth.allowed("approver", "transition", "review"))
        self.assertFalse(auth.allowed("approver", "transition", "in_progress"))
        self.assertFalse(auth.allowed("approver", "edit"))

    def test_unknown_policy_denies_even_admin(self):
        self.assertTrue(auth.allowed("admin", "users"))
        self.assertFalse(auth.allowed("admin", "undefined"))
        self.assertFalse(auth.allowed("admin", "transition", "invented"))
        self.assertFalse(auth.allowed("unknown", "read"))
        self.assertFalse(auth.allowed([], "read"))
        self.assertFalse(auth.allowed("admin", [], None))

    def test_cookies_and_csrf_fail_closed(self):
        token = secrets.token_urlsafe(32)
        another = secrets.token_urlsafe(32)
        self.assertEqual(auth.parse_cookie(f"other=x; studio_session={token}"), token)
        self.assertEqual(auth.parse_cookie([f"studio_session={token}"]), token)
        self.assertIsNone(auth.parse_cookie([f"studio_session={token}", "other=x"]))
        self.assertIsNone(auth.parse_cookie(f"studio_session={token}; studio_session={another}"))
        for cookie in (None, "", "studio_session", "studio_session=wrong", f'studio_session="{token}"'):
            self.assertIsNone(auth.parse_cookie(cookie))
        header = auth.session_cookie(token)
        self.assertIn("HttpOnly", header)
        self.assertIn("SameSite=Strict", header)
        self.assertIn("Path=/", header)
        self.assertNotIn("Secure", header)  # intentionally HTTP loopback, not TLS
        self.assertIn("Max-Age=0", auth.clear_cookie())
        self.assertFalse(auth.valid_csrf(None, token))
        self.assertFalse(auth.valid_csrf({"csrf": token}, another))
        self.assertFalse(auth.valid_csrf({"csrf": token}, [token]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
