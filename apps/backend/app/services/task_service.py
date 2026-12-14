import uuid
from datetime import date, datetime
from typing import Dict, Any, List, Optional
from app.core.store import db
from app.schemas.task import TaskCreate, TaskUpdate


def _refresh_from_database(workspace_id: str, collection: str) -> None:
    """Make a read see another instance's writes.

    Reads are served from the in-memory store. With one instance that is exact; with two, the
    second would serve its start-up snapshot. This pulls the workspace's rows for one
    collection out of the database first, which is one query per read and no full reload.
    """
    from app.db import persistence

    refresher = {
        "tasks": persistence.refresh_tasks,
        "contexts": persistence.refresh_contexts,
        "comments": persistence.refresh_comments,
    }.get(collection)
    if refresher is None:
        return
    try:
        refresher(workspace_id)
    except Exception:  # pragma: no cover - a read must not fail because a refresh did
        import logging

        logging.getLogger("teamos.reads").exception("Could not refresh %s from the database", collection)


def with_overdue(task: Dict[str, Any]) -> Dict[str, Any]:
    """A copy of the task with `overdue` computed, so no caller has to remember to."""
    enriched = dict(task)
    due = task.get("due_date")
    enriched["overdue"] = bool(due) and task.get("status") != "completed" and due < date.today().isoformat()
    return enriched


class TaskService:
    def create_task(self, task_in: TaskCreate, workspace_id: str) -> Dict[str, Any]:
        task_id = f"task-{uuid.uuid4().hex[:8]}"
        total = len(task_in.checklist)
        completed = sum(1 for item in task_in.checklist if item.completed)
        progress = int((completed / total) * 100) if total > 0 else 0

        if progress == 100:
            status = "completed"
        elif progress > 0:
            status = "in-progress"
        else:
            status = "todo"

        new_task = {
            "task_id": task_id,
            "workspace_id": workspace_id,
            "created_at": datetime.now(),
            "title": task_in.title,
            "assignee": task_in.assignee,
            "status": status,
            "progress": progress,
            "checklist": [{"title": item.title, "completed": item.completed} for item in task_in.checklist],
            "due_date": task_in.due_date or None,
        }
        db.tasks[task_id] = new_task
        from app.db import persistence

        persistence.save_task(new_task)
        return with_overdue(new_task)

    def get_task(self, task_id: str, workspace_id: str) -> Optional[Dict[str, Any]]:
        _refresh_from_database(workspace_id, "tasks")
        task = db.tasks.get(task_id)
        if task is None or task["workspace_id"] != workspace_id:
            return None
        return with_overdue(task)

    def list_tasks(self, workspace_id: str) -> List[Dict[str, Any]]:
        _refresh_from_database(workspace_id, "tasks")
        return [
            with_overdue(t) for t in db.tasks.values() if t["workspace_id"] == workspace_id
        ]

    def update_task(self, task_id: str, task_in: TaskUpdate, workspace_id: str) -> Optional[Dict[str, Any]]:
        task = self.get_task(task_id, workspace_id)
        if task is None:
            return None

        if task_in.title is not None:
            task["title"] = task_in.title
        if task_in.assignee is not None:
            task["assignee"] = task_in.assignee
        if task_in.checklist is not None:
            task["checklist"] = [{"title": item.title, "completed": item.completed} for item in task_in.checklist]
        if task_in.due_date is not None:
            # An empty string clears the date; a value must be a real calendar date.
            if task_in.due_date == "":
                task["due_date"] = None
            else:
                try:
                    date.fromisoformat(task_in.due_date)
                except ValueError as exc:
                    raise ValueError("due_date must be a real date in YYYY-MM-DD form") from exc
                task["due_date"] = task_in.due_date

        if task["checklist"]:
            total = len(task["checklist"])
            completed = sum(1 for item in task["checklist"] if item["completed"])
            task["progress"] = int((completed / total) * 100)

        if task_in.progress is not None and task_in.checklist is None:
            task["progress"] = task_in.progress

        if task_in.status is not None:
            task["status"] = task_in.status
        elif task["progress"] == 100:
            task["status"] = "completed"
        elif task["progress"] > 0:
            task["status"] = "in-progress"
        else:
            task["status"] = "todo"

        from app.db import persistence

        persistence.save_task(task)
        return with_overdue(task)
