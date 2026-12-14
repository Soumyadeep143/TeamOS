from datetime import datetime
import uuid
from typing import Dict, List, Any, Optional

DEMO_WORKSPACE_ID = "demo-workspace-123"


def member_key(workspace_id: str, user_id: str) -> str:
    """Members are scoped to a workspace: the same person can be in two workspaces."""
    return f"{workspace_id}::{user_id}"


class MemoryStore:
    """In-process store.

    Every entity carries a workspace_id and every read filters on it. The store is
    still in memory (see PRODUCTION_AUDIT.md); the scoping is what makes the
    authorisation layer meaningful rather than decorative.
    """

    def __init__(self) -> None:
        self.workspaces: Dict[str, Dict[str, Any]] = {}
        self.members: Dict[str, Dict[str, Any]] = {}
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self.contexts: Dict[str, Dict[str, Any]] = {}
        self.notifications: Dict[str, Dict[str, Any]] = {}
        # workspace_id -> {user_id: role}
        self.memberships: Dict[str, Dict[str, str]] = {}
        # invite token -> invite record. Tokens are the only way into a workspace that
        # the caller did not create: a workspace id is not a secret.
        self.invites: Dict[str, Dict[str, Any]] = {}
        # comment_id -> comment. Workspace-scoped like everything else.
        self.comments: Dict[str, Dict[str, Any]] = {}
        # saved_id -> saved item. One member's collection, so reads filter on owner_id.
        self.saved: Dict[str, Dict[str, Any]] = {}
        # key_id -> api key record. Only the hash of the secret is ever stored.
        self.api_keys: Dict[str, Dict[str, Any]] = {}
        self.webhook_endpoints: Dict[str, Dict[str, Any]] = {}
        self.webhook_deliveries: Dict[str, Dict[str, Any]] = {}
        self._init_demo_data()

    # ---- membership helpers -------------------------------------------------
    def role_for(self, workspace_id: str, user_id: str) -> Optional[str]:
        return self.memberships.get(workspace_id, {}).get(user_id)

    def is_member(self, workspace_id: str, user_id: str) -> bool:
        return self.role_for(workspace_id, user_id) is not None

    def add_member(self, workspace_id: str, user_id: str, role: str = "member") -> None:
        self.memberships.setdefault(workspace_id, {})[user_id] = role
        workspace = self.workspaces.get(workspace_id)
        if workspace is not None and user_id not in workspace["members"]:
            workspace["members"].append(user_id)
        key = member_key(workspace_id, user_id)
        if key not in self.members:
            self.members[key] = {
                "user_id": user_id,
                "workspace_id": workspace_id,
                "display_name": f"User {user_id[-4:]}",
                "status": "online",
                "current_activity": "Joined workspace",
                "availability": [],
                "progress": 0,
            }
        # Write through when a database is configured; a no-op otherwise.
        from app.db import persistence

        persistence.save_membership(workspace_id, user_id, role)
        persistence.save_member(self.members[key])
        workspace = self.workspaces.get(workspace_id)
        if workspace is not None:
            persistence.save_workspace(workspace)

    def workspaces_for(self, user_id: str) -> List[str]:
        return sorted(ws for ws, roles in self.memberships.items() if user_id in roles)

    def member(self, workspace_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        return self.members.get(member_key(workspace_id, user_id))

    def workspace_members(self, workspace_id: str) -> List[Dict[str, Any]]:
        return [m for m in self.members.values() if m["workspace_id"] == workspace_id]

    # ---- demo seed ----------------------------------------------------------
    def _init_demo_data(self) -> None:
        ws_id = DEMO_WORKSPACE_ID
        self.workspaces[ws_id] = {
            "workspace_id": ws_id,
            "name": "TeamOS Demo Workspace",
            "description": "Welcome to your collaborative browser sandbox",
            "created_at": datetime.now(),
            "members": ["user-1", "user-2"],
            "projects": ["Hackathon MVP"],
        }
        self.memberships[ws_id] = {"user-1": "owner", "user-2": "member"}

        self.members[member_key(ws_id, "user-1")] = {
            "user_id": "user-1",
            "workspace_id": ws_id,
            "display_name": "Soumyadeep",
            "status": "online",
            "current_activity": "Researching Browser Use",
            "availability": [{"day": "Monday", "start_time": "18:00", "end_time": "23:00"}],
            "progress": 78,
        }
        self.members[member_key(ws_id, "user-2")] = {
            "user_id": "user-2",
            "workspace_id": ws_id,
            "display_name": "John Doe",
            "status": "busy",
            "current_activity": "Editing documentation",
            "availability": [{"day": "Monday", "start_time": "17:00", "end_time": "22:00"}],
            "progress": 45,
        }

        task1_id = "task-1"
        self.tasks[task1_id] = {
            "task_id": task1_id,
            "workspace_id": ws_id,
            "created_at": datetime.now(),
            "title": "Build FastAPI backend endpoints",
            "assignee": "user-1",
            "status": "in-progress",
            "progress": 50,
            "checklist": [
                {"title": "Initialize models", "completed": True},
                {"title": "Define Pydantic schemas", "completed": True},
                {"title": "Implement database migrations", "completed": False},
                {"title": "Hook up live websockets", "completed": False},
            ],
            # The seeded task carries the column every task has, so the store and the
            # schema cannot drift apart without a test noticing.
            "due_date": None,
        }

        ctx1_id = "ctx-1"
        self.contexts[ctx1_id] = {
            "context_id": ctx1_id,
            "workspace_id": ws_id,
            "type": "page",
            "title": "Browser Use Competitor Analysis",
            "url": "https://github.com/browser-use/browser-use",
            "summary": "GitHub repository for Browser Use agent framework.",
            "created_by": "user-1",
            "created_at": datetime.now(),
            "metadata": {},
            "visibility": "workspace",
        }


db = MemoryStore()
