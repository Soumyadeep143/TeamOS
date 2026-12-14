"""Outbound webhooks.

The policy for a webhook that keeps failing, which is the part that goes wrong elsewhere:

- A 2xx is delivered. A 4xx other than 429 is a refusal, not a hiccup: the endpoint said no, and
  repeating the request will not change its mind, so it fails immediately.
- A 429, a 5xx or a network error is retried on a fixed backoff: immediately, then 1m, 5m, 30m, 2h,
  6h. Six attempts over about nine hours, then the delivery is failed for good. There is no infinite
  queue: every delivery reaches a terminal state.
- An endpoint that fails ten deliveries in a row is disabled automatically, audited, and shown as
  disabled in the panel with an explicit enable. Silence is the failure mode worth designing against:
  a webhook that stopped arriving looks exactly like one that was never configured.

Every attempt is recorded with its status, attempt count and last error, so the log answers "is this
working" without reading application logs.

A Slack channel is the same machinery with a different destination kind rather than a second
integration with its own retry loop. `kind="slack"` posts Slack's message shape to an incoming
webhook URL, so a channel gets the same backoff, the same terminal dead state and the same delivery
log as a signed endpoint. Two differences follow from what Slack is: there is no signing secret,
because Slack authenticates the URL itself, and the text is escaped, because a task title is written
by a person and Slack reads `<@U123>` and `<https://...|label>` as a mention and a link.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from app.core.audit import audit_log
from app.core.store import db

logger = logging.getLogger("teamos.webhooks")

EVENTS = (
    "context.shared",
    "context.deleted",
    "comment.created",
    "task.created",
    "task.completed",
    "workspace.updated",
    "invite.accepted",
)

DESTINATION_KINDS = ("signed", "slack")
SLACK_URL_PREFIX = "https://hooks.slack.com/"
SLACK_MAX_TEXT = 2900

RETRY_DELAYS = (0, 60, 300, 1800, 7200, 21600)
TIMEOUT_SECONDS = 10
MAX_CONSECUTIVE_FAILURES = 10

# Delivery runs on a thread so a slow receiver never blocks a request. Tests turn this off and
# call `deliver` directly, so an assertion about attempts is never racing a background thread.
AUTO_DELIVER = True


class WebhookError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _post(url: str, body: bytes, headers: Dict[str, str]) -> int:
    """The one place the network is touched, so tests can replace it."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError as error:
        raise ConnectionError(str(error.reason)) from error


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def create_endpoint(
    workspace_id: str, url: str, events: List[str], created_by: str, kind: str = "signed"
) -> Dict[str, Any]:
    cleaned = (url or "").strip()
    if kind not in DESTINATION_KINDS:
        raise WebhookError(f"A destination kind is one of: {', '.join(DESTINATION_KINDS)}.")
    if not (cleaned.startswith("https://") or cleaned.startswith("http://127.0.0.1") or cleaned.startswith("http://localhost")):
        raise WebhookError("A webhook URL must be https, or http on localhost for development.")
    if kind == "slack" and not (
        cleaned.startswith(SLACK_URL_PREFIX)
        or cleaned.startswith("http://127.0.0.1")
        or cleaned.startswith("http://localhost")
    ):
        raise WebhookError(
            "A Slack destination must be a Slack incoming webhook URL (https://hooks.slack.com/services/...)."
        )
    unknown = [event for event in events if event not in EVENTS]
    if unknown:
        raise WebhookError(f"Unknown event: {', '.join(unknown)}.")
    if not events:
        raise WebhookError("Subscribe to at least one event.")

    endpoint = {
        "endpoint_id": f"whk-{uuid.uuid4().hex[:10]}",
        "workspace_id": workspace_id,
        "url": cleaned,
        "events": ",".join(sorted(set(events))),
        "kind": kind,
        # Slack authenticates the URL itself, so a Slack destination has no secret to keep or rotate.
        "secret": f"whsec_{uuid.uuid4().hex}" if kind == "signed" else "",
        "active": True,
        "created_by": created_by,
        "created_at": datetime.now(),
    }
    db.webhook_endpoints[endpoint["endpoint_id"]] = endpoint
    _save_endpoint(endpoint)
    return {**public_view(endpoint), "secret": endpoint["secret"] or None}


def public_view(endpoint: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "endpoint_id": endpoint["endpoint_id"],
        "workspace_id": endpoint["workspace_id"],
        "url": endpoint["url"],
        "events": endpoint["events"].split(",") if endpoint["events"] else [],
        "kind": endpoint.get("kind", "signed"),
        "active": endpoint["active"],
        "created_by": endpoint["created_by"],
        "created_at": endpoint["created_at"],
    }


