"""Comments on tasks, and the workspace activity feed.

Both are workspace-scoped at the point of the read: a comment is fetched by its own
workspace id rather than by joining through its task, so a scoping mistake cannot leak one
workspace's discussion into another.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List

from app.core.audit import audit_log
from app.core.store import db

MAX_BODY = 2000


class CommentError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def create_comment(workspace_id: str, task_id: str, author_id: str, body: str) -> Dict[str, Any]:
    cleaned = (body or "").strip()
    if not cleaned:
        raise CommentError("A comment needs some text.")
    if len(cleaned) > MAX_BODY:
        raise CommentError(f"A comment is limited to {MAX_BODY} characters.", status_code=413)

    task = db.tasks.get(task_id)
    if task is None or task["workspace_id"] != workspace_id:
        raise CommentError("Task not found in this workspace.", status_code=404)

    comment = {
        "comment_id": f"cmt-{uuid.uuid4().hex[:10]}",
        "workspace_id": workspace_id,
        "task_id": task_id,
        "author_id": author_id,
        "body": cleaned,
        "created_at": datetime.now(),
    }
    db.comments[comment["comment_id"]] = comment
    from app.db import persistence

    persistence.save_comment(comment)
    audit_log.record(
        "comment.created", workspace_id=workspace_id, actor=author_id, target=task_id, length=len(cleaned)
    )
    return comment


def list_comments(workspace_id: str, task_id: str) -> List[Dict[str, Any]]:
    from app.services.task_service import _refresh_from_database

    _refresh_from_database(workspace_id, "comments")
    task = db.tasks.get(task_id)
    if task is None or task["workspace_id"] != workspace_id:
        raise CommentError("Task not found in this workspace.", status_code=404)
    found = [c for c in db.comments.values() if c["task_id"] == task_id and c["workspace_id"] == workspace_id]
    return sorted(found, key=lambda c: c["created_at"])


def delete_comment(comment_id: str, workspace_id: str, requester_id: str, requester_role: str) -> None:
    comment = db.comments.get(comment_id)
    if comment is None or comment["workspace_id"] != workspace_id:
        raise CommentError("Comment not found.", status_code=404)
    if comment["author_id"] != requester_id and requester_role not in ("admin", "owner"):
        raise CommentError("Only the author or a workspace admin can delete a comment.", status_code=403)
    del db.comments[comment_id]
    from app.db import persistence

    persistence.delete_comment(comment_id)
    audit_log.record("comment.deleted", workspace_id=workspace_id, actor=requester_id, target=comment["task_id"])


def activity(workspace_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    """The workspace's history, readable by any member: what happened, who, and to what."""
    return [record.as_dict() for record in audit_log.recent(workspace_id, limit=limit)]
