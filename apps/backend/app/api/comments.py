"""Deleting a comment. Creating and listing live with their task, at /task/{id}/comments."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import WorkspaceContext, get_workspace
from app.services import comment_service

router = APIRouter(prefix="/comment", tags=["comments"])


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(comment_id: str, context: WorkspaceContext = Depends(get_workspace)):
    try:
        comment_service.delete_comment(comment_id, context.workspace_id, context.user_id, context.role)
    except comment_service.CommentError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return None
