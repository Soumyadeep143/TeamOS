from typing import List, Dict, Any, Optional
from app.core.store import db


class TimelineService:
    def get_timeline(self, workspace_id: str, filter_user: Optional[str] = None) -> List[Dict[str, Any]]:
        """Chronological event timeline from shared context and tasks inside one workspace."""
        workspace = db.workspaces.get(workspace_id, {})
        events: List[Dict[str, Any]] = []

        for ctx_id, ctx in db.contexts.items():
            if ctx["workspace_id"] != workspace_id:
                continue
            author = db.member(workspace_id, ctx["created_by"])
            events.append(
                {
                    "event_id": f"event-{ctx_id}",
                    "timestamp": ctx["created_at"],
                    "user": author["display_name"] if author else ctx["created_by"],
                    "user_id": ctx["created_by"],
                    "type": "context_share",
                    "message": f"shared a {ctx['type']}: '{ctx['title']}'",
                    "details": {"url": ctx.get("url"), "summary": ctx.get("summary")},
                }
            )

        for task_id, task in db.tasks.items():
            if task["workspace_id"] != workspace_id:
                continue
            assignee_id = task.get("assignee")
            assignee = db.member(workspace_id, assignee_id) if assignee_id else None
            events.append(
                {
                    "event_id": f"event-task-{task_id}",
                    "timestamp": workspace.get("created_at"),
                    "user": "System",
                    "user_id": "system",
                    "type": "task_create",
                    "message": f"created task: '{task['title']}' (Assigned to: {assignee['display_name'] if assignee else 'Unassigned'})",
                    "details": {"status": task["status"], "progress": task["progress"]},
                }
            )

        if filter_user:
            events = [e for e in events if e["user_id"] == filter_user]

        return sorted(events, key=lambda x: x["timestamp"], reverse=True)
