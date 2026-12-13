import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from app.core.store import db
from app.schemas.workspace import WorkspaceCreate


class WorkspaceService:
    def create_workspace(self, workspace_in: WorkspaceCreate, owner_id: str) -> Dict[str, Any]:
        workspace_id = f"ws-{uuid.uuid4().hex[:8]}"
        new_ws = {
            "workspace_id": workspace_id,
            "name": workspace_in.name,
            "description": workspace_in.description,
            "created_at": datetime.now(),
            "members": [owner_id],
            "projects": [],
        }
        db.workspaces[workspace_id] = new_ws
        from app.db import persistence

        persistence.save_workspace(new_ws)
        db.add_member(workspace_id, owner_id, role="owner")
        return new_ws

    def join_workspace(self, workspace_id: str, user_id: str, role: str = "member") -> Optional[Dict[str, Any]]:
        if workspace_id not in db.workspaces:
            return None
        db.add_member(workspace_id, user_id, role=role)
        return db.workspaces[workspace_id]

    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        return db.workspaces.get(workspace_id)

    def get_workspace_members(self, workspace_id: str) -> Optional[List[Dict[str, Any]]]:
        if workspace_id not in db.workspaces:
            return None
        for user_id in db.workspaces[workspace_id]["members"]:
            if db.member(workspace_id, user_id) is None:
                db.add_member(workspace_id, user_id)
        return db.workspace_members(workspace_id)
