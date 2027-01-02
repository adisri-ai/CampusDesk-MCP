import json
import uuid
from datetime import datetime, timezone

from campusdesk.common.crypto import Signer, sha256_hex
from campusdesk.common.db import Database
from campusdesk.common.errors import NotFound, ValidationError
from campusdesk.common.files import read_inbox
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import EVENT_READERS, Role, resolve_subject

SCHEMA = """CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, student TEXT,
  body TEXT, signature TEXT);"""


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("receipts", tokens)
    db = Database(settings.home / "receipts.db", SCHEMA)
    signer = Signer(settings.home / "receipts.key")

    @app.operation("submit", roles=frozenset({Role.STUDENT}))
    def submit(principal, file: str, assignment: str):
        data = read_inbox(settings, file)
        if not assignment.strip():
            raise ValidationError("Assignment name is required.")
        body = {"id": uuid.uuid4().hex, "student": principal.username,
                "assignment": assignment.strip(), "file": file, "sha256": sha256_hex(data),
                "size": len(data),
                "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        signature = signer.sign(body)
        with db.transaction() as conn:
            conn.execute("INSERT INTO receipts VALUES(?,?,?,?)",
                         (body["id"], principal.username, json.dumps(body), signature))
            db.record_event(conn, "receipt.issued", {**body, "signature": signature})
        return {"receipt": body, "signature": signature, "public_key": signer.public_key()}

    @app.operation("verify")
    def verify(principal, receipt_id: str, file: str):
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM receipts WHERE id=?", (receipt_id,)).fetchone()
        if row is None or (principal.role is Role.STUDENT
                           and row["student"] != principal.username):
            raise NotFound("No such receipt.")
        body = json.loads(row["body"])
        signature_ok = signer.valid(body, row["signature"])
        file_ok = sha256_hex(read_inbox(settings, file)) == body["sha256"]
        return {"valid": signature_ok and file_ok, "signature_ok": signature_ok,
                "file_unchanged": file_ok, "receipt": body}

    @app.operation("list")
    def list_receipts(principal, student: str | None = None):
        subject = resolve_subject(principal, student)
        with db.transaction() as conn:
            rows = conn.execute("SELECT body FROM receipts WHERE student=?", (subject,)).fetchall()
        return [json.loads(r["body"]) for r in rows]

    @app.operation("events", roles=EVENT_READERS)
    def events(principal, after: int = 0):
        return db.events_after(after)

    return app
