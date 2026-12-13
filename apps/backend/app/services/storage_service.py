"""Storage for shared screenshots and documents.

Two rules shape this module:

1. Bytes live on disk under a private directory, never in the context record and
   never in a log. The record keeps an attachment id.
2. An attachment is reachable only through a short-lived signed URL bound to its
   workspace, because an <img> tag cannot send an Authorization header.

Retention is enforced by `sweep_expired`, which runs on start-up and on demand,
so a workspace that stops using TeamOS does not keep bytes forever.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Tuple

from app.services.attachment_crypto import EncryptionError, decrypt, encrypt

MAX_ATTACHMENT_BYTES = int(os.getenv("TEAMOS_MAX_ATTACHMENT_BYTES", str(2 * 1024 * 1024)))
RETENTION_SECONDS = int(os.getenv("TEAMOS_ATTACHMENT_TTL_SECONDS", str(7 * 24 * 3600)))
SIGNED_URL_TTL_SECONDS = int(os.getenv("TEAMOS_SIGNED_URL_TTL_SECONDS", "300"))
STORAGE_DIR = Path(os.getenv("TEAMOS_STORAGE_DIR", str(Path(__file__).resolve().parents[2] / "var" / "attachments")))

ALLOWED_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}


class AttachmentError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class Attachment:
    attachment_id: str
    workspace_id: str
    context_id: str
    owner_id: str
    mime_type: str
    byte_size: int
    created_at: float
    expires_at: float
    path: Path = field(repr=False)


def _secret() -> str:
    # The signing key is the same secret the token verifier uses; a stolen
    # signature cannot be replayed outside its TTL or its workspace.
    return os.getenv("TEAMOS_JWT_SECRET", "").strip() or "teamos-local-development-secret-change-me"


class StorageService:
    def __init__(self) -> None:
        self.attachments: Dict[str, Attachment] = {}
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    # ---- writes -----------------------------------------------------------
    def store_data_url(
        self, workspace_id: str, context_id: str, owner_id: str, data_url: str
    ) -> Attachment:
        if not data_url.startswith("data:"):
            raise AttachmentError("attachment must be a data URL")
        try:
            header, encoded = data_url.split(",", 1)
            mime_type = header[5:].split(";")[0] or "application/octet-stream"
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise AttachmentError("attachment is not valid base64") from exc

        if mime_type not in ALLOWED_MIME:
            raise AttachmentError(f"unsupported attachment type: {mime_type}", status_code=415)
        if len(raw) > MAX_ATTACHMENT_BYTES:
            raise AttachmentError(
                f"attachment is {len(raw)} bytes, limit is {MAX_ATTACHMENT_BYTES}", status_code=413
            )
        if not raw:
            raise AttachmentError("attachment is empty")

        attachment_id = f"att-{uuid.uuid4().hex[:12]}"
        path = STORAGE_DIR / f"{attachment_id}{ALLOWED_MIME[mime_type]}"
        # Encrypted before it reaches the disk; byte_size below is the plaintext size,
        # which is what the record and the limit are about.
        path.write_bytes(encrypt(raw))
        os.chmod(path, 0o600)

        now = time.time()
        attachment = Attachment(
            attachment_id=attachment_id,
            workspace_id=workspace_id,
            context_id=context_id,
            owner_id=owner_id,
            mime_type=mime_type,
            byte_size=len(raw),
            created_at=now,
            expires_at=now + RETENTION_SECONDS,
            path=path,
        )
        self.attachments[attachment_id] = attachment
        return attachment

    # ---- reads ------------------------------------------------------------
    def get(self, attachment_id: str, workspace_id: str) -> Attachment:
        attachment = self.attachments.get(attachment_id)
        if attachment is None or attachment.workspace_id != workspace_id:
            raise AttachmentError("attachment not found", status_code=404)
        if attachment.expires_at <= time.time() or not attachment.path.exists():
            raise AttachmentError("attachment expired", status_code=410)
        return attachment

    def read(self, attachment_id: str, workspace_id: str) -> Tuple[bytes, str]:
        attachment = self.get(attachment_id, workspace_id)
        try:
            return decrypt(attachment.path.read_bytes()), attachment.mime_type
        except EncryptionError as exc:
            raise AttachmentError(str(exc), status_code=500) from exc

    # ---- deletion and retention -------------------------------------------
    def delete(self, attachment_id: str, workspace_id: str, requester_id: str, requester_role: str) -> bool:
        attachment = self.attachments.get(attachment_id)
        if attachment is None or attachment.workspace_id != workspace_id:
            return False
        if attachment.owner_id != requester_id and requester_role not in ("admin", "owner"):
            raise AttachmentError("only the owner or a workspace admin can delete this attachment", status_code=403)
        self._remove(attachment)
        return True

    def delete_for_context(self, context_id: str, workspace_id: str) -> int:
        doomed = [a for a in self.attachments.values() if a.context_id == context_id and a.workspace_id == workspace_id]
        for attachment in doomed:
            self._remove(attachment)
        return len(doomed)

    def sweep_expired(self, now: Optional[float] = None) -> int:
        current = now if now is not None else time.time()
        doomed = [a for a in self.attachments.values() if a.expires_at <= current]
        for attachment in doomed:
            self._remove(attachment)
        return len(doomed)

    def _remove(self, attachment: Attachment) -> None:
        self.attachments.pop(attachment.attachment_id, None)
        try:
            attachment.path.unlink(missing_ok=True)
        except OSError:
            pass

    # ---- signed URLs ------------------------------------------------------
    def sign(self, attachment_id: str, workspace_id: str, ttl: int = SIGNED_URL_TTL_SECONDS) -> str:
        expires = int(time.time()) + ttl
        signature = hmac.new(
            _secret().encode(),
            f"{attachment_id}:{workspace_id}:{expires}".encode(),
            hashlib.sha256,
        ).hexdigest()[:32]
        return f"/storage/{attachment_id}?ws={workspace_id}&exp={expires}&sig={signature}"

    def verify_signature(self, attachment_id: str, workspace_id: str, expires: int, signature: str) -> bool:
        if expires <= int(time.time()):
            return False
        expected = hmac.new(
            _secret().encode(),
            f"{attachment_id}:{workspace_id}:{expires}".encode(),
            hashlib.sha256,
        ).hexdigest()[:32]
        return hmac.compare_digest(expected, signature)


storage = StorageService()
