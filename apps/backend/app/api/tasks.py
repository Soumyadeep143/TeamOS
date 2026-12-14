import logging
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from app.core.auth import WorkspaceContext, get_workspace
from app.schemas.comment import CommentCreate
from app.schemas.task import TaskCreate, TaskUpdate, TaskResponse
from app.services import comment_service
from app.services.task_service import TaskService
from app.services.progress_service import ProgressService
from app.websocket import manager

logger = logging.getLogger("teamos.api.tasks")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/task", tags=["tasks"])
task_service = TaskService()
progress_service = ProgressService()


@router.get("/", response_model=List[TaskResponse])
def list_tasks(context: WorkspaceContext = Depends(get_workspace)):
    return task_service.list_tasks(context.workspace_id)


@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(task_in: TaskCreate, context: WorkspaceContext = Depends(get_workspace)):
    task = task_service.create_task(task_in, context.workspace_id)
    from app.services import webhook_service

    webhook_service.dispatch(
        context.workspace_id, "task.created", {"task_id": task["task_id"], "title": task["title"], "by": context.user_id}
    )
    await manager.broadcast_all(context.workspace_id, "TASK_CREATED", task)
    await manager.broadcast_all(
        context.workspace_id, "PROGRESS_UPDATED", progress_service.get_progress_summary(context.workspace_id)
    )
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(task_id: str, task_in: TaskUpdate, context: WorkspaceContext = Depends(get_workspace)):
    updated_task = task_service.update_task(task_id, task_in, context.workspace_id)
    if not updated_task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Task with ID '{task_id}' not found.")

    await manager.broadcast_all(context.workspace_id, "TASK_UPDATED", updated_task)
    if updated_task["status"] == "completed":
        from app.services import webhook_service

        webhook_service.dispatch(
            context.workspace_id, "task.completed", {"task_id": updated_task["task_id"], "title": updated_task["title"]}
        )
        await manager.broadcast_all(context.workspace_id, "TASK_COMPLETED", updated_task)
    await manager.broadcast_all(
        context.workspace_id, "PROGRESS_UPDATED", progress_service.get_progress_summary(context.workspace_id)
    )
    return updated_task


@router.get("/{task_id}/comments")
def list_task_comments(task_id: str, context: WorkspaceContext = Depends(get_workspace)):
    try:
        comments = comment_service.list_comments(context.workspace_id, task_id)
    except comment_service.CommentError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return {"task_id": task_id, "count": len(comments), "comments": comments}


@router.post("/{task_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_task_comment(
    task_id: str, payload: CommentCreate, context: WorkspaceContext = Depends(get_workspace)
):
    try:
        comment = comment_service.create_comment(
            context.workspace_id, task_id, context.user_id, payload.body
        )
    except comment_service.CommentError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    from app.services import webhook_service

    webhook_service.dispatch(
        context.workspace_id,
        "comment.created",
        {"task_id": task_id, "comment_id": comment["comment_id"], "by": context.user_id},
    )
    await manager.broadcast_all(
        context.workspace_id, "COMMENT_CREATED", {"task_id": task_id, "comment": comment}
    )
    return comment
