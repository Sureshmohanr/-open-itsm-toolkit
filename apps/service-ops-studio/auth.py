"""Opt-in local, single-instance account and session protection.

This module is not a remote identity provider or production security boundary.
The HTTP layer must enforce a loopback listener, exact Host/Origin checks,
session cookies and per-session CSRF on every protected mutation. Database and
local OS permissions are still required. No default users or passwords exist.
"""
import hashlib
import hmac
import re
import secrets
import time
from collections import deque

import engine as E

ROLES = ("admin", "operator", "approver", "viewer", "requester")
SESSION_COOKIE_NAME = "studio_session"
DEFAULT_SESSION_SECONDS = 8 * 60 * 60
PBKDF2_ITERATIONS = 600_000
MAX_PASSWORD_BYTES = 1024
MIN_PASSWORD_CHARS = 12
MAX_FAILURES = 8
RATE_WINDOW_SECONDS = 60
_USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,63}\Z", re.ASCII)
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z", re.ASCII)
_KNOWN_ACTIONS = {
    "read", "assistant", "record", "edit", "link", "unlink", "transition",
    "users", "catalog", "request", "my_requests",
}


class AuthenticationError(ValueError):
    """Generic credential failure; does not reveal whether an account exists."""
    code = 401


class RateLimitError(AuthenticationError):
    """Temporary process-wide login throttle for the local instance."""
    code = 429


def normalize_username(username):
    if not isinstance(username, str) or not _USERNAME.fullmatch(username):
        raise ValueError("Username must use 3–64 ASCII letters, digits, dots, underscores or hyphens")
    return username.lower()


def _password_bytes(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_CHARS or "\x00" in password:
        raise ValueError("Use a password of at least 12 characters, without NUL")
    try:
        raw = password.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid password text") from exc
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")
    return raw


def _derive(raw, salt, iterations=PBKDF2_ITERATIONS):
    return hashlib.pbkdf2_hmac("sha256", raw, salt, iterations, dklen=32)


def _new_password(password):
    raw = _password_bytes(password)
    salt = secrets.token_bytes(16)
    return salt, _derive(raw, salt)


def _valid_token(token):
    return isinstance(token, str) and _TOKEN.fullmatch(token) is not None


def _token_hash(token):
    return hashlib.sha256(token.encode("ascii")).digest()


def is_protected(db):
    """Fail closed on a persisted marker or the existence of auth tables.

    Opening a previously protected database in demo mode would otherwise
    bypass account protection. This check never creates account tables.
    """
    table_names = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('auth_users','auth_sessions','settings')"
    )}
    if "auth_users" in table_names or "auth_sessions" in table_names:
        return True
    return "settings" in table_names and db.execute(
        "SELECT 1 FROM settings WHERE key='auth_enabled'"
    ).fetchone() is not None


def allowed(role, action, target=None):
    """Deny unknown actions and enforce separate operator/approver permissions.

    The requester role is deliberately isolated from the ordinary read API.
    Its catalog and own-request routes must also perform owner filtering at
    the HTTP/data layer. This is role policy, not object-level authorization.
    """
    if not isinstance(role, str) or role not in ROLES:
        return False
    if not isinstance(action, str) or action not in _KNOWN_ACTIONS:
        return False
    if role == "requester":
        return action in ("catalog", "request", "my_requests")
    if action == "transition":
        if not isinstance(target, str) or target not in E.STATES:
            return False
        if role == "admin":
            return True
        if role == "operator":
            return target in ("open", "review", "in_progress", "resolved", "closed")
        if role == "approver":
            return target in ("open", "review", "approved")
        return False
    if role == "admin":
        return True
    if action in ("read", "assistant", "catalog", "my_requests"):
        return True
    return role == "operator" and action in ("record", "edit", "link", "unlink", "request")


def parse_cookie(cookie_header):
    """Extract exactly one well-formed session token; reject ambiguity.

    Accept a header string or the result of HTTPMessage.get_all("Cookie").
    Extra unrelated cookies are ignored; duplicate session cookies or duplicate
    Cookie headers fail closed. Quoted or percent-encoded tokens are not valid.
    """
    if isinstance(cookie_header, (list, tuple)):
        if len(cookie_header) != 1:
            return None
        cookie_header = cookie_header[0]
    if not isinstance(cookie_header, str) or len(cookie_header) > 8192:
        return None
    found = []
    for part in cookie_header.split(";"):
        name, separator, value = part.strip().partition("=")
        if name.strip() == SESSION_COOKIE_NAME:
            if not separator:
                return None
            found.append(value.strip())
    if len(found) != 1 or not _valid_token(found[0]):
        return None
    return found[0]


