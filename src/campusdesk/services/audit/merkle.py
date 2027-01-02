"""Merkle tree as in RFC 6962 (domain-separated leaf and node hashes)."""
import hashlib


def leaf_hash(data: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + data).digest()


def _node(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _split(n: int) -> int:
    return 1 << ((n - 1).bit_length() - 1)  # largest power of two below n


def root(leaves: list[bytes]) -> bytes:
    if not leaves:
        return hashlib.sha256().digest()
    if len(leaves) == 1:
        return leaves[0]
    k = _split(len(leaves))
    return _node(root(leaves[:k]), root(leaves[k:]))


def proof(leaves: list[bytes], index: int) -> list[tuple[str, bytes]]:
    """Sibling hashes from the leaf upwards, tagged with their side."""
    if len(leaves) <= 1:
        return []
    k = _split(len(leaves))
    if index < k:
        return proof(leaves[:k], index) + [("right", root(leaves[k:]))]
    return proof(leaves[k:], index - k) + [("left", root(leaves[:k]))]


def verify_proof(leaf: bytes, path: list[tuple[str, bytes]], expected: bytes) -> bool:
    for side, sibling in path:
        leaf = _node(sibling, leaf) if side == "left" else _node(leaf, sibling)
    return leaf == expected
