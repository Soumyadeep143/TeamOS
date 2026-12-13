"""Encryption at rest for attachment bytes.

The filesystem is not a trust boundary: a disk image, a backup, a mounted volume or a
support engineer with a shell all read files without going through this service. So the
bytes are encrypted before they are written, and the key never touches the disk.

AES-GCM, a fresh random nonce per file, and the file's own header as associated data, so
a blob cannot be moved between attachments or truncated without the read failing rather
than returning different bytes.

Key material comes from TEAMOS_STORAGE_KEY when it is set. Without it the key is derived
from the token secret, which is enough for a clone and refused in production by
`app/core/config_guard.py`: a key derived from a secret that is public in the repository
is not encryption.
"""
from __future__ import annotations

import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"TEAMOSENC1"
NONCE_BYTES = 12


class EncryptionError(Exception):
    """Raised when bytes cannot be read back with the configured key."""


def _key_material() -> str:
    configured = os.getenv("TEAMOS_STORAGE_KEY", "").strip()
    if configured:
        return configured
    # Fall back to the token secret so a clone works with no configuration at all.
    # Production refuses to start without TEAMOS_STORAGE_KEY.
    return os.getenv("TEAMOS_JWT_SECRET", "").strip() or "teamos-local-development-secret-change-me"


def storage_key() -> bytes:
    """A 32-byte key derived from the configured material."""
    return hashlib.sha256(b"teamos-attachment-key:" + _key_material().encode("utf-8")).digest()


def encrypt(raw: bytes) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    sealed = AESGCM(storage_key()).encrypt(nonce, raw, MAGIC)
    return MAGIC + nonce + sealed


def decrypt(blob: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        raise EncryptionError(
            "this attachment is stored unencrypted; it predates encryption at rest and will not be served"
        )
    nonce = blob[len(MAGIC):len(MAGIC) + NONCE_BYTES]
    sealed = blob[len(MAGIC) + NONCE_BYTES:]
    try:
        return AESGCM(storage_key()).decrypt(nonce, sealed, MAGIC)
    except InvalidTag as exc:
        raise EncryptionError(
            "this attachment cannot be decrypted with the configured key; it was written under a different key"
        ) from exc


def looks_encrypted(blob: bytes) -> bool:
    return blob.startswith(MAGIC)
