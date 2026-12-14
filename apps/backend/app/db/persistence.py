"""Write-through persistence: the in-memory store stays the working set.

The API's reads all go through the in-memory store, which is where the
workspace-scoped shape lives. When a Postgres URL is configured, every mutation is
also written here, and the store is filled from the database at startup, so a
restart keeps the workspace instead of resetting to the demo seed.

What this deliberately is not:

- Reads do not go to the database yet. The store is loaded once at startup. That is
  fine for a single API instance and is recorded in ROADMAP.md as the next step,
  together with the multi-instance caveat it implies.
- It never writes the demo seed into a real database. A database with no workspaces
  is treated as empty and the seed stays in memory only.

Every function here is a no-op when persistence is disabled, so the SQLite test
suite and a database-less deployment behave exactly as before.
"""
from datetime import datetime
from typing import Any, Dict, Iterable, Optional

from sqlalchemy import select

from app.core.store import MemoryStore, member_key
from app.db.models import Context, Member, Membership, Notification, Task, Workspace
from app.db.session import enabled, session_scope


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):
        return datetime.utcfromtimestamp(value)
    return datetime.utcnow()


# ---- writes -----------------------------------------------------------------


def save_workspace(workspace: Dict[str, Any]) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.get(Workspace, workspace["workspace_id"])
        if row is None:
            row = Workspace(workspace_id=workspace["workspace_id"])
            session.add(row)
        row.name = workspace.get("name") or workspace["workspace_id"]
        row.description = workspace.get("description")
        row.created_at = _as_datetime(workspace.get("created_at"))
        row.projects = list(workspace.get("projects") or [])


def save_membership(workspace_id: str, user_id: str, role: str) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.scalars(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user_id
            )
        ).first()
        if row is None:
            row = Membership(workspace_id=workspace_id, user_id=user_id, created_at=datetime.utcnow())
            session.add(row)
        row.role = role


def save_member(member: Dict[str, Any]) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.scalars(
            select(Member).where(
                Member.workspace_id == member["workspace_id"], Member.user_id == member["user_id"]
            )
        ).first()
        if row is None:
            row = Member(workspace_id=member["workspace_id"], user_id=member["user_id"])
            session.add(row)
        row.display_name = member.get("display_name") or member["user_id"]
        row.status = member.get("status") or "offline"
        row.current_activity = member.get("current_activity")
        row.availability = list(member.get("availability") or [])
        row.progress = int(member.get("progress") or 0)


def save_task(task: Dict[str, Any]) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.get(Task, task["task_id"])
        if row is None:
            row = Task(task_id=task["task_id"], workspace_id=task["workspace_id"])
            session.add(row)
        row.title = task.get("title") or ""
        row.assignee = task.get("assignee")
        row.status = task.get("status") or "todo"
        row.progress = int(task.get("progress") or 0)
        row.checklist = list(task.get("checklist") or [])
        row.due_date = task.get("due_date") or None
        row.created_at = _as_datetime(task.get("created_at"))


def save_context(context: Dict[str, Any]) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.get(Context, context["context_id"])
        if row is None:
            row = Context(context_id=context["context_id"], workspace_id=context["workspace_id"])
            session.add(row)
        row.type = context.get("type") or "note"
        row.title = context.get("title") or ""
        row.url = context.get("url")
        row.summary = context.get("summary")
        row.created_by = context.get("created_by") or ""
        row.created_at = _as_datetime(context.get("created_at"))
        row.metadata_json = dict(context.get("metadata") or {})
        row.visibility = context.get("visibility") or "workspace"


def save_notification(notification: Dict[str, Any]) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.get(Notification, notification["notification_id"])
        if row is None:
            row = Notification(
                notification_id=notification["notification_id"],
                workspace_id=notification["workspace_id"],
            )
            session.add(row)
        row.type = notification.get("type") or "info"
        row.message = (notification.get("message") or "")[:500]
        row.data = dict(notification.get("data") or {})
        row.read = bool(notification.get("read"))
        row.created_at = _as_datetime(notification.get("created_at"))


def save_comment(comment: Dict[str, Any]) -> None:
    if not enabled():
        return
    from app.db.models import Comment

    with session_scope() as session:
        row = session.get(Comment, comment["comment_id"])
        if row is None:
            row = Comment(
                comment_id=comment["comment_id"],
                workspace_id=comment["workspace_id"],
                task_id=comment["task_id"],
            )
            session.add(row)
        row.author_id = comment.get("author_id") or ""
        row.body = comment.get("body") or ""
        row.created_at = _as_datetime(comment.get("created_at"))


