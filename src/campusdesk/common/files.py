"""Tools may read only files the person has placed in the inbox folder."""
from pathlib import Path

from .config import Settings
from .errors import NotFound, ValidationError

MAX_FILE = 10_000_000


def inbox(settings: Settings) -> Path:
    path = settings.home / "inbox"
    path.mkdir(exist_ok=True, mode=0o700)
    return path


def read_inbox(settings: Settings, name: str) -> bytes:
    root = inbox(settings).resolve()
    path = (root / name).resolve()  # resolves ".." and symlinks before the check
    if not path.is_relative_to(root):
        raise ValidationError("Only files inside the inbox can be read.")
    if not path.is_file():
        raise NotFound(f"No file {name!r} in {root}")
    with path.open("rb") as handle:
        data = handle.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValidationError("File is larger than 10 MB.")
    return data
