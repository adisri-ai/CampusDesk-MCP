import os
import re
from typing import Callable

# Values under these keys are identifiers that tools need back, or machine output.
EXEMPT_KEYS = frozenset({"student", "username", "owner", "actor", "file", "stored", "ics",
                         "id", "sha256", "signature", "public_key", "root", "path"})
DEFAULT_ROLL = r"\b\d{2}[A-Za-z]\d{2}[A-Za-z]\d{2}[A-Za-z0-9]{2}\b|\b\d{2}[A-Za-z]{2,4}\d{3,4}\b"
TOKEN = re.compile(r"\[(EMAIL|PHONE|ROLL)_([0-9a-f]{12})\]")


def patterns() -> list[tuple[str, re.Pattern]]:
    return [
        ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")),
        ("PHONE", re.compile(r"(?<![\w+])(\+\d{1,3}[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\w)")),
        ("ROLL", re.compile(os.environ.get("CAMPUSDESK_ROLL_PATTERN", DEFAULT_ROLL))),
    ]


def walk(data, transform: Callable[[str], str], key: str | None = None):
    if isinstance(data, dict):
        return {k: walk(v, transform, k) for k, v in data.items()}
    if isinstance(data, list):
        return [walk(v, transform, key) for v in data]
    if isinstance(data, str) and key not in EXEMPT_KEYS:
        return transform(data)
    return data
