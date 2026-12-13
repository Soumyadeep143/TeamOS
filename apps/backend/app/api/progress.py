import logging
from fastapi import APIRouter, Depends
from app.core.auth import WorkspaceContext, get_workspace
from app.services.progress_service import ProgressService

logger = logging.getLogger("teamos.api.progress")
router = APIRouter(prefix="/progress", tags=["progress"])
progress_service = ProgressService()


@router.get("/")
def get_progress(context: WorkspaceContext = Depends(get_workspace)):
    """Sprint progress for the caller's workspace only."""
    return progress_service.get_progress_summary(context.workspace_id)