def delete_comment(comment_id: str) -> None:
    if not enabled():
        return
    from app.db.models import Comment

    with session_scope() as session:
        row = session.get(Comment, comment_id)
        if row is not None:
            session.delete(row)


def save_webhook_endpoint(endpoint: Dict[str, Any]) -> None:
    if not enabled():
        return
    from app.db.models import WebhookEndpoint

    with session_scope() as session:
        row = session.get(WebhookEndpoint, endpoint["endpoint_id"])
        if row is None:
            row = WebhookEndpoint(endpoint_id=endpoint["endpoint_id"], workspace_id=endpoint["workspace_id"])
            session.add(row)
        row.url = endpoint["url"]
        row.events = endpoint["events"]
        row.kind = endpoint.get("kind", "signed")
        row.secret = endpoint.get("secret") or ""
        row.active = bool(endpoint.get("active", True))
        row.created_by = endpoint["created_by"]
        row.created_at = _as_datetime(endpoint.get("created_at"))


def save_webhook_delivery(delivery: Dict[str, Any]) -> None:
    if not enabled():
        return
    from app.db.models import WebhookDelivery

    with session_scope() as session:
        row = session.get(WebhookDelivery, delivery["delivery_id"])
        if row is None:
            row = WebhookDelivery(
                delivery_id=delivery["delivery_id"],
                endpoint_id=delivery["endpoint_id"],
                workspace_id=delivery["workspace_id"],
            )
            session.add(row)
        row.event = delivery["event"]
        row.payload = delivery["payload"]
        row.status = delivery["status"]
        row.attempts = delivery["attempts"]
        row.last_error = delivery.get("last_error")
        row.created_at = _as_datetime(delivery.get("created_at"))
        row.delivered_at = _as_datetime(delivery.get("delivered_at")) if delivery.get("delivered_at") else None


def delete_webhook_endpoint(endpoint_id: str) -> None:
    if not enabled():
        return
    from app.db.models import WebhookEndpoint

    with session_scope() as session:
        row = session.get(WebhookEndpoint, endpoint_id)
        if row is not None:
            session.delete(row)


def save_api_key(record: Dict[str, Any]) -> None:
    if not enabled():
        return
    from app.db.models import ApiKey

    with session_scope() as session:
        row = session.get(ApiKey, record["key_id"])
        if row is None:
            row = ApiKey(key_id=record["key_id"], workspace_id=record["workspace_id"])
            session.add(row)
        row.name = record["name"]
        row.prefix = record["prefix"]
        row.secret_hash = record["secret_hash"]
        row.scopes = record["scopes"]
        row.created_by = record["created_by"]
        row.created_at = _as_datetime(record.get("created_at"))
        row.last_used_at = _as_datetime(record.get("last_used_at")) if record.get("last_used_at") else None
        row.revoked_at = _as_datetime(record.get("revoked_at")) if record.get("revoked_at") else None


def save_saved_item(saved: Dict[str, Any]) -> None:
    if not enabled():
        return
    from app.db.models import SavedItem

    with session_scope() as session:
        row = session.get(SavedItem, saved["saved_id"])
        if row is None:
            row = SavedItem(
                saved_id=saved["saved_id"],
                workspace_id=saved["workspace_id"],
                owner_id=saved["owner_id"],
                context_id=saved["context_id"],
            )
            session.add(row)
        row.label = saved.get("label")
        row.created_at = _as_datetime(saved.get("created_at"))


def delete_saved_item(saved_id: str) -> None:
    if not enabled():
        return
    from app.db.models import SavedItem

    with session_scope() as session:
        row = session.get(SavedItem, saved_id)
        if row is not None:
            session.delete(row)


def delete_context(context_id: str) -> None:
    if not enabled():
        return
    with session_scope() as session:
        row = session.get(Context, context_id)
        if row is not None:
            session.delete(row)


# ---- startup load -----------------------------------------------------------


