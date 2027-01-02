import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    home: Path
    token_ttl_minutes: int = 60

    @classmethod
    def load(cls) -> "Settings":
        home = Path(os.environ.get("CAMPUSDESK_HOME", Path.home() / ".campusdesk"))
        settings = cls(home.resolve(), int(os.environ.get("CAMPUSDESK_TOKEN_TTL", "60")))
        settings.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        return settings

    def secret(self) -> str:
        """Signing secret, created once with owner-only permissions."""
        path = self.home / "jwt.secret"
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return path.read_text().strip()
        value = secrets.token_hex(32)
        with os.fdopen(fd, "w") as handle:
            handle.write(value)
        return value
