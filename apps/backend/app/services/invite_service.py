"""Workspace invitations.

The rule this exists to enforce: a workspace id is not a credential. Before this, the
join route treated the invite code as the workspace id and added the caller as a member of
any workspace whose id they knew, which meant isolation depended on nobody ever seeing an
id that appears in every URL, log line and audit record.

An invitation is a random token with a role, an expiry and a use count. Only an owner or an
admin of that workspace can mint one, and only a live token adds a member.
"""
from __future__ import annotations

import secrets
import time
from typing import Any, Dict, List, Optional

from app.core.store import db

DEFAULT_TTL_SECONDS = 7 * 24 * 3600
INVITABLE_ROLES = ("member", "admin")


class InviteError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _now() -> float:
    return time.time()


def create_invite(
    workspace_id: str,
    created_by: str,
    role: str = "member",
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    max_uses: int = 1,
) -> Dict[str, Any]:
    if workspace_id not in db.workspaces:
        raise InviteError("workspace not found", status_code=404)
    if role not in INVITABLE_ROLES:
        raise InviteError(f"role must be one of {', '.join(INVITABLE_ROLES)}", status_code=400)
    if max_uses < 1:
        raise InviteError("max_uses must be at least 1", status_code=400)

    token = secrets.token_urlsafe(24)
    invite = {
        "invite_code": token,
        "workspace_id": workspace_id,
        "role": role,
        "created_by": created_by,
        "created_at": _now(),
        "expires_at": _now() + ttl_seconds,
        "max_uses": max_uses,
        "uses": 0,
        "revoked": False,
        "accepted_by": [],
    }
    db.invites[token] = invite
    return invite


def public_view(invite: Dict[str, Any]) -> Dict[str, Any]:
    """What an admin may see. The token itself is not echoed back by the list route."""
    return {
        "workspace_id": invite["workspace_id"],
        "role": invite["role"],
        "created_by": invite["created_by"],
        "created_at": invite["created_at"],
        "expires_at": invite["expires_at"],
        "max_uses": invite["max_uses"],
        "uses": invite["uses"],
        "revoked": invite["revoked"],
        "accepted_by": list(invite["accepted_by"]),
        "expired": invite["expires_at"] <= _now(),
        "exhausted": invite["uses"] >= invite["max_uses"],
    }


def list_invites(workspace_id: str) -> List[Dict[str, Any]]:
    return [public_view(i) for i in db.invites.values() if i["workspace_id"] == workspace_id]


def revoke_invite(workspace_id: str, invite_code: str) -> None:
    invite = db.invites.get(invite_code)
    if invite is None or invite["workspace_id"] != workspace_id:
        raise InviteError("invitation not found", status_code=404)
    invite["revoked"] = True


def _live(invite: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if invite is None:
        raise InviteError("That invitation is not valid.", status_code=404)
    if invite["revoked"]:
        raise InviteError("That invitation has been revoked.", status_code=410)
    if invite["expires_at"] <= _now():
        raise InviteError("That invitation has expired.", status_code=410)
    if invite["uses"] >= invite["max_uses"]:
        raise InviteError("That invitation has already been used.", status_code=410)
    return invite


def accept_invite(invite_code: str, user_id: str) -> Dict[str, Any]:
    invite = _live(db.invites.get(invite_code))
    workspace_id = invite["workspace_id"]
    if workspace_id not in db.workspaces:
        raise InviteError("workspace not found", status_code=404)

    existing = db.role_for(workspace_id, user_id)
    if existing is not None:
        # Already a member: joining again must not quietly change their role.
        return db.workspaces[workspace_id]

    invite["uses"] += 1
    invite["accepted_by"].append(user_id)
    db.add_member(workspace_id, user_id, role=invite["role"])
    return db.workspaces[workspace_id]
