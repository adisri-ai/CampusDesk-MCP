import os

from campusdesk.common.crypto import b64, canonical, sha256_hex
from campusdesk.common.db import Database
from campusdesk.common.errors import NotFound, ValidationError
from campusdesk.common.files import read_inbox
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import EVENT_READERS

from . import crypto

SCHEMA = """
CREATE TABLE IF NOT EXISTS keys(owner TEXT PRIMARY KEY, salt BLOB, public BLOB, wrapped BLOB);
CREATE TABLE IF NOT EXISTS records(owner TEXT, name TEXT, ephemeral BLOB, blob BLOB,
  PRIMARY KEY(owner, name));"""


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("vault", tokens)
    db = Database(settings.home / "vault.db", SCHEMA)

    def key_row(owner):
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM keys WHERE owner=?", (owner,)).fetchone()
        if row is None:
            raise NotFound("No vault yet. Run: python -m campusdesk.vault_cli init")
        return row

    def aad(owner, name):
        return canonical([owner, name])

    @app.operation("init")
    def init(principal, passphrase: str):
        if len(passphrase) < 12:
            raise ValidationError("Passphrase must have at least 12 characters.")
        salt, owner = os.urandom(16), principal.username
        public, wrapped = crypto.create_keypair(passphrase, salt, owner)
        with db.transaction() as conn:
            done = conn.execute("INSERT OR IGNORE INTO keys VALUES(?,?,?,?)",
                                (owner, salt, public, wrapped)).rowcount
        if not done:
            raise ValidationError("A vault already exists for this account.")
        return {"created": True}

    @app.operation("put")
    def put(principal, file: str):
        owner = principal.username
        data = read_inbox(settings, file)
        ephemeral, blob = crypto.encrypt_record(key_row(owner)["public"], data, aad(owner, file))
        with db.transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                         (owner, file, ephemeral, blob))
            db.record_event(conn, "vault.stored",
                            {"owner": owner, "name": file, "sha256": sha256_hex(blob)})
        return {"stored": file, "bytes": len(data),
                "note": "The original is still in the inbox. Delete it yourself."}

    @app.operation("list")
    def list_records(principal):
        with db.transaction() as conn:
            rows = conn.execute("SELECT name FROM records WHERE owner=? ORDER BY name",
                                (principal.username,)).fetchall()
        return [{"file": r["name"]} for r in rows]

    @app.operation("open")  # used by the CLI only; no MCP tool exposes it
    def open_record(principal, name: str, passphrase: str):
        owner = principal.username
        key = key_row(owner)
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM records WHERE owner=? AND name=?",
                               (owner, name)).fetchone()
        if row is None:
            raise NotFound("No such record.")
        private = crypto.open_private(passphrase, key["salt"], key["wrapped"],
                                      key["public"], owner)
        data = crypto.decrypt_record(private, row["ephemeral"], row["blob"], aad(owner, name))
        return {"data": b64(data)}

    @app.operation("events", roles=EVENT_READERS)
    def events(principal, after: int = 0):
        return db.events_after(after)

    return app
