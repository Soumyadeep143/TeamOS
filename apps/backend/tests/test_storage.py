"""Attachment storage, delivery and retention.

These tests check the disk, not only the response: an upload must leave a file, a
delete must remove it, and a retention sweep must remove it too.
"""
import base64
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.storage_service import (
    MAX_ATTACHMENT_BYTES,
    STORAGE_DIR,
    AttachmentError,
    storage,
)

from tests.conftest import ws_headers

client = TestClient(app)

PIXEL = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture(autouse=True)
def clean_storage():
    for attachment in list(storage.attachments.values()):
        storage._remove(attachment)
    yield
    for attachment in list(storage.attachments.values()):
        storage._remove(attachment)


def share_with_screenshot(headers=None, title="With screenshot"):
    return client.post(
        "/context/share",
        json={
            "type": "page",
            "title": title,
            "url": "https://example.com/shot",
            "metadata": {"screenshot": PIXEL},
        },
        headers=headers or ws_headers(),
    )


def test_upload_writes_a_file_and_returns_only_an_id():
    response = share_with_screenshot()
    assert response.status_code == 201
    attachment_id = response.json()["metadata"]["screenshot_attachment_id"]

    attachment = storage.attachments[attachment_id]
    assert attachment.path.exists()
    assert attachment.path.stat().st_size > 0
    assert attachment.path.parent == STORAGE_DIR
    assert oct(attachment.path.stat().st_mode)[-3:] == "600"


def test_signed_url_serves_the_bytes():
    body = share_with_screenshot().json()
    image = client.get(body["metadata"]["screenshot"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.content.startswith(b"\x89PNG")


def test_tampered_signature_is_refused():
    url = share_with_screenshot().json()["metadata"]["screenshot"]
    tampered = url[:-1] + ("0" if url[-1] != "0" else "1")
    assert client.get(tampered).status_code == 403


def test_signature_is_bound_to_its_workspace():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    other_ws_sig = storage.sign(attachment_id, "another-workspace")
    assert client.get(other_ws_sig).status_code in (403, 404)


def test_expired_signature_is_refused():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    expired = storage.sign(attachment_id, "demo-workspace-123", ttl=-1)
    assert client.get(expired).status_code == 403


def test_unsupported_type_is_rejected():
    response = client.post(
        "/context/share",
        json={
            "type": "document",
            "title": "Executable",
            "metadata": {"screenshot": "data:application/x-msdownload;base64,TVqQAAMAAAAEAAAA"},
        },
        headers=ws_headers(),
    )
    assert response.status_code == 415


def test_oversized_attachment_is_rejected():
    oversized = "data:image/png;base64," + base64.b64encode(b"\x00" * (MAX_ATTACHMENT_BYTES + 1)).decode()
    response = client.post(
        "/context/share",
        json={"type": "page", "title": "Too big", "metadata": {"screenshot": oversized}},
        headers=ws_headers(),
    )
    assert response.status_code == 413


def test_deleting_a_context_removes_its_attachment_from_disk():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    path = storage.attachments[attachment_id].path
    assert path.exists()

    deleted = client.delete(f"/context/{body['context_id']}", headers=ws_headers())
    assert deleted.status_code == 204
    assert attachment_id not in storage.attachments
    assert not path.exists()


def test_retention_sweep_removes_expired_attachments():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    path = storage.attachments[attachment_id].path

    storage.attachments[attachment_id].expires_at = time.time() - 1
    swept = storage.sweep_expired()

    assert swept >= 1
    assert attachment_id not in storage.attachments
    assert not path.exists()


def test_expired_attachment_is_not_served_even_with_a_valid_signature():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    storage.attachments[attachment_id].expires_at = time.time() - 1
    fresh_url = storage.sign(attachment_id, "demo-workspace-123")
    assert client.get(fresh_url).status_code == 410


def test_another_workspace_cannot_read_the_attachment_by_id():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    with pytest.raises(AttachmentError) as exc:
        storage.read(attachment_id, "another-workspace")
    assert exc.value.status_code == 404


def test_owner_can_delete_an_attachment_directly():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    assert storage.delete(attachment_id, "demo-workspace-123", "user-1", "owner") is True
    assert attachment_id not in storage.attachments


def test_non_owner_cannot_delete_an_attachment():
    body = share_with_screenshot().json()
    attachment_id = body["metadata"]["screenshot_attachment_id"]
    with pytest.raises(AttachmentError) as exc:
        storage.delete(attachment_id, "demo-workspace-123", "user-2", "member")
    assert exc.value.status_code == 403