def load_into(store: MemoryStore) -> int:
    """Replace the store's contents with what the database holds.

    Returns the number of workspaces loaded. Zero means the database is empty, in
    which case the caller keeps the in-memory demo seed and nothing is written.
    """
    if not enabled():
        return 0

    with session_scope() as session:
        workspaces: Iterable[Workspace] = session.scalars(select(Workspace)).all()
        if not workspaces:
            return 0

        store.workspaces.clear()
        store.members.clear()
        store.tasks.clear()
        store.contexts.clear()
        store.notifications.clear()
        store.memberships.clear()

        for row in workspaces:
            store.workspaces[row.workspace_id] = {
                "workspace_id": row.workspace_id,
                "name": row.name,
                "description": row.description,
                "created_at": row.created_at,
                "members": [],
                "projects": list(row.projects or []),
            }

        for row in session.scalars(select(Membership)).all():
            store.memberships.setdefault(row.workspace_id, {})[row.user_id] = row.role
            workspace = store.workspaces.get(row.workspace_id)
            if workspace is not None and row.user_id not in workspace["members"]:
                workspace["members"].append(row.user_id)

        for row in session.scalars(select(Member)).all():
            store.members[member_key(row.workspace_id, row.user_id)] = {
                "user_id": row.user_id,
                "workspace_id": row.workspace_id,
                "display_name": row.display_name,
                "status": row.status,
                "current_activity": row.current_activity,
                "availability": list(row.availability or []),
                "progress": row.progress,
            }

        for row in session.scalars(select(Task)).all():
            store.tasks[row.task_id] = {
                "task_id": row.task_id,
                "workspace_id": row.workspace_id,
                "title": row.title,
                "assignee": row.assignee,
                "status": row.status,
                "progress": row.progress,
                "checklist": list(row.checklist or []),
                "due_date": getattr(row, "due_date", None),
                "created_at": row.created_at,
            }

        for row in session.scalars(select(Context)).all():
            store.contexts[row.context_id] = {
                "context_id": row.context_id,
                "workspace_id": row.workspace_id,
                "type": row.type,
                "title": row.title,
                "url": row.url,
                "summary": row.summary,
                "created_by": row.created_by,
                "created_at": row.created_at,
                "metadata": dict(row.metadata_json or {}),
                "visibility": getattr(row, "visibility", "workspace"),
            }

        for row in session.scalars(select(Notification)).all():
            store.notifications[row.notification_id] = {
                "notification_id": row.notification_id,
                "workspace_id": row.workspace_id,
                "type": row.type,
                "message": row.message,
                "data": dict(row.data or {}),
                "read": row.read,
                "created_at": row.created_at,
            }

        return len(store.workspaces)

# ---- targeted refreshes for reads ------------------------------------------
#
# Reads are served from the in-memory store, which is loaded at start-up. With one
# instance that is correct; with two, the second serves its start-up snapshot until it
# restarts. These refreshers pull one workspace's rows for one collection out of the
# database before a read, so a second instance sees what the first wrote. They are
# deliberately per-workspace rather than a full reload: one query per read, not five.


def _refresh(store, workspace_id: str, model, to_record, key_of) -> int:
    """Replace one workspace's rows in one collection with what the database holds."""
    if not enabled():
        return 0
    with session_scope() as session:
        rows = session.scalars(select(model).where(model.workspace_id == workspace_id)).all()
        for key in [k for k, v in store.items() if v.get("workspace_id") == workspace_id]:
            del store[key]
        for row in rows:
            record = to_record(row)
            store[key_of(record)] = record
        return len(rows)


def refresh_tasks(workspace_id: str) -> int:
    from app.core.store import db

    def to_record(row):
        return {
            "task_id": row.task_id,
            "workspace_id": row.workspace_id,
            "title": row.title,
            "assignee": row.assignee,
            "status": row.status,
            "progress": row.progress,
            "checklist": list(row.checklist or []),
            "due_date": getattr(row, "due_date", None),
            "created_at": row.created_at,
        }

    return _refresh(db.tasks, workspace_id, Task, to_record, lambda record: record["task_id"])


def refresh_contexts(workspace_id: str) -> int:
    from app.core.store import db

    def to_record(row):
        return {
            "context_id": row.context_id,
            "workspace_id": row.workspace_id,
            "type": row.type,
            "title": row.title,
            "url": row.url,
            "summary": row.summary,
            "created_by": row.created_by,
            "created_at": row.created_at,
            "metadata": dict(row.metadata_json or {}),
            "visibility": getattr(row, "visibility", "workspace"),
        }

    return _refresh(db.contexts, workspace_id, Context, to_record, lambda record: record["context_id"])


def refresh_comments(workspace_id: str) -> int:
    from app.core.store import db
    from app.db.models import Comment

    def to_record(row):
        return {
            "comment_id": row.comment_id,
            "workspace_id": row.workspace_id,
            "task_id": row.task_id,
            "author_id": row.author_id,
            "body": row.body,
            "created_at": row.created_at,
        }

    return _refresh(db.comments, workspace_id, Comment, to_record, lambda record: record["comment_id"])

