import logging
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from app.core.auth import WorkspaceContext, get_workspace, require_self_or_role
from app.core.store import db
from app.schemas.member import MemberResponse, MemberUpdate
from app.websocket import manager

logger = logging.getLogger("teamos.api.members")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/member", tags=["member"])

PRESENCE_EVENT_BY_STATUS = {
    "online": "USER_ACTIVE",
    "idle": "USER_IDLE",
    "busy": "USER_BUSY",
    "offline": "USER_LEFT",
}


@router.get("/", response_model=List[MemberResponse])
def list_members(context: WorkspaceContext = Depends(get_workspace)):
    """Returns presence for the members of the caller's workspace only."""
    return db.workspace_members(context.workspace_id)


@router.patch("/{user_id}", response_model=MemberResponse)
async def update_member_presence(
    user_id: str, member_in: MemberUpdate, context: WorkspaceContext = Depends(get_workspace)
):
    """
    Updates presence. A member may update their own record; changing another
    member's presence requires the admin or owner role in this workspace.
    """
    require_self_or_role(user_id, context, minimum="admin")

    key = f"{context.workspace_id}::{user_id}"
    member = db.members.get(key)
    if member is None:
        db.add_member(context.workspace_id, user_id)
        member = db.members[key]

    if member_in.display_name is not None:
        member["display_name"] = member_in.display_name
    if member_in.status is not None:
        member["status"] = member_in.status
    if member_in.current_activity is not None:
        member["current_activity"] = member_in.current_activity
    if member_in.availability is not None:
        member["availability"] = [
            {"day": item.day, "start_time": item.start_time, "end_time": item.end_time}
            for item in member_in.availability
        ]
    if member_in.progress is not None:
        member["progress"] = member_in.progress

    from app.db import persistence

    persistence.save_member(member)
    event = PRESENCE_EVENT_BY_STATUS.get(member["status"], "USER_ACTIVE")
    await manager.broadcast_all(context.workspace_id, event, member)
    return member
