import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import List

from app.core.auth import WorkspaceContext, get_workspace
from app.core.store import db
from app.schemas.context import ContextResponse, ContextShare, ContextVisibilityUpdate
from app.services.context_service import ContextService
from app.services.duplicate_service import DuplicateService
from app.services.notification_service import NotificationService
from app.services.storage_service import AttachmentError, storage
from app.websocket import manager

logger = logging.getLogger("teamos.api.context")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/context", tags=["context"])
context_service = ContextService()
duplicate_service = DuplicateService()
notification_service = NotificationService()

CONTEXT_SHARED_EVENT = {
    "page": "PAGE_SHARED",
    "document": "DOCUMENT_SHARED",
    "highlight": "HIGHLIGHT_SHARED",
}


@router.post("/share", response_model=ContextResponse, status_code=status.HTTP_201_CREATED)
async def share_context(context_in: ContextShare, context: WorkspaceContext = Depends(get_workspace)):
    """Shares a page, highlight or document with the caller's workspace."""
    logger.info(
        "Sharing context: workspace=%s user=%s title=%s",
        context.workspace_id,
        context.user_id,
        context_in.title,
    )

    if context_in.type in ["document", "page"] and context_in.text_content:
        dup_result = duplicate_service.check_duplicate_document(
            context.workspace_id, context_in.title, context_in.text_content
        )
        if dup_result.get("duplicate_found"):
            notification = notification_service.create_notification(
                context.workspace_id,
                "duplicate_found",
                f"Similar {context_in.type} found, {dup_result['similarity_score']}% similarity, "
                f"uploaded by {dup_result.get('created_by', 'a teammate')}",
                data=dup_result,
            )
            await manager.broadcast_all(context.workspace_id, "DUPLICATE_FOUND", notification)

    try:
        shared_item = context_service.share_context(context_in, context.workspace_id, context.user_id)
    except AttachmentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    from app.services import webhook_service

    webhook_service.dispatch(
        context.workspace_id,
        "context.shared",
        {
            "context_id": shared_item["context_id"],
            "title": shared_item["title"],
            "type": shared_item["type"],
            "by": context.user_id,
        },
    )

    share_event = CONTEXT_SHARED_EVENT.get(context_in.type, "NEW_CONTEXT")
    await manager.broadcast_all(context.workspace_id, share_event, shared_item)

    if shared_item.get("summary"):
        summary_notification = notification_service.create_notification(
            context.workspace_id,
            "summary_ready",
            f"AI summary ready for '{shared_item['title']}'",
            data={"context_id": shared_item["context_id"]},
        )
        await manager.broadcast_all(context.workspace_id, "SUMMARY_READY", summary_notification)

    return context_service._with_signed_urls(shared_item)


@router.get("/feed", response_model=List[ContextResponse])
def get_context_feed(context: WorkspaceContext = Depends(get_workspace)):
    return context_service.list_feed(context.workspace_id, context.user_id, context.role)


@router.get("/search", response_model=List[ContextResponse])
def search_context(
    q: str = Query(..., min_length=1, description="Text to search for"),
    context: WorkspaceContext = Depends(get_workspace),
):
    return context_service.search_context(q, context.workspace_id, context.user_id, context.role)


@router.delete("/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_context(context_id: str, context: WorkspaceContext = Depends(get_workspace)):
    """
    Deletes a shared item. Its author can always remove it; anyone else needs the
    admin or owner role in this workspace.
    """
    item = context_service.get_context(context_id, context.workspace_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Context item not found")
    if item["created_by"] != context.user_id and context.role not in ("admin", "owner"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the author or a workspace admin can delete this item",
        )
    attachments_removed = storage.delete_for_context(context_id, context.workspace_id)
    del db.contexts[context_id]
    from app.db import persistence

    persistence.delete_context(context_id)
    from app.core.audit import audit_log

    audit_log.record(
        "context.deleted",
        workspace_id=context.workspace_id,
        actor=context.user_id,
        target=context_id,
        role=context.role,
        kind=item.get("type"),
        attachments_removed=attachments_removed,
    )
    from app.services import webhook_service

    webhook_service.dispatch(context.workspace_id, "context.deleted", {"context_id": context_id, "by": context.user_id})
    await manager.broadcast_all(context.workspace_id, "CONTEXT_DELETED", {"context_id": context_id})
    return None


@router.patch("/{context_id}/visibility", response_model=ContextResponse)
async def set_context_visibility(
    context_id: str,
    payload: ContextVisibilityUpdate,
    context: WorkspaceContext = Depends(get_workspace),
):
    """Moves an item between workspace-visible and private. Author, admin or owner only."""
    item = context_service.get_context(context_id, context.workspace_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Context item not found")
    if item.get("created_by") != context.user_id and context.role not in ("admin", "owner"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the author or a workspace admin can change who can see this item",
        )
    updated = context_service.set_visibility(context_id, context.workspace_id, payload.visibility)
    from app.core.audit import audit_log

    audit_log.record(
        "context.visibility_changed",
        workspace_id=context.workspace_id,
        actor=context.user_id,
        target=context_id,
        visibility=payload.visibility,
    )
    await manager.broadcast_all(
        context.workspace_id,
        "CONTEXT_VISIBILITY_CHANGED",
        {"context_id": context_id, "visibility": payload.visibility},
    )
    return updated
