import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.core.auth import WorkspaceContext, get_workspace
from app.services.timeline_service import TimelineService

logger = logging.getLogger("teamos.api.timeline")
router = APIRouter(prefix="/timeline", tags=["timeline"])
timeline_service = TimelineService()


@router.get("/")
def get_timeline(
    user_id: Optional[str] = Query(None, description="Filter timeline events by user ID"),
    context: WorkspaceContext = Depends(get_workspace),
):
    return timeline_service.get_timeline(context.workspace_id, filter_user=user_id)
