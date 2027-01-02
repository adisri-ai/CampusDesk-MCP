import re
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from campusdesk.common.db import Database
from campusdesk.common.errors import AuthError, Forbidden, ValidationError
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import EVENT_READERS, USER_ROLES, Principal, Role

SCHEMA = """CREATE TABLE IF NOT EXISTS users(
  username TEXT PRIMARY KEY, role TEXT NOT NULL, password_hash TEXT NOT NULL,
  failures INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0);"""
MAX_FAILURES, LOCK_SECONDS = 5, 60


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("identity", tokens)
    db = Database(settings.home / "identity.db", SCHEMA)
    hasher = PasswordHasher()  # Argon2id
    dummy_hash = hasher.hash("timing-equaliser")

    @app.operation("register", roles=None)
    def register(principal, username: str, password: str, role: str = "student"):
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", username):
            raise ValidationError("Username: 3-32 characters of a-z 0-9 _ . -")
        if len(password) < 10:
            raise ValidationError("Password must have at least 10 characters.")
        if role not in USER_ROLES:
            raise ValidationError("Role must be student or faculty.")
        password_hash = hasher.hash(password)
        with db.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if role == Role.FACULTY:
                exists = conn.execute("SELECT 1 FROM users WHERE role='faculty'").fetchone()
                if exists and (principal is None or principal.role is not Role.FACULTY):
                    raise Forbidden("Only faculty can create more faculty accounts.")
            if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise ValidationError("Username already exists.")
            conn.execute("INSERT INTO users(username,role,password_hash) VALUES(?,?,?)",
                         (username, role, password_hash))
            db.record_event(conn, "user.registered", {"username": username, "role": role})
        return {"username": username, "role": role}

    @app.operation("login", roles=None)
    def login(principal, username: str, password: str):
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if row and row["locked_until"] > time.time():
            raise AuthError("Too many failed attempts. Try again in a minute.")
        try:
            hasher.verify(row["password_hash"] if row else dummy_hash, password)
            ok = row is not None
        except VerifyMismatchError:
            ok = False
        if row:
            with db.transaction() as conn:
                if ok:
                    conn.execute("UPDATE users SET failures=0 WHERE username=?", (username,))
                else:
                    conn.execute(
                        "UPDATE users SET failures=failures+1, locked_until="
                        "CASE WHEN failures+1>=? THEN ? ELSE 0 END WHERE username=?",
                        (MAX_FAILURES, time.time() + LOCK_SECONDS, username))
        if not ok:
            raise AuthError("Wrong username or password.")
        return {"token": tokens.issue(Principal(username, Role(row["role"]))),
                "role": row["role"]}

    @app.operation("whoami")
    def whoami(principal):
        return {"username": principal.username, "role": principal.role.value}

    @app.operation("events", roles=EVENT_READERS)
    def events(principal, after: int = 0):
        return db.events_after(after)

    return app
