"""Managing a workspace's webhooks and reading their delivery log. Owner or admin only."""
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.core.audit import audit_log
from app.core.auth import ROLE_RANK, Principal, get_principal
from app.core.store import db
from app.services import webhook_service

router = APIRouter(prefix="/workspace", tags=["webhooks"])


class WebhookCreate(BaseModel):
    url: str = Field(..., min_length=8, max_length=500)
    events: List[str] = Field(default_factory=list)
    # "signed" is a JSON POST with an HMAC header. "slack" is Slack's message shape to an incoming
    # webhook URL, which carries no secret because Slack authenticates the URL itself.
    kind: Literal["signed", "slack"] = "signed"


class WebhookState(BaseModel):
    active: bool


def _require_admin(workspace_id: str, principal: Principal) -> None:
    role = db.role_for(workspace_id, principal.user_id)
    if ROLE_RANK.get(role or "", 0) < ROLE_RANK["admin"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action requires the admin role")


@router.post("/{workspace_id}/webhooks", status_code=status.HTTP_201_CREATED)
def create_webhook(workspace_id: str, payload: WebhookCreate, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    try:
        created = webhook_service.create_endpoint(
            workspace_id, payload.url, payload.events, principal.user_id, payload.kind
        )
    except webhook_service.WebhookError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    audit_log.record(
        "webhook.created", workspace_id=workspace_id, actor=principal.user_id, target=created["endpoint_id"]
    )
    return created


@router.get("/{workspace_id}/webhooks")
def list_webhooks(workspace_id: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    endpoints = webhook_service.list_endpoints(workspace_id)
    return {"workspace_id": workspace_id, "count": len(endpoints), "webhooks": endpoints}


@router.patch("/{workspace_id}/webhooks/{endpoint_id}")
def set_webhook_state(
    workspace_id: str, endpoint_id: str, payload: WebhookState, principal: Principal = Depends(get_principal)
):
    _require_admin(workspace_id, principal)
    try:
        return webhook_service.set_active(workspace_id, endpoint_id, payload.active, principal.user_id)
    except webhook_service.WebhookError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post("/{workspace_id}/webhooks/{endpoint_id}/rotate")
def rotate_webhook_secret(workspace_id: str, endpoint_id: str, principal: Principal = Depends(get_principal)):
    """Replaces the signing secret and returns it once. The old one stops verifying immediately."""
    _require_admin(workspace_id, principal)
    try:
        return webhook_service.rotate_secret(workspace_id, endpoint_id, principal.user_id)
    except webhook_service.WebhookError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.delete("/{workspace_id}/webhooks/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_webhook(workspace_id: str, endpoint_id: str, principal: Principal = Depends(get_principal)):
    _require_admin(workspace_id, principal)
    try:
        webhook_service.delete_endpoint(workspace_id, endpoint_id, principal.user_id)
    except webhook_service.WebhookError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return None


@router.get("/{workspace_id}/webhooks/deliveries")
def list_deliveries(
    workspace_id: str,
    endpoint_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(get_principal),
):
    _require_admin(workspace_id, principal)
    deliveries = webhook_service.list_deliveries(workspace_id, endpoint_id, limit)
    return {"workspace_id": workspace_id, "count": len(deliveries), "deliveries": deliveries}
