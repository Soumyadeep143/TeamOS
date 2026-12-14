"""Managing a workspace's API keys. Owner or admin only, and the secret is shown once."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core import api_keys
from app.core.audit import audit_log
from app.core.auth import ROLE_RANK, Principal, get_principal
from app.core.store import db

router = APIRouter(prefix="/workspace", tags=["api-keys"])


class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    scopes: List[str] = Field(default_factory=lambda: ["read"], description="read and/or write")


def _require_admin(workspace_id: str, principal: Principal) -> None:
    role = db.role_for(workspace_id, principal.user_id)
    if ROLE_RANK.get(role or "", 0) < ROLE_RANK["admin"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action requires the admin role")


@router.post("/{workspace_id}/api-keys", status_code=status.HTTP_201_CREATED)
def create_api_key(
    workspace_id: str, payload: ApiKeyCreate, principal: Principal = Depends(get_principal)
):
    _require_admin(workspace_id, principal)
    try:
        created = api_keys.create_key(workspace_id, payload.name, payload.scopes, principal.user_id)
    except api_keys.ApiKeyError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    audit_log.record(
        "api_key.created",
        workspace_id=workspace_id,
        actor=principal.user_id,
        target=created["key_id"],
        scopes=created["scopes"],
    )
    return created


@router.get("/{workspace_id}/api-keys")
def list_api_keys(workspace_id: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    keys = api_keys.list_keys(workspace_id)
    return {"workspace_id": workspace_id, "count": len(keys), "keys": keys}


@router.delete("/{workspace_id}/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(workspace_id: str, key_id: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    try:
        api_keys.revoke_key(workspace_id, key_id)
    except api_keys.ApiKeyError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    audit_log.record("api_key.revoked", workspace_id=workspace_id, actor=principal.user_id, target=key_id)
    return None
