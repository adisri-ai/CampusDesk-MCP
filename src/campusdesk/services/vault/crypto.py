"""Sealing needs only the public key; opening needs the passphrase.
So tools can store files without the passphrase ever reaching the chat."""
from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import (Encoding, NoEncryption,
                                                          PrivateFormat, PublicFormat)

from campusdesk.common.crypto import seal, unseal


def _raw_public(key: X25519PublicKey) -> bytes:
    return key.public_bytes(Encoding.Raw, PublicFormat.Raw)


def _passphrase_key(passphrase: str, salt: bytes) -> bytes:
    return hash_secret_raw(passphrase.encode(), salt, time_cost=3, memory_cost=65536,
                           parallelism=4, hash_len=32, type=Type.ID)


def create_keypair(passphrase: str, salt: bytes, owner: str) -> tuple[bytes, bytes]:
    private = X25519PrivateKey.generate()
    public = _raw_public(private.public_key())
    raw = private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    wrapped = seal(_passphrase_key(passphrase, salt), raw, owner.encode() + public)
    return public, wrapped


def open_private(passphrase, salt, wrapped, public, owner) -> X25519PrivateKey:
    raw = unseal(_passphrase_key(passphrase, salt), wrapped, owner.encode() + public)
    return X25519PrivateKey.from_private_bytes(raw)


def _record_key(shared: bytes, ephemeral: bytes) -> bytes:
    return HKDF(SHA256(), 32, ephemeral, b"campusdesk-vault-v1").derive(shared)


def encrypt_record(public: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
    ephemeral = X25519PrivateKey.generate()
    eph_public = _raw_public(ephemeral.public_key())
    shared = ephemeral.exchange(X25519PublicKey.from_public_bytes(public))
    return eph_public, seal(_record_key(shared, eph_public), plaintext, aad)


def decrypt_record(private, eph_public: bytes, blob: bytes, aad: bytes) -> bytes:
    shared = private.exchange(X25519PublicKey.from_public_bytes(eph_public))
    return unseal(_record_key(shared, eph_public), blob, aad)
