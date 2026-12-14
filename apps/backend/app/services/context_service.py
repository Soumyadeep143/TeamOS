import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from app.core.store import db
from app.schemas.context import ContextShare
from app.services.ai_engine_client import ai_engine_client
from app.services.storage_service import storage


class ContextService:
    def share_context(self, context_in: ContextShare, workspace_id: str, user_id: str) -> Dict[str, Any]:
        context_id = f"ctx-{uuid.uuid4().hex[:8]}"
        summary = self._generate_summary(context_in)

        metadata = dict(context_in.metadata or {})
        screenshot = metadata.pop("screenshot", None)
        if isinstance(screenshot, str) and screenshot.startswith("data:"):
            # The bytes go to private storage; the record keeps only the id.
            attachment = storage.store_data_url(workspace_id, context_id, user_id, screenshot)
            metadata["screenshot_attachment_id"] = attachment.attachment_id

        new_ctx = {
            "context_id": context_id,
            "workspace_id": workspace_id,
            "type": context_in.type,
            "title": context_in.title,
            "url": context_in.url,
            "summary": summary,
            "created_by": user_id,
            "created_at": datetime.now(),
            "metadata": metadata,
            "visibility": context_in.visibility,
        }

        db.contexts[context_id] = new_ctx
        from app.db import persistence

        persistence.save_context(new_ctx)
        return new_ctx

    def _generate_summary(self, context_in: ContextShare) -> Optional[str]:
        if context_in.text_content:
            result = ai_engine_client.summarize(context_in.text_content)
            return result["summary"]
        if context_in.type == "page":
            return f"Shared page '{context_in.title}' ({context_in.url})."
        if context_in.type == "highlight":
            return f"Shared a highlight from '{context_in.title}'."
        if context_in.type == "document":
            return f"Uploaded document '{context_in.title}'."
        return None

    def get_context(self, context_id: str, workspace_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        ctx = db.contexts.get(context_id)
        if ctx is None:
            return None
        if workspace_id is not None and ctx["workspace_id"] != workspace_id:
            return None
        return ctx

    def can_see(self, item: Dict[str, Any], viewer_id: str, role: str) -> bool:
        """Whether this viewer may read this item.

        'private' means the author and workspace admins; everything else is the workspace's.
        A missing visibility is treated as private rather than workspace, so an item whose
        visibility was never recorded is not the one that leaks.
        """
        if item.get("visibility", "private") == "workspace":
            return True
        return item.get("created_by") == viewer_id or role in ("admin", "owner")

    def list_feed(self, workspace_id: str, viewer_id: str = "", role: str = "member") -> List[Dict[str, Any]]:
        from app.services.task_service import _refresh_from_database

        _refresh_from_database(workspace_id, "contexts")
        items = [
            c
            for c in db.contexts.values()
            if c["workspace_id"] == workspace_id and self.can_see(c, viewer_id, role)
        ]
        return [self._with_signed_urls(item) for item in sorted(items, key=lambda x: x["created_at"], reverse=True)]

    def _with_signed_urls(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Adds a short-lived, workspace-bound URL for the screenshot, if any."""
        metadata = dict(item.get("metadata") or {})
        attachment_id = metadata.get("screenshot_attachment_id")
        if attachment_id:
            metadata["screenshot"] = storage.sign(attachment_id, item["workspace_id"])
        item = dict(item)
        item["metadata"] = metadata
        return item

    def search_context(
        self, query: str, workspace_id: str, viewer_id: str = "", role: str = "member"
    ) -> List[Dict[str, Any]]:
        from app.services.task_service import _refresh_from_database

        _refresh_from_database(workspace_id, "contexts")
        needle = (query or "").lower().strip()
        if not needle:
            return []
        matches = []
        for item in db.contexts.values():
            if item["workspace_id"] != workspace_id or not self.can_see(item, viewer_id, role):
                continue
            haystack = " ".join(
                str(item.get(field) or "") for field in ("title", "summary", "url", "type")
            ).lower()
            if needle in haystack:
                matches.append(item)
        return [self._with_signed_urls(m) for m in sorted(matches, key=lambda x: x["created_at"], reverse=True)]

    def set_visibility(self, context_id: str, workspace_id: str, visibility: str) -> Optional[Dict[str, Any]]:
        item = self.get_context(context_id, workspace_id)
        if item is None:
            return None
        item["visibility"] = visibility
        from app.db import persistence

        persistence.save_context(item)
        return item
