"""Reading the audit log.

Owner and admin only, and always scoped to the workspace the caller is a member of:
the log records who did what to whom, so it is not something every member reads.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.core.audit import audit_log
from app.core.auth import WorkspaceContext, require_role

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/")
def read_audit_log(
    limit: int = Query(default=100, ge=1, le=500),
    action: Optional[str] = Query(default=None, description="Filter to one action, e.g. context.deleted"),
    context: WorkspaceContext = Depends(require_role("admin")),
):
    records = audit_log.recent(context.workspace_id, limit=limit, action=action)
    return {"workspace_id": context.workspace_id, "count": len(records), "records": [r.as_dict() for r in records]}
