import json
from datetime import datetime, timezone

from campusdesk.common.crypto import Signer, canonical
from campusdesk.common.db import Database
from campusdesk.common.errors import NotFound, ValidationError
from campusdesk.common.files import read_inbox
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import Role

from . import merkle

SCHEMA = """
CREATE TABLE IF NOT EXISTS log(seq INTEGER PRIMARY KEY, entry TEXT, hash BLOB);
CREATE TABLE IF NOT EXISTS cursors(source TEXT PRIMARY KEY, last_id INTEGER);
CREATE TABLE IF NOT EXISTS heads(size INTEGER PRIMARY KEY, root TEXT, signed TEXT);"""
FACULTY = frozenset({Role.FACULTY})
SERVICE = frozenset({Role.SERVICE})


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("audit", tokens)
    db = Database(settings.home / "audit.db", SCHEMA)
    signer = Signer(settings.home / "audit.key")

    def rows(conn):
        return conn.execute("SELECT * FROM log ORDER BY seq").fetchall()

    def add(conn, entry: dict):
        text = canonical(entry).decode()
        conn.execute("INSERT INTO log(entry,hash) VALUES(?,?)",
                     (text, merkle.leaf_hash(text.encode())))

    def problems(conn, pinned: dict | None) -> list[str]:
        found, leaves = [], []
        for number, row in enumerate(rows(conn), 1):
            if row["seq"] != number:
                found.append(f"Entry {number} is missing or renumbered.")
            if merkle.leaf_hash(row["entry"].encode()) != row["hash"]:
                found.append(f"Entry {row['seq']} was altered.")
            leaves.append(merkle.leaf_hash(row["entry"].encode()))
        heads = [json.loads(r["signed"]) for r in conn.execute("SELECT signed FROM heads")]
        for head in heads + ([pinned] if pinned else []):
            body = {k: head.get(k) for k in ("size", "root", "signed_at")}
            if not signer.valid(body, head.get("signature", "")):
                found.append("A checkpoint has an invalid signature.")
            elif body["size"] > len(leaves):
                found.append(f"Log was truncated below {body['size']} entries.")
            elif merkle.root(leaves[:body["size"]]).hex() != body["root"]:
                found.append(f"History of the first {body['size']} entries changed.")
        return found

    @app.operation("cursor", roles=SERVICE)
    def cursor(principal, source: str):
        with db.transaction() as conn:
            row = conn.execute("SELECT last_id FROM cursors WHERE source=?", (source,)).fetchone()
        return row["last_id"] if row else 0

    @app.operation("append", roles=SERVICE)
    def append(principal, source: str, events: list):
        with db.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT last_id FROM cursors WHERE source=?", (source,)).fetchone()
            last = row["last_id"] if row else 0
            added = 0
            for event in sorted(events, key=lambda e: e["id"]):
                if event["id"] <= last:
                    continue
                if event["id"] != last + 1:
                    add(conn, {"source": source, "type": "audit.gap",
                               "payload": {"after": last, "next": event["id"]}})
                add(conn, {"source": source, **event})
                last, added = event["id"], added + 1
            if added:
                conn.execute("INSERT OR REPLACE INTO cursors VALUES(?,?)", (source, last))
                hashes = [r["hash"] for r in rows(conn)]
                body = {"size": len(hashes), "root": merkle.root(hashes).hex(),
                        "signed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                conn.execute("INSERT OR REPLACE INTO heads VALUES(?,?,?)", (
                    body["size"], body["root"],
                    json.dumps({**body, "signature": signer.sign(body)})))
        return added

    @app.operation("verify")
    def verify(principal, checkpoint_file: str | None = None):
        pinned = None
        if checkpoint_file:
            try:
                pinned = json.loads(read_inbox(settings, checkpoint_file))
                assert isinstance(pinned, dict) and isinstance(pinned["size"], int)
            except (ValueError, KeyError, AssertionError):
                raise ValidationError("Not a checkpoint file.") from None
        with db.transaction() as conn:
            found = problems(conn, pinned)
            size = len(rows(conn))
        return {"intact": not found, "size": size, "problems": found,
                "compared_with_external_checkpoint": bool(pinned)}

    @app.operation("checkpoint")
    def checkpoint(principal):
        with db.transaction() as conn:
            row = conn.execute("SELECT signed FROM heads ORDER BY size DESC LIMIT 1").fetchone()
        if row is None:
            raise NotFound("The log is empty.")
        return json.loads(row["signed"])

    @app.operation("proof", roles=FACULTY)
    def inclusion_proof(principal, seq: int):
        with db.transaction() as conn:
            hashes = [r["hash"] for r in rows(conn)]
        if not 1 <= seq <= len(hashes):
            raise NotFound("No such entry.")
        path = merkle.proof(hashes, seq - 1)
        head = merkle.root(hashes)
        return {"seq": seq, "root": head.hex(),
                "path": [[side, h.hex()] for side, h in path],
                "verified": merkle.verify_proof(hashes[seq - 1], path, head)}

    @app.operation("grades", roles=FACULTY)
    def grades(principal, student: str):
        """Replay grade events: what the grade table should contain."""
        with db.transaction() as conn:
            entries = [json.loads(r["entry"]) for r in rows(conn)]
        state = {}
        for e in entries:
            p = e.get("payload", {})
            if p.get("student") != student:
                continue
            if e["type"] == "grade.recorded":
                state[(p["semester"], p["code"])] = p
            elif e["type"] == "grade.deleted":
                state.pop((p["semester"], p["code"]), None)
        return [{k: p[k] for k in ("semester", "code", "credits", "points")}
                for p in state.values()]

    return app
