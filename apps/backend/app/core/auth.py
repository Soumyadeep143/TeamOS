"""Request authentication and workspace authorisation.

Every route that touches workspace data depends on `WorkspaceContext`, which
resolves the workspace from the `X-Workspace-Id` header (or a `workspace_id`
query parameter) and refuses anything the caller is not a member of. There is no
route in this service that reads workspace data without it.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.rate_limit import FixedWindowLimiter
from app.core.security import Principal, TokenError, auth_mode, verify_token
from app.core.store import db

logger = logging.getLogger("teamos.auth")
bearer_scheme = HTTPBearer(auto_error=False)

ROLE_RANK = {"member": 1, "admin": 2, "owner": 3}


def auto_provision_enabled() -> bool:
    """Whether a first sign-in with no membership creates a workspace.

    On by default in supabase mode, where an account can legitimately exist before
    anyone has invited it, and off in local mode, where the demo seed is the point
    and a fresh user id is a test fixture rather than a new person. An operator can
    turn it off in either mode with TEAMOS_AUTO_PROVISION=0.
    """
    setting = os.getenv("TEAMOS_AUTO_PROVISION", "").strip().lower()
    if setting in ("0", "false", "no"):
        return False
    if setting in ("1", "true", "yes"):
        return True
    return auth_mode() == "supabase"


def provision_workspace(principal: Principal) -> str:
    """Give a signed-in account with no membership a workspace of its own."""
    from app.schemas.workspace import WorkspaceCreate
    from app.services.workspace_service import WorkspaceService

    created = WorkspaceService().create_workspace(
        WorkspaceCreate(name="Personal workspace", description="Created on first sign-in"),
        principal.user_id,
    )
    from app.core.audit import audit_log

    audit_log.record(
        "membership.created",
        workspace_id=created["workspace_id"],
        actor=principal.user_id,
        target=principal.user_id,
        role="owner",
        reason="first sign-in",
    )
    logger.info("Provisioned workspace %s on first sign-in", created["workspace_id"])
    return created["workspace_id"]


@dataclass
class WorkspaceContext:
    workspace_id: str
    principal: Principal
    role: str

    @property
    def user_id(self) -> str:
        return self.principal.user_id


def _default_secret_over_the_wire(request: Request) -> bool:
    """Whether this request would authenticate with the development secret off-box.

    The built-in secret is in the repository, so a token signed with it proves nothing
    about who sent it. Production refuses to run in local mode at all, but a deployment
    that never set TEAMOS_ENV is indistinguishable from a clone, so the last line is
    here: with the built-in secret, only a loopback client is believed.
    """
    from app.core.config_guard import DEFAULT_LOCAL_SECRET, is_loopback_host
    from app.core.security import auth_mode, local_secret

    if auth_mode() != "local" or local_secret() != DEFAULT_LOCAL_SECRET:
        return False
    return not is_loopback_host(request.client.host if request.client else None)


API_KEY_PREFIX = "tk_"
# A key is a script, not a person: a burst is normal, a flood is not.
api_key_limiter = FixedWindowLimiter(limit=120, window_seconds=60)


def _principal_from_api_key(request: Request, secret: str) -> Principal:
    from app.core import api_keys

    record = api_keys.resolve(secret)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="That API key is not valid, or it has been revoked.",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )
    api_key_limiter.check(f"api-key:{record['key_id']}")
    return Principal(
        user_id=f"apikey:{record['key_id']}",
        email=None,
        claims={
            "api_key_id": record["key_id"],
            "workspace_id": record["workspace_id"],
            "scopes": api_keys.scopes_of(record),
            "created_by": record["created_by"],
        },
    )


def is_api_key(principal: Principal) -> bool:
    return principal.user_id.startswith("apikey:")


def get_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Principal:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if credentials.credentials.startswith(API_KEY_PREFIX):
        return _principal_from_api_key(request, credentials.credentials)

    if _default_secret_over_the_wire(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "This service is using its built-in development signing secret, which is public, "
                "so it only accepts tokens from this machine. Set TEAMOS_JWT_SECRET, or run with "
                "TEAMOS_ENV=production and a real auth mode."
            ),
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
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
    request: Request,
    principal: Principal = Depends(get_principal),
    x_workspace_id: Optional[str] = Header(default=None, alias="X-Workspace-Id"),
    ws: Optional[str] = Query(default=None, description="Workspace id, if the header is not used"),
) -> WorkspaceContext:
    if is_api_key(principal):
        return _workspace_for_api_key(request, principal, x_workspace_id or ws)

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
    if not available and auto_provision_enabled():
        available = [provision_workspace(principal)]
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


WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _workspace_for_api_key(request: Request, principal: Principal, requested: Optional[str]) -> WorkspaceContext:
    """A key acts in its own workspace and only within its scopes.

    The workspace is fixed by the key rather than chosen by the caller, so a key cannot be
    pointed at another workspace by changing a header. Writes need the `write` scope, checked
    here once rather than in every route.
    """
    key_workspace = principal.claims.get("workspace_id")
    if not key_workspace:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This API key has no workspace")
    if requested and requested != key_workspace:
        # Deliberately the same answer whether the workspace exists or not.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This API key is not valid for that workspace",
        )
    method = request.method
    scopes = principal.claims.get("scopes", [])
    creator_role = db.role_for(key_workspace, principal.claims.get("created_by") or "")

    # A key whose creator is no longer a member keeps reading and loses the ability to change
    # anything. It is reported as read-only rather than as a membership failure, so a script
    # does not have to interpret the difference between "you lost a scope" and "your owner left".
    read_only = "write" not in scopes or creator_role is None
    if method in WRITE_METHODS and read_only:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This API key has the read scope only",
        )

    role = creator_role or "member"
    if read_only:
        role = "member"
    return WorkspaceContext(workspace_id=key_workspace, principal=principal, role=role)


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
