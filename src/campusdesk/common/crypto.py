import base64
import hashlib
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from .errors import ValidationError


def canonical(data) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def unb64(text: str) -> bytes:
    return base64.b64decode(text, validate=True)


def load_key(path: Path, size: int = 32) -> bytes:
    """Random key file, created once with owner-only permissions."""
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_bytes()
    value = os.urandom(size)
    with os.fdopen(fd, "wb") as handle:
        handle.write(value)
    return value


def seal(key: bytes, plaintext: bytes, aad: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, plaintext, aad)


def unseal(key: bytes, blob: bytes, aad: bytes) -> bytes:
    try:
        return AESGCM(key).decrypt(blob[:12], blob[12:], aad)
    except InvalidTag:
        raise ValidationError("Decryption failed: wrong key or altered data.") from None


class Signer:
    """Ed25519 over canonical JSON."""

    def __init__(self, key_path: Path):
        self._key = Ed25519PrivateKey.from_private_bytes(load_key(key_path))

    def sign(self, data: dict) -> str:
        return b64(self._key.sign(canonical(data)))

    def valid(self, data: dict, signature: str) -> bool:
        try:
            self._key.public_key().verify(unb64(signature), canonical(data))
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False

    def public_key(self) -> str:
        return b64(self._key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
