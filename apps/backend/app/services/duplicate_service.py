from typing import Any, Dict
from app.core.store import db
from app.services.hydra_service import hydra_service


class DuplicateService:
    def check_duplicate_document(self, workspace_id: str, title: str, text: str) -> Dict[str, Any]:
        """Similarity check against existing context in the same workspace (FR-20 to FR-22)."""
        self._sync_existing_contexts(workspace_id)

        match = hydra_service.find_similar(title, text, threshold=0.8)
        if not match:
            return {"duplicate_found": False, "similarity_score": 0, "suggested_actions": []}

        matched = db.contexts.get(match["document_id"], {})
        if matched.get("workspace_id") != workspace_id:
            return {"duplicate_found": False, "similarity_score": 0, "suggested_actions": []}

        return {
            "duplicate_found": True,
            "similarity_score": match["similarity_score"],
            "matched_context_id": match["document_id"],
            "matched_title": match["title"],
            "created_by": matched.get("created_by", "a teammate"),
            "suggested_actions": ["Merge", "Ignore", "Replace", "Create New Version"],
        }

    def _sync_existing_contexts(self, workspace_id: str) -> None:
        for ctx_id, ctx in db.contexts.items():
            if ctx["workspace_id"] != workspace_id:
                continue
            hydra_service.index_document(ctx_id, ctx["title"], ctx.get("summary") or ctx.get("title", ""))