def list_endpoints(workspace_id: str) -> List[Dict[str, Any]]:
    return [public_view(e) for e in db.webhook_endpoints.values() if e["workspace_id"] == workspace_id]


def rotate_secret(workspace_id: str, endpoint_id: str, actor: str) -> Dict[str, Any]:
    """Replace the signing secret and return the new one, once.

    A signing secret is a bearer credential in the receiver's hands as well as ours, so after a
    disclosure the only remedy is a new one. Rotation is a separate action from revocation because
    the receiver usually keeps working: they swap the secret and carry on.
    """
    endpoint = db.webhook_endpoints.get(endpoint_id)
    if endpoint is None or endpoint["workspace_id"] != workspace_id:
        raise WebhookError("Webhook not found.", status_code=404)
    if endpoint.get("kind", "signed") == "slack":
        raise WebhookError(
            "A Slack destination has no signing secret to rotate. Regenerate the webhook URL in Slack "
            "and create the destination again with the new one.",
            status_code=400,
        )
    endpoint["secret"] = f"whsec_{uuid.uuid4().hex}"
    _save_endpoint(endpoint)
    audit_log.record("webhook.secret_rotated", workspace_id=workspace_id, actor=actor, target=endpoint_id)
    return {**public_view(endpoint), "secret": endpoint["secret"]}


def set_active(workspace_id: str, endpoint_id: str, active: bool, actor: str) -> Dict[str, Any]:
    endpoint = db.webhook_endpoints.get(endpoint_id)
    if endpoint is None or endpoint["workspace_id"] != workspace_id:
        raise WebhookError("Webhook not found.", status_code=404)
    endpoint["active"] = active
    _save_endpoint(endpoint)
    audit_log.record(
        "webhook.enabled" if active else "webhook.disabled",
        workspace_id=workspace_id,
        actor=actor,
        target=endpoint_id,
    )
    return public_view(endpoint)


def delete_endpoint(workspace_id: str, endpoint_id: str, actor: str) -> None:
    endpoint = db.webhook_endpoints.get(endpoint_id)
    if endpoint is None or endpoint["workspace_id"] != workspace_id:
        raise WebhookError("Webhook not found.", status_code=404)
    del db.webhook_endpoints[endpoint_id]
    from app.db import persistence

    persistence.delete_webhook_endpoint(endpoint_id)
    audit_log.record("webhook.deleted", workspace_id=workspace_id, actor=actor, target=endpoint_id)


SLACK_EVENT_TEXT = {
    "context.shared": "Shared to the workspace",
    "context.deleted": "Removed from the workspace",
    "comment.created": "New comment",
    "task.created": "Task created",
    "task.completed": "Task completed",
    "workspace.updated": "Workspace settings changed",
    "invite.accepted": "Someone joined the workspace",
}


