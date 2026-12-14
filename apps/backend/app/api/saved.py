"""A member's saved items. Private to them; the workspace id only scopes which items are reachable."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.auth import WorkspaceContext, get_workspace
from app.services import saved_service

router = APIRouter(prefix="/saved", tags=["saved"])


class SaveRequest(BaseModel):
    label: Optional[str] = Field(None, max_length=80, description="Collection name; empty means Unsorted")


@router.get("/")
def list_saved(context: WorkspaceContext = Depends(get_workspace)):
    return saved_service.list_saved(context.workspace_id, context.user_id)


@router.post("/{context_id}", status_code=status.HTTP_201_CREATED)
def save_item(
    context_id: str,
    payload: SaveRequest,
    context: WorkspaceContext = Depends(get_workspace),
):
    try:
        return saved_service.save_item(
            context.workspace_id, context.user_id, context_id, payload.label, context.role
        )
    except saved_service.SavedError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.delete("/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsave_item(context_id: str, context: WorkspaceContext = Depends(get_workspace)):
    try:
        saved_service.unsave(context.workspace_id, context.user_id, context_id)
    except saved_service.SavedError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return None
