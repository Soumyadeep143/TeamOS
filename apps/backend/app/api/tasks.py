import logging
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from app.core.auth import WorkspaceContext, get_workspace
from app.schemas.task import TaskCreate, TaskUpdate, TaskResponse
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
        await manager.broadcast_all(context.workspace_id, "TASK_COMPLETED", updated_task)
    await manager.broadcast_all(
        context.workspace_id, "PROGRESS_UPDATED", progress_service.get_progress_summary(context.workspace_id)
    )
    return updated_task