def _escape_slack(text: str) -> str:
    """Slack reads < and > as markup, so a title has to be escaped to stay a title.

    Without this, a task called "<!channel>" pings a channel and "<https://elsewhere|click>" becomes
    a link in a message the workspace believes it wrote.
    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def slack_text(event: str, envelope_json: str) -> str:
    """One line a person can read in a channel, built from the same payload a signed endpoint gets."""
    label = SLACK_EVENT_TEXT.get(event, event)
    try:
        data = json.loads(envelope_json).get("data", {})
    except (ValueError, AttributeError):
        data = {}
    detail = ""
    title = data.get("title")
    if isinstance(title, str) and title.strip():
        detail = f' "{_escape_slack(title.strip())}"'
    elif data.get("task_id"):
        detail = f" {_escape_slack(str(data['task_id']))}"
    elif data.get("context_id"):
        detail = f" {_escape_slack(str(data['context_id']))}"
    by = data.get("by")
    attribution = f" (by {_escape_slack(str(by))})" if by else ""
    text = f"*{label}*:{detail}{attribution}"
    if len(text) > SLACK_MAX_TEXT:
        text = text[: SLACK_MAX_TEXT - 1] + "\u2026"
    return text


def dispatch(workspace_id: str, event: str, payload: Dict[str, Any]) -> List[str]:
    """Record a delivery for every subscribed endpoint and start its attempts in a thread."""
    if event not in EVENTS:
        return []
    delivery_ids: List[str] = []
    for endpoint in list(db.webhook_endpoints.values()):
        if endpoint["workspace_id"] != workspace_id or not endpoint["active"]:
            continue
        if event not in endpoint["events"].split(","):
            continue
        delivery = {
            "delivery_id": f"whd-{uuid.uuid4().hex[:10]}",
            "endpoint_id": endpoint["endpoint_id"],
            "workspace_id": workspace_id,
            "event": event,
            "payload": json.dumps({"event": event, "workspace_id": workspace_id, "data": payload}, default=str),
            "status": "pending",
            "attempts": 0,
            "last_error": None,
            "created_at": datetime.now(),
            "delivered_at": None,
        }
        db.webhook_deliveries[delivery["delivery_id"]] = delivery
        _save_delivery(delivery)
        delivery_ids.append(delivery["delivery_id"])
        if AUTO_DELIVER:
            threading.Thread(target=deliver, args=(delivery["delivery_id"],), daemon=True).start()
    return delivery_ids


def deliver(delivery_id: str, sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """Attempt one delivery, retrying on the backoff schedule until it is terminal."""
    delivery = db.webhook_deliveries.get(delivery_id)
    if delivery is None:
        raise WebhookError("Delivery not found.", status_code=404)
    endpoint = db.webhook_endpoints.get(delivery["endpoint_id"])
    if endpoint is None:
        delivery["status"] = "failed"
        delivery["last_error"] = "endpoint deleted"
        _save_delivery(delivery)
        return delivery

    kind = endpoint.get("kind", "signed")
    if kind == "slack":
        body = json.dumps({"text": slack_text(delivery["event"], delivery["payload"])}).encode("utf-8")
    else:
        body = delivery["payload"].encode("utf-8")
    for delay in RETRY_DELAYS:
        if delay:
            sleep(delay)
        if not endpoint.get("active", True):
            delivery["status"] = "failed"
            delivery["last_error"] = "endpoint disabled"
            _save_delivery(delivery)
            return delivery
        delivery["attempts"] += 1
        headers = {
            "Content-Type": "application/json",
            "X-TeamOS-Event": delivery["event"],
            "X-TeamOS-Delivery": delivery_id,
        }
        if kind != "slack":
            headers["X-TeamOS-Signature"] = sign(endpoint["secret"], body)
        try:
            status = _post(endpoint["url"], body, headers)
        except Exception as error:  # network failure: retry
            delivery["last_error"] = str(error)[:300]
            _save_delivery(delivery)
            continue
        if 200 <= status < 300:
            delivery["status"] = "delivered"
            delivery["delivered_at"] = datetime.now()
            delivery["last_error"] = None
            _save_delivery(delivery)
            return delivery
        delivery["last_error"] = f"HTTP {status}"
        if 400 <= status < 500 and status != 429:
            # A refusal, not a hiccup: the endpoint said no and repeating will not change it.
            delivery["status"] = "failed"
            _save_delivery(delivery)
            _note_failure(endpoint, delivery)
            return delivery
        _save_delivery(delivery)

    delivery["status"] = "failed"
    _save_delivery(delivery)
    _note_failure(endpoint, delivery)
    return delivery


def _note_failure(endpoint: Dict[str, Any], delivery: Dict[str, Any]) -> None:
    """Disable an endpoint that has failed too many times in a row, and say so."""
    recent = [
        d
        for d in db.webhook_deliveries.values()
        if d["endpoint_id"] == endpoint["endpoint_id"] and d["status"] in ("delivered", "failed")
    ]
    recent.sort(key=lambda d: d["created_at"], reverse=True)
    consecutive = 0
    for record in recent:
        if record["status"] == "failed":
            consecutive += 1
        else:
            break
    if consecutive >= MAX_CONSECUTIVE_FAILURES and endpoint.get("active", True):
        endpoint["active"] = False
        _save_endpoint(endpoint)
        audit_log.record(
            "webhook.auto_disabled",
            workspace_id=endpoint["workspace_id"],
            actor="system",
            target=endpoint["endpoint_id"],
            consecutive_failures=consecutive,
        )
        logger.warning("Disabled webhook %s after %d consecutive failures", endpoint["endpoint_id"], consecutive)


def list_deliveries(workspace_id: str, endpoint_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    found = [
        d
        for d in db.webhook_deliveries.values()
        if d["workspace_id"] == workspace_id and (endpoint_id is None or d["endpoint_id"] == endpoint_id)
    ]
    found.sort(key=lambda d: d["created_at"], reverse=True)
    return [
        {
            "delivery_id": d["delivery_id"],
            "endpoint_id": d["endpoint_id"],
            "event": d["event"],
            "status": d["status"],
            "attempts": d["attempts"],
            "last_error": d["last_error"],
            "created_at": d["created_at"],
            "delivered_at": d["delivered_at"],
        }
        for d in found[:limit]
    ]


def _save_endpoint(endpoint: Dict[str, Any]) -> None:
    from app.db import persistence

    persistence.save_webhook_endpoint(endpoint)


def _save_delivery(delivery: Dict[str, Any]) -> None:
    from app.db import persistence

    persistence.save_webhook_delivery(delivery)
