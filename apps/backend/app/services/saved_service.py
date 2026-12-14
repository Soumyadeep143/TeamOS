"""Saved items: one member's collections.

Private to their owner by construction. A saved item carries the owner's id and every read filters
on it, so one member's collection is not a shared resource and cannot be reached by another member
even inside the same workspace. Saving an item you cannot see is refused, so a collection cannot be
used to read past a visibility rule.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.store import db
from app.services.context_service import ContextService

MAX_LABEL = 80


class SavedError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def save_item(
    workspace_id: str, owner_id: str, context_id: str, label: Optional[str], role: str = "member"
) -> Dict[str, Any]:
    contexts = ContextService()
    item = contexts.get_context(context_id, workspace_id)
    if item is None or not contexts.can_see(item, owner_id, role):
        raise SavedError("Shared item not found in this workspace.", status_code=404)

    cleaned = (label or "").strip() or None
    if cleaned and len(cleaned) > MAX_LABEL:
        raise SavedError(f"A label is limited to {MAX_LABEL} characters.", status_code=413)

    for existing in db.saved.values():
        if existing["owner_id"] == owner_id and existing["context_id"] == context_id:
            existing["label"] = cleaned  # re-saving moves it between collections
            return existing

    saved = {
        "saved_id": f"svd-{uuid.uuid4().hex[:10]}",
        "workspace_id": workspace_id,
        "owner_id": owner_id,
        "context_id": context_id,
        "label": cleaned,
        "created_at": datetime.now(),
    }
    db.saved[saved["saved_id"]] = saved
    from app.db import persistence

    persistence.save_saved_item(saved)
    return saved


def list_saved(workspace_id: str, owner_id: str) -> Dict[str, Any]:
    """The caller's own saved items, grouped by label, newest first, with the items resolved."""
    contexts = ContextService()
    mine = [s for s in db.saved.values() if s["workspace_id"] == workspace_id and s["owner_id"] == owner_id]
    mine.sort(key=lambda s: s["created_at"], reverse=True)

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for saved in mine:
        item = contexts.get_context(saved["context_id"], workspace_id)
        if item is None:
            continue
        groups.setdefault(saved["label"] or "Unsorted", []).append(
            {**contexts._with_signed_urls(item), "saved_id": saved["saved_id"], "saved_at": saved["created_at"]}
        )
    return {
        "workspace_id": workspace_id,
        "total": sum(len(items) for items in groups.values()),
        "collections": [
            {"label": label, "count": len(items), "items": items} for label, items in sorted(groups.items())
        ],
    }


def unsave(workspace_id: str, owner_id: str, context_id: str) -> None:
    for saved_id, saved in list(db.saved.items()):
        if saved["workspace_id"] == workspace_id and saved["owner_id"] == owner_id and saved["context_id"] == context_id:
            del db.saved[saved_id]
            from app.db import persistence

            persistence.delete_saved_item(saved_id)
            return
    raise SavedError("That item is not in your saved list.", status_code=404)
