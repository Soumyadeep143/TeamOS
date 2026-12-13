import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from app.core.store import db


class NotificationService:
    def list_notifications(self, workspace_id: str) -> List[Dict[str, Any]]:
        items = [n for n in db.notifications.values() if n["workspace_id"] == workspace_id]
        return sorted(items, key=lambda n: n["created_at"], reverse=True)

    def create_notification(
        self, workspace_id: str, type_: str, message: str, data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        notification_id = f"notif-{uuid.uuid4().hex[:8]}"
        notification = {
            "notification_id": notification_id,
            "workspace_id": workspace_id,
            "type": type_,
            "message": message,
            "data": data or {},
            "read": False,
            "created_at": datetime.now(),
        }
        db.notifications[notification_id] = notification
        from app.db import persistence

        persistence.save_notification(notification)
        return notification

    def mark_read(self, notification_id: str, workspace_id: str) -> Optional[Dict[str, Any]]:
        notification = db.notifications.get(notification_id)
        if not notification or notification["workspace_id"] != workspace_id:
            return None
        notification["read"] = True
        return notification
