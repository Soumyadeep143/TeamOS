"""Attachment delivery.

An <img> tag cannot send an Authorization header, so screenshots are served
through a short-lived signed URL bound to the workspace that owns the bytes. The
signature covers the attachment id, the workspace id and the expiry, and is
checked with a constant-time comparison.
"""
import logging
from fastapi import APIRouter, HTTPException, Query, Response, status

from app.services.storage_service import AttachmentError, storage

logger = logging.getLogger("teamos.api.storage")
router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/{attachment_id}")
def get_attachment(
    attachment_id: str,
    ws: str = Query(..., description="Workspace the attachment belongs to"),
    exp: int = Query(..., description="Expiry as a unix timestamp"),
    sig: str = Query(..., description="HMAC over id, workspace and expiry"),
):
    if not storage.verify_signature(attachment_id, ws, exp, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired link")
    try:
        payload, mime_type = storage.read(attachment_id, ws)
    except AttachmentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return Response(
        content=payload,
        media_type=mime_type,
        headers={"Cache-Control": "private, max-age=60", "X-Content-Type-Options": "nosniff"},
    )
