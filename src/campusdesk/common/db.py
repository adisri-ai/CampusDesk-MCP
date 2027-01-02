import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

OUTBOX = """CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,
  type TEXT NOT NULL, payload TEXT NOT NULL);"""


class Database:
    """One database per service. Each transaction commits or rolls back as a whole."""

    def __init__(self, path: Path, schema: str):
        self._path = path
        with self.transaction() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(schema + OUTBOX)

    @contextmanager
    def transaction(self):
        conn = sqlite3.connect(self._path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def record_event(conn: sqlite3.Connection, type_: str, payload: dict) -> None:
        """Write an event in the same transaction as the change it describes."""
        conn.execute("INSERT INTO outbox(ts,type,payload) VALUES(?,?,?)",
                     (time.time(), type_, json.dumps(payload, sort_keys=True)))

    def events_after(self, last_id: int) -> list[dict]:
        with self.transaction() as conn:
            rows = conn.execute("SELECT * FROM outbox WHERE id>? ORDER BY id LIMIT 500",
                                (last_id,)).fetchall()
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]
