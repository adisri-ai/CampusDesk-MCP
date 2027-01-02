import hashlib
import hmac

from campusdesk.common.crypto import load_key, seal, unseal
from campusdesk.common.db import Database
from campusdesk.common.errors import Forbidden
from campusdesk.common.files import read_inbox
from campusdesk.common.rpc import ServiceApp

from . import redaction, scanner

SCHEMA = """CREATE TABLE IF NOT EXISTS tokens(owner TEXT, token TEXT, value BLOB,
  PRIMARY KEY(owner, token));"""
MAX_TEXT = 200_000


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("guard", tokens)
    db = Database(settings.home / "guard.db", SCHEMA)
    key = load_key(settings.home / "pii.key")
    patterns = redaction.patterns()

    @app.operation("redact")
    def redact(principal, data):
        owner, seen = principal.username, {}

        def clean(text: str) -> str:
            if scanner.scan_text(text):
                return "[withheld: possible prompt injection]"
            for kind, pattern in patterns:
                def replace(match, kind=kind):
                    value = match.group(0)
                    mac = hmac.new(key, f"{owner}\0{value}".encode(), hashlib.sha256)
                    token = f"[{kind}_{mac.hexdigest()[:12]}]"
                    seen[token] = value
                    return token
                text = pattern.sub(replace, text)
            return text

        result = redaction.walk(data, clean)
        with db.transaction() as conn:
            for token, value in seen.items():
                conn.execute("INSERT OR IGNORE INTO tokens VALUES(?,?,?)",
                             (owner, token, seal(key, value.encode(), (owner + token).encode())))
        return result

    @app.operation("restore")
    def restore(principal, text: str):
        owner = principal.username

        def original(match):
            token = match.group(0)
            with db.transaction() as conn:
                row = conn.execute("SELECT value FROM tokens WHERE owner=? AND token=?",
                                   (owner, token)).fetchone()
            return unseal(key, row["value"], (owner + token).encode()).decode() if row else token

        return redaction.TOKEN.sub(original, text)

    @app.operation("scan")
    def scan(principal, file: str):
        _, found = scanner.read_document(file, read_inbox(settings, file))
        return {"file": file, "clean": not found, "findings": found}

    @app.operation("read")
    def read(principal, file: str):
        text, found = scanner.read_document(file, read_inbox(settings, file))
        if found:
            kinds = sorted({f["kind"] for f in found})
            raise Forbidden(f"Content withheld ({', '.join(kinds)}). Use scan_file for details.")
        return {"file": file, "untrusted_content": text[:MAX_TEXT],
                "truncated": len(text) > MAX_TEXT}

    return app
