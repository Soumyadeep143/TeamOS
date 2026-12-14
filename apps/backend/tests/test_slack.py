"""Slack as a destination kind: Slack's message shape, no signature, and the same failure policy."""
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.core.store import db
from app.main import app
from app.services import webhook_service
from tests.conftest import ws_headers

DEMO = "demo-workspace-123"
SLACK_URL = "https://hooks.slack.com/services/T000/B000/abcdefghijklmnop"


@pytest.fixture(autouse=True)
def no_background_delivery():
    previous = webhook_service.AUTO_DELIVER
    webhook_service.AUTO_DELIVER = False
    yield
    webhook_service.AUTO_DELIVER = previous


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


class Receiver:
    """Stands in for Slack: records what would have been posted and answers with a chosen status."""

    def __init__(self, statuses=None):
        self.statuses = list(statuses or [200])
        self.calls = []

    def __call__(self, url, body, headers):
        self.calls.append({"url": url, "body": json.loads(body.decode("utf-8")), "headers": dict(headers)})
        return self.statuses[min(len(self.calls) - 1, len(self.statuses) - 1)]


@pytest.fixture()
def receiver(monkeypatch):
    def install(statuses=None):
        fake = Receiver(statuses)
        monkeypatch.setattr(webhook_service, "_post", fake)
        return fake

    return install


def _slack_endpoint(client, events=("task.created",)):
    response = client.post(
        f"/workspace/{DEMO}/webhooks",
        headers=ws_headers("user-1"),
        json={"url": SLACK_URL, "events": list(events), "kind": "slack"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _deliver_last():
    delivery_id = sorted(db.webhook_deliveries)[-1]
    return webhook_service.deliver(delivery_id, sleep=lambda _seconds: None)


def test_a_slack_destination_must_be_a_slack_url(client):
    refused = client.post(
        f"/workspace/{DEMO}/webhooks",
        headers=ws_headers("user-1"),
        json={"url": "https://example.com/hooks", "events": ["task.created"], "kind": "slack"},
    )
    assert refused.status_code == 400
    assert "hooks.slack.com" in refused.json()["detail"]

    allowed = client.post(
        f"/workspace/{DEMO}/webhooks",
        headers=ws_headers("user-1"),
        json={"url": "http://localhost:9999/slack", "events": ["task.created"], "kind": "slack"},
    )
    assert allowed.status_code == 201


def test_a_slack_destination_has_no_secret_and_rotation_says_why(client):
    created = _slack_endpoint(client)
    assert created["kind"] == "slack"
    assert created["secret"] is None

    listed = client.get(f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-1")).json()
    assert listed["webhooks"][0]["kind"] == "slack"
    assert "secret" not in json.dumps(listed["webhooks"][0])

    rotated = client.post(
        f"/workspace/{DEMO}/webhooks/{created['endpoint_id']}/rotate", headers=ws_headers("user-1")
    )
    assert rotated.status_code == 400
    assert "no signing secret" in rotated.json()["detail"]


def test_a_slack_delivery_posts_slack_text_and_no_signature(client, receiver):
    fake = receiver()
    created = _slack_endpoint(client)
    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-7", "title": "Ship the panel", "by": "user-1"})
    delivery = _deliver_last()

    assert delivery["status"] == "delivered"
    assert len(fake.calls) == 1
    posted = fake.calls[0]
    assert posted["url"] == created["url"]
    assert set(posted["body"]) == {"text"}, "Slack accepts a message object, not the signed envelope"
    assert "Ship the panel" in posted["body"]["text"]
    assert "Task created" in posted["body"]["text"]
    assert "X-TeamOS-Signature" not in posted["headers"]


def test_a_title_cannot_mention_a_channel_or_forge_a_link(client, receiver):
    fake = receiver()
    _slack_endpoint(client)
    hostile = "<!channel> <https://elsewhere.example|click here>"
    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-8", "title": hostile, "by": "user-2"})
    _deliver_last()

    text = fake.calls[0]["body"]["text"]
    assert "<!channel>" not in text
    assert "&lt;!channel&gt;" in text
    assert "<https://elsewhere.example" not in text
    assert "&lt;https://elsewhere.example|click here&gt;" in text


def test_a_revoked_slack_url_fails_at_once_instead_of_retrying(client, receiver):
    fake = receiver([404])
    _slack_endpoint(client)
    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-9", "title": "Anything"})
    delivery = _deliver_last()

    assert len(fake.calls) == 1, "a revoked webhook URL will never start working again"
    assert delivery["status"] == "failed"
    assert delivery["last_error"] == "HTTP 404"


def test_a_slack_server_error_is_retried_on_the_backoff(client, receiver):
    fake = receiver([500, 503, 200])
    _slack_endpoint(client)
    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-10", "title": "Retry me"})
    delays = []
    delivery_id = sorted(db.webhook_deliveries)[-1]
    delivery = webhook_service.deliver(delivery_id, sleep=delays.append)

    assert len(fake.calls) == 3
    assert delivery["status"] == "delivered"
    assert delivery["attempts"] == 3
    assert delays == [60, 300], "the first attempt is immediate, then the backoff steps in"


def test_a_slack_text_is_cut_to_the_length_slack_accepts(client, receiver):
    fake = receiver()
    _slack_endpoint(client)
    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-11", "title": "x" * 8000})
    _deliver_last()

    text = fake.calls[0]["body"]["text"]
    assert len(text) <= webhook_service.SLACK_MAX_TEXT


def test_a_signed_destination_still_carries_its_signature(client, receiver):
    """The control: adding a second kind must not quietly change the signed path."""
    fake = receiver()
    created = client.post(
        f"/workspace/{DEMO}/webhooks",
        headers=ws_headers("user-1"),
        json={"url": "https://example.com/hooks", "events": ["task.created"]},
    ).json()
    assert created["kind"] == "signed"
    assert created["secret"].startswith("whsec_")

    webhook_service.dispatch(DEMO, "task.created", {"task_id": "task-12", "title": "Signed"})
    _deliver_last()

    posted = fake.calls[0]
    assert "X-TeamOS-Signature" in posted["headers"]
    assert posted["body"]["event"] == "task.created"
    body = json.dumps(posted["body"]).encode("utf-8")
    expected = "sha256=" + hmac.new(created["secret"].encode(), body, hashlib.sha256).hexdigest()
    assert posted["headers"]["X-TeamOS-Signature"] == expected


def test_a_slack_destination_belongs_to_one_workspace(client, receiver):
    receiver()
    _slack_endpoint(client)

    other = client.post("/workspace/create", headers=ws_headers("user-9"), json={"name": "Another team"})
    assert other.status_code == 201, other.text
    other_id = other.json()["workspace_id"]

    listed = client.get(f"/workspace/{other_id}/webhooks", headers=ws_headers("user-9", other_id)).json()
    assert listed["count"] == 0
    refused = client.get(f"/workspace/{DEMO}/webhooks", headers=ws_headers("user-9"))
    assert refused.status_code in (403, 404)
