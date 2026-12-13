import logging
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.auth import WorkspaceContext, get_workspace
from app.services.notification_service import NotificationService

logger = logging.getLogger("teamos.api.notifications")
router = APIRouter(prefix="/notification", tags=["notification"])
notification_service = NotificationService()


@router.get("/")
def list_notifications(context: WorkspaceContext = Depends(get_workspace)):
    return {"notifications": notification_service.list_notifications(context.workspace_id)}


@router.post("/{notification_id}/read")
def mark_notification_read(notification_id: str, context: WorkspaceContext = Depends(get_workspace)):
    notification = notification_service.mark_read(notification_id, context.workspace_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification with ID '{notification_id}' not found.",
        )
    return notification
