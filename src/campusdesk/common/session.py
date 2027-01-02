"""The local login session. The CLI writes it; the gateway only reads it."""
import json
import os

from .config import Settings


class SessionStore:
    def __init__(self, settings: Settings):
        self._path = settings.home / "session.json"

    def save(self, token: str) -> None:
        fd = os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as handle:
            json.dump({"token": token}, handle)

    def token(self) -> str | None:
        try:
            return json.loads(self._path.read_text())["token"]
        except (OSError, ValueError, KeyError):
            return None

    def clear(self) -> None:
        self._path.unlink(missing_ok=True)