def session_cookie(token, max_age=DEFAULT_SESSION_SECONDS):
    """HTTP-only loopback cookie. Secure requires TLS, not provided here."""
    if not _valid_token(token) or type(max_age) is not int or not 1 <= max_age <= 86_400:
        raise ValueError("Invalid session cookie")
    return (
        f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; "
        f"SameSite=Strict; Max-Age={max_age}"
    )


def clear_cookie():
    return f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"


def valid_csrf(session, supplied):
    if not isinstance(session, dict) or not _valid_token(supplied):
        return False
    expected = session.get("csrf")
    return _valid_token(expected) and hmac.compare_digest(expected, supplied)


class AuthStore:
    """Trusted local account API; calling HTTP middleware owns role enforcement."""

    def __init__(self, db, session_seconds=DEFAULT_SESSION_SECONDS, clock=None):
        if type(session_seconds) is not int or not 1 <= session_seconds <= 86_400:
            raise ValueError("Session lifetime must be 1–86400 seconds")
        self.db = db
        self.session_seconds = session_seconds
        self.clock = clock or time.time
        self._failures = deque()
        self._dummy_salt = secrets.token_bytes(16)
        self._dummy_digest = secrets.token_bytes(32)
        with E.write_transaction(db):
            db.execute("""
                CREATE TABLE IF NOT EXISTS auth_users(
                    username TEXT PRIMARY KEY,
                    role TEXT NOT NULL CHECK(role IN ('admin','operator','approver','viewer','requester')),
                    enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
                    salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    iterations INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS auth_sessions(
                    token_hash BLOB PRIMARY KEY,
                    username TEXT NOT NULL REFERENCES auth_users(username) ON DELETE CASCADE,
                    csrf TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS auth_session_user ON auth_sessions(username)")
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('auth_enabled','1')")

    def has_users(self):
        return self.db.execute("SELECT 1 FROM auth_users LIMIT 1").fetchone() is not None

    def _public_user(self, username):
        row = self.db.execute(
            "SELECT username,role,enabled,created_at FROM auth_users WHERE username=?", (username,)
        ).fetchone()
        if row is None:
            raise ValueError("User not found")
        return {
            "username": row[0], "role": row[1], "enabled": bool(row[2]), "created_at": row[3]
        }

    def list_users(self):
        # Explicit projection prevents disclosure of password hashes, salts or sessions.
        return [
            {"username": r[0], "role": r[1], "enabled": bool(r[2]), "created_at": r[3]}
            for r in self.db.execute(
                "SELECT username,role,enabled,created_at FROM auth_users ORDER BY username"
            )
        ]

    def _audit(self, action, username, actor=None):
        # Internal actors are normalized; never put credentials in audit detail.
        who = normalize_username(actor) if actor is not None else "local-admin-cli"
        E.log(self.db, None, action, f"Account {username}; by {who}")

    def _insert_user(self, username, role, salt, digest, actor):
        self.db.execute(
            "INSERT INTO auth_users VALUES(?,?,1,?,?,?,?)",
            (username, role, salt, digest, PBKDF2_ITERATIONS, E.iso(E.now()))
        )
        self._audit("account_create", username, actor)
        return self._public_user(username)

    def bootstrap_admin(self, username, password):
        """Create the initial named administrator, only on an empty account store."""
        name = normalize_username(username)
        salt, digest = _new_password(password)
        with E.write_transaction(self.db):
            if self.has_users():
                raise ValueError("Initial administrator already exists")
            return self._insert_user(name, "admin", salt, digest, None)

    def create_user(self, username, password, role, actor=None):
        name = normalize_username(username)
        if not isinstance(role, str) or role not in ROLES:
            raise ValueError("Unknown role")
        salt, digest = _new_password(password)
        with E.write_transaction(self.db):
            if not self.db.execute(
                "SELECT 1 FROM auth_users WHERE role='admin' AND enabled=1 LIMIT 1"
            ).fetchone():
                raise ValueError("Initial administrator required")
            if self.db.execute("SELECT 1 FROM auth_users WHERE username=?", (name,)).fetchone():
                raise ValueError("Username already exists")
            return self._insert_user(name, role, salt, digest, actor)

    def disable_user(self, username, actor=None):
        name = normalize_username(username)
        with E.write_transaction(self.db):
            user = self._public_user(name)
            if user["enabled"]:
                if user["role"] == "admin" and self.db.execute(
                    "SELECT COUNT(*) FROM auth_users WHERE role='admin' AND enabled=1"
                ).fetchone()[0] <= 1:
                    raise ValueError("Cannot disable last active administrator")
                self.db.execute("UPDATE auth_users SET enabled=0 WHERE username=?", (name,))
                self.db.execute("DELETE FROM auth_sessions WHERE username=?", (name,))
                self._audit("account_disable", name, actor)
            return self._public_user(name)

    def enable_user(self, username, actor=None):
        name = normalize_username(username)
        with E.write_transaction(self.db):
            if not self._public_user(name)["enabled"]:
                self.db.execute("UPDATE auth_users SET enabled=1 WHERE username=?", (name,))
                self._audit("account_enable", name, actor)
            return self._public_user(name)

    def reset_password(self, username, password, actor=None):
        name = normalize_username(username)
        salt, digest = _new_password(password)
        with E.write_transaction(self.db):
            self._public_user(name)
            self.db.execute(
                "UPDATE auth_users SET salt=?,password_hash=?,iterations=? WHERE username=?",
                (salt, digest, PBKDF2_ITERATIONS, name)
            )
            self.db.execute("DELETE FROM auth_sessions WHERE username=?", (name,))
            self._audit("account_password_reset", name, actor)
            return self._public_user(name)

    def _check_throttle(self):
        now = self.clock()
        while self._failures and now - self._failures[0] >= RATE_WINDOW_SECONDS:
            self._failures.popleft()
        if len(self._failures) >= MAX_FAILURES:
            raise RateLimitError("Too many sign-in attempts; try again later")

    def _failure(self):
        self._failures.append(self.clock())
        raise AuthenticationError("Invalid credentials")

    def login(self, username, password):
        self._check_throttle()
        try:
            name = normalize_username(username)
            raw = _password_bytes(password)
        except ValueError:
            return self._failure()
        with E.write_transaction(self.db):
            row = self.db.execute(
                "SELECT role,enabled,salt,password_hash,iterations FROM auth_users WHERE username=?", (name,)
            ).fetchone()
            if row is None:
                candidate = _derive(raw, self._dummy_salt)
                hmac.compare_digest(candidate, self._dummy_digest)
                return self._failure()
            # A disabled account gets the same work and generic error as a bad password.
            iterations = row[4]
            if type(iterations) is not int or iterations != PBKDF2_ITERATIONS:
                return self._failure()
            digest = _derive(raw, row[2], iterations)
            if not hmac.compare_digest(digest, row[3]) or not row[1]:
                return self._failure()
            expires_at = int(self.clock()) + self.session_seconds
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(32)
            self.db.execute("DELETE FROM auth_sessions WHERE expires_at<=?", (int(self.clock()),))
            self.db.execute("INSERT INTO auth_sessions VALUES(?,?,?,?)",
                            (_token_hash(token), name, csrf, expires_at))
            return {
                "token": token, "csrf": csrf, "username": name,
                "role": row[0], "expires_at": expires_at,
            }

    def session(self, token):
        if not _valid_token(token):
            return None
        row = self.db.execute("""
            SELECT s.username,u.role,s.csrf,s.expires_at
            FROM auth_sessions s JOIN auth_users u ON u.username=s.username
            WHERE s.token_hash=? AND s.expires_at>? AND u.enabled=1
        """, (_token_hash(token), int(self.clock()))).fetchone()
        if row is None or row[1] not in ROLES or not _valid_token(row[2]):
            return None
        return {"username": row[0], "role": row[1], "csrf": row[2], "expires_at": row[3]}

    def logout(self, token):
        if _valid_token(token):
            with E.write_transaction(self.db):
                self.db.execute("DELETE FROM auth_sessions WHERE token_hash=?", (_token_hash(token),))
