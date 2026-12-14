import logging
from fastapi import APIRouter, HTTPException, Depends, status
from typing import List
from app.core.audit import audit_log
from app.core.store import db
from app.core.auth import ROLE_RANK, WorkspaceContext, get_principal, get_workspace
from app.core.security import Principal
from app.schemas.workspace import (
    InviteCreate,
    WorkspaceCreate,
    WorkspaceJoin,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.schemas.member import MemberResponse
from app.services import invite_service
from app.websocket import manager
from app.services.workspace_service import WorkspaceService

logger = logging.getLogger("teamos.api.workspace")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/workspace", tags=["workspace"])
workspace_service = WorkspaceService()


@router.post("/create", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(workspace_in: WorkspaceCreate, principal: Principal = Depends(get_principal)):
    """Creates a workspace owned by the authenticated account."""
    logger.info("Creating a new workspace: name=%s owner=%s", workspace_in.name, principal.user_id)
    try:
        ws = workspace_service.create_workspace(workspace_in, owner_id=principal.user_id)
        logger.info("Workspace created successfully: id=%s", ws["workspace_id"])
        return ws
    except Exception as e:
        logger.exception("Failed to create workspace")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while creating the workspace: {str(e)}",
        )


@router.post("/join", response_model=WorkspaceResponse)
def join_workspace(workspace_join: WorkspaceJoin, principal: Principal = Depends(get_principal)):
    """
    Joins a workspace with an invitation token.

    The token is not the workspace id. A workspace id appears in URLs, logs and audit
    records, so treating it as a credential made every workspace joinable by anyone who
    had seen one.
    """
    try:
        ws = invite_service.accept_invite(workspace_join.invite_code, principal.user_id)
    except invite_service.InviteError as error:
        logger.info("Invitation refused for %s: %s", principal.user_id, error)
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    from app.services import webhook_service

    webhook_service.dispatch(ws["workspace_id"], "invite.accepted", {"user_id": principal.user_id})
    audit_log.record(
        "membership.joined",
        workspace_id=ws["workspace_id"],
        actor=principal.user_id,
        target=principal.user_id,
        role=db.role_for(ws["workspace_id"], principal.user_id),
    )
    return ws


def _require_admin(workspace_id: str, principal: Principal) -> None:
    role = db.role_for(workspace_id, principal.user_id)
    if ROLE_RANK.get(role or "", 0) < ROLE_RANK["admin"]:
        # Same answer whether the workspace exists or not, so ids are not confirmed.
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action requires the admin role")


@router.post("/{workspace_id}/invites", status_code=status.HTTP_201_CREATED)
def create_invite(
    workspace_id: str,
    payload: InviteCreate,
    principal: Principal = Depends(get_principal),
):
    """Mints an invitation. Owner or admin only, and the role it carries is capped below owner."""
    _require_admin(workspace_id, principal)
    try:
        invite = invite_service.create_invite(
            workspace_id,
            created_by=principal.user_id,
            role=payload.role,
            ttl_seconds=payload.expires_in_seconds,
            max_uses=payload.max_uses,
        )
    except invite_service.InviteError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    audit_log.record(
        "invite.created",
        workspace_id=workspace_id,
        actor=principal.user_id,
        target=invite["invite_code"][-6:],
        role=invite["role"],
        max_uses=invite["max_uses"],
    )
    # The token is returned once, to the person who minted it. The list route does not echo it.
    return {**invite_service.public_view(invite), "invite_code": invite["invite_code"]}


@router.get("/{workspace_id}/invites")
def list_invites(workspace_id: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    invites = invite_service.list_invites(workspace_id)
    return {"workspace_id": workspace_id, "count": len(invites), "invites": invites}


@router.delete("/{workspace_id}/invites/{invite_code}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invite(workspace_id: str, invite_code: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    try:
        invite_service.revoke_invite(workspace_id, invite_code)
    except invite_service.InviteError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    audit_log.record(
        "invite.revoked",
        workspace_id=workspace_id,
        actor=principal.user_id,
        target=invite_code[-6:],
    )
    return None


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace_by_id(workspace_id: str, context: WorkspaceContext = Depends(get_workspace)):
    """Returns workspace metadata. The caller must be a member of the requested workspace."""
    logger.info("Fetching workspace details: id=%s by=%s", workspace_id, context.user_id)
    if context.workspace_id != workspace_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not a member of this workspace")
    ws = workspace_service.get_workspace(workspace_id)
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workspace with ID '{workspace_id}' not found.")
    return ws


@router.get("/{workspace_id}/members", response_model=List[MemberResponse])
def get_workspace_members(workspace_id: str, context: WorkspaceContext = Depends(get_workspace)):
    if context.workspace_id != workspace_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not a member of this workspace")
    members = workspace_service.get_workspace_members(workspace_id)
    if members is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workspace with ID '{workspace_id}' not found.")
    return members


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    principal: Principal = Depends(get_principal),
):
    """Renames a workspace or changes its description. Owner or admin only, and audited."""
    _require_admin(workspace_id, principal)
    workspace = db.workspaces.get(workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to change")

    for field, value in changes.items():
        workspace[field] = value
    from app.db import persistence

    persistence.save_workspace(workspace)
    audit_log.record(
        "workspace.updated",
        workspace_id=workspace_id,
        actor=principal.user_id,
        target=workspace_id,
        fields=sorted(changes),
    )
    from app.services import webhook_service

    webhook_service.dispatch(workspace_id, "workspace.updated", {"fields": sorted(changes), "by": principal.user_id})
    await manager.broadcast_all(workspace_id, "WORKSPACE_UPDATED", workspace)
    return workspace
