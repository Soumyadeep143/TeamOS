import logging
from fastapi import APIRouter, HTTPException, Depends, status
from typing import List
from app.core.auth import WorkspaceContext, get_principal, get_workspace
from app.core.security import Principal
from app.schemas.workspace import WorkspaceCreate, WorkspaceJoin, WorkspaceResponse
from app.schemas.member import MemberResponse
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
    """Adds the authenticated account to a workspace using the invite code."""
    ws_id = workspace_join.invite_code
    logger.info("User %s requesting to join workspace: id=%s", principal.user_id, ws_id)
    try:
        ws = workspace_service.join_workspace(ws_id, user_id=principal.user_id)
        if not ws:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Workspace with code '{ws_id}' not found.",
            )
        return ws
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to join workspace: id=%s", ws_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while joining the workspace: {str(e)}",
        )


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
