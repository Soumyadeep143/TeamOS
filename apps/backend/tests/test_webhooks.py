"""Webhooks: signing, delivery, and the policy for one that keeps failing."""
import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from app.core.store import db
from app.main import app
from app.services import webhook_service
from tests.conftest import ws_headers

DEMO = "demo-workspace-123"


@pytest.fixture(autouse=True)
def no_background_delivery():
    """Attempts are made by the test, not a thread, so an assertion cannot race one."""
    previous = webhook_service.AUTO_DELIVER
    webhook_service.AUTO_DELIVER = False
    yield
    webhook_service.AUTO_DELIVER = previous


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def _endpoint(client, events=("context.shared",), url="https://example.com/hooks"):
    response = client.post(
        f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1"), json={"url": url, "events": list(events)}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _delivery_for(event="context.shared"):
    for delivery in db.webhook_deliveries.values():
        if delivery["event"] == event:
            return delivery
    return None


def test_an_endpoint_is_created_with_a_secret_shown_once(client):
    created = _endpoint(client)
    assert created["secret"].startswith("whsec_")
    listed = client.get(f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1")).json()
    assert listed["count"] == 1
    assert "whsec_" not in str(listed)


def test_a_plain_http_url_is_refused_except_on_localhost(client):
    refused = client.post(
        f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1"), json={"url": "http://example.com/h", "events": ["context.shared"]}
    )
    assert refused.status_code == 400
    allowed = client.post(
        f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1"), json={"url": "http://localhost:9999/h", "events": ["context.shared"]}
    )
    assert allowed.status_code == 201


def test_an_unknown_event_is_refused(client):
    response = client.post(
        f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1"), json={"url": "https://example.com/h", "events": ["everything"]}
    )
    assert response.status_code == 400


def test_a_delivery_carries_a_signature_the_receiver_can_check(client, monkeypatch):
    created = _endpoint(client)
    captured = {}

    def fake_post(url, body, headers):
        captured["url"] = url
        captured["body"] = body
        captured["headers"] = headers
        return 200

    monkeypatch.setattr(webhook_service, "_post", fake_post)

    client.post(
        "/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Hook me", "url": "https://example.com"}
    )
    delivery = _delivery_for()
    assert delivery is not None, "no delivery was recorded"

    webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    expected = "sha256=" + hmac.new(created["secret"].encode(), captured["body"], hashlib.sha256).hexdigest()
    assert captured["headers"]["X-TeamOS-Signature"] == expected
    assert captured["headers"]["X-TeamOS-Event"] == "context.shared"
    assert db.webhook_deliveries[delivery["delivery_id"]]["status"] == "delivered"


def test_a_server_error_is_retried_then_fails_for_good(client, monkeypatch):
    _endpoint(client)
    calls = []

    def always_500(url, body, headers):
        calls.append(1)
        return 500

    monkeypatch.setattr(webhook_service, "_post", always_500)
    client.post("/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Retry me"})
    delivery = _delivery_for()

    webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    assert len(calls) == len(webhook_service.RETRY_DELAYS)
    assert delivery["status"] == "failed"
    assert delivery["last_error"] == "HTTP 500"


def test_a_client_error_is_not_retried(client, monkeypatch):
    _endpoint(client)
    calls = []

    def always_404(url, body, headers):
        calls.append(1)
        return 404

    monkeypatch.setattr(webhook_service, "_post", always_404)
    client.post("/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Refuse me"})
    delivery = _delivery_for()

    webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    assert len(calls) == 1
    assert delivery["status"] == "failed"


def test_a_429_is_retried(client, monkeypatch):
    _endpoint(client)
    calls = []

    def always_429(url, body, headers):
        calls.append(1)
        return 429

    monkeypatch.setattr(webhook_service, "_post", always_429)
    client.post("/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Throttle me"})
    delivery = _delivery_for()

    webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    assert len(calls) == len(webhook_service.RETRY_DELAYS)


def test_an_endpoint_is_disabled_after_repeated_failures_and_says_so(client, monkeypatch):
    from app.core.audit import audit_log

    created = _endpoint(client)
    monkeypatch.setattr(webhook_service, "_post", lambda url, body, headers: 500)

    for index in range(webhook_service.MAX_CONSECUTIVE_FAILURES):
        webhook_service.dispatch(DEMO, "context.shared", {"n": index})
    for delivery in list(db.webhook_deliveries.values()):
        webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    assert db.webhook_endpoints[created["endpoint_id"]]["active"] is False
    actions = [record.action for record in audit_log.recent(DEMO)]
    assert "webhook.auto_disabled" in actions

    before = len(db.webhook_deliveries)
    webhook_service.dispatch(DEMO, "context.shared", {"after": "disable"})
    assert len(db.webhook_deliveries) == before


def test_the_delivery_log_is_readable_and_scoped(client, monkeypatch):
    _endpoint(client)
    monkeypatch.setattr(webhook_service, "_post", lambda url, body, headers: 200)
    client.post("/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Logged"})
    for delivery in list(db.webhook_deliveries.values()):
        webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    log = client.get(f"/workspace/{DEMO}/webhooks/deliveries", headers=ws_headers("user-1")).json()
    assert log["count"] >= 1
    assert log["deliveries"][0]["status"] == "delivered"

    assert client.get(f"/workspace/{DEMO}/webhooks/deliveries", headers=ws_headers("user-2")).status_code == 403


def test_a_plain_member_cannot_manage_webhooks(client):
    assert client.post(
        f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-2"), json={"url": "https://example.com/h", "events": ["context.shared"]}
    ).status_code == 403
    assert client.get(f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-2")).status_code == 403


def test_a_secret_can_be_rotated_and_the_old_one_stops_verifying(client):
    created = _endpoint(client)
    rotated = client.post(f"/workspace/{DEMO}/webhooks/{created['endpoint_id']}/rotate", headers=ws_headers("user-1"))
    assert rotated.status_code == 200, rotated.text
    assert rotated.json()["secret"] != created["secret"]

    stored = db.webhook_endpoints[created["endpoint_id"]]["secret"]
    assert stored == rotated.json()["secret"]

    # The old secret no longer matches what a delivery is signed with.
    monkeypatch = pytest.MonkeyPatch()
    captured = {}
    def capture(url, body, headers):
        captured["headers"] = headers
        return 200

    monkeypatch.setattr(webhook_service, "_post", capture)
    client.post("/context/share", headers=ws_headers("user-1"), json={"type": "page", "title": "Rotated"})
    delivery = _delivery_for()
    webhook_service.deliver(delivery["delivery_id"], sleep=lambda _s: None)

    old_signature = "sha256=" + hmac.new(created["secret"].encode(), delivery["payload"].encode(), hashlib.sha256).hexdigest()
    assert captured["headers"]["X-TeamOS-Signature"] != old_signature
    monkeypatch.undo()
