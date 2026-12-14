"""The workspace activity feed.

Any member can read it: it is what happened in the workspace they belong to, which is the
point of an activity feed. The audit log's own route stays admin-only because it carries
roles and permission-shaped detail.
"""
from fastapi import APIRouter, Depends, Query

from app.core.auth import WorkspaceContext, get_workspace
from app.services.comment_service import activity

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("/")
def read_activity(
    limit: int = Query(default=100, ge=1, le=500),
    context: WorkspaceContext = Depends(get_workspace),
):
    records = activity(context.workspace_id, limit=limit)
    return {"workspace_id": context.workspace_id, "count": len(records), "records": records}
