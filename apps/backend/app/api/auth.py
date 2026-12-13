"""Authentication endpoints.

`/auth/me` describes the caller and the workspaces they can reach, which is what
the extension uses on start-up. `/auth/dev-token` exists only in local auth mode:
it mints the same HS256 token the test suite uses, so a developer can run the
extension against a local backend without a Supabase project. In supabase mode
the route returns 404 and tokens come from Supabase.
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.auth import WorkspaceContext, get_principal, get_workspace
from app.core.security import Principal, TokenError, auth_mode, issue_local_token
from app.core.rate_limit import client_key, dev_token_limiter
from app.core.store import db

logger = logging.getLogger("teamos.api.auth")
router = APIRouter(prefix="/auth", tags=["auth"])


class DevTokenRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    email: Optional[str] = None
    ttl_seconds: int = Field(default=3600, ge=60, le=86400)


class IdentityResponse(BaseModel):
    user_id: str
    email: Optional[str]
    workspaces: List[dict]
    workspace_id: str
    role: str


@router.get("/me", response_model=IdentityResponse)
def whoami(context: WorkspaceContext = Depends(get_workspace)):
    workspaces = [
        {"workspace_id": ws_id, "role": db.role_for(ws_id, context.user_id)}
        for ws_id in db.workspaces_for(context.user_id)
    ]
    return IdentityResponse(
        user_id=context.user_id,
        email=context.principal.email,
        workspaces=workspaces,
        workspace_id=context.workspace_id,
        role=context.role,
    )


LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


@router.post("/dev-token")
def dev_token(payload: DevTokenRequest, request: Request):
    """
    Development tokens, minted only in local auth mode and only for a client on
    the loopback interface. A deployed instance in local mode therefore does not
    hand out tokens to the internet, and supabase mode answers 404.
    """
    # Twenty a minute from one client: enough for a developer restarting the panel,
    # not enough to walk a list of user ids looking for a workspace to join.
    dev_token_limiter.check(client_key(request))
    if auth_mode() != "local":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    client_host = request.client.host if request.client else ""
    if client_host not in LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Development tokens are only issued to loopback clients",
        )
    try:
        token = issue_local_token(payload.user_id, payload.email, payload.ttl_seconds)
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"access_token": token, "token_type": "bearer", "expires_in": payload.ttl_seconds}


@router.get("/config")
def auth_config(principal: Principal = Depends(get_principal)):
    """Tells the client which auth mode the service runs. No secret is returned."""
    return {"mode": auth_mode(), "audience": "authenticated", "user_id": principal.user_id}
