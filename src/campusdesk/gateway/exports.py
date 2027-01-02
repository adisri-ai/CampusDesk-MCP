"""Files the gateway writes for the person: owner-only, inside the exports folder."""
import os
from pathlib import Path

from campusdesk.common.config import Settings


def write_export(settings: Settings, name: str, content: str | bytes) -> Path:
    folder = settings.home / "exports"
    folder.mkdir(exist_ok=True, mode=0o700)
    path = folder / Path(name).name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(content.encode() if isinstance(content, str) else content)
    return path
