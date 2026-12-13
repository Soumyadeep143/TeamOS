"""Request authentication and workspace authorisation.

Every route that touches workspace data depends on `WorkspaceContext`, which
resolves the workspace from the `X-Workspace-Id` header (or a `workspace_id`
query parameter) and refuses anything the caller is not a member of. There is no
route in this service that reads workspace data without it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import Principal, TokenError, verify_token
from app.core.store import db

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_RANK = {"member": 1, "admin": 2, "owner": 3}


@dataclass
class WorkspaceContext:
    workspace_id: str
    principal: Principal
    role: str

    @property
    def user_id(self) -> str:
        return self.principal.user_id


def get_principal(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Principal:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return verify_token(credentials.credentials)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from exc


def get_workspace(
    principal: Principal = Depends(get_principal),
    x_workspace_id: Optional[str] = Header(default=None, alias="X-Workspace-Id"),
    ws: Optional[str] = Query(default=None, description="Workspace id, if the header is not used"),
) -> WorkspaceContext:
    requested = x_workspace_id or ws
    if requested:
        role = db.role_for(requested, principal.user_id)
        if role is None:
            # Deliberately the same answer whether the workspace exists or not,
            # so the response does not confirm which ids are real.
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a member of this workspace",
            )
        return WorkspaceContext(workspace_id=requested, principal=principal, role=role)

    available = db.workspaces_for(principal.user_id)
    if not available:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No workspace is available to this account",
        )
    primary = available[0]
    return WorkspaceContext(
        workspace_id=primary,
        principal=principal,
        role=db.role_for(primary, principal.user_id) or "member",
    )


def require_role(minimum: str):
    """Dependency factory for routes that need more than membership."""

    def dependency(context: WorkspaceContext = Depends(get_workspace)) -> WorkspaceContext:
        if ROLE_RANK.get(context.role, 0) < ROLE_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires the {minimum} role",
            )
        return context

    return dependency


def require_self_or_role(user_id: str, context: WorkspaceContext, minimum: str = "admin") -> None:
    """A member may act on their own record; acting on someone else needs a role."""
    if user_id == context.user_id:
        return
    if ROLE_RANK.get(context.role, 0) < ROLE_RANK[minimum]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only change your own presence in this workspace",
        )
