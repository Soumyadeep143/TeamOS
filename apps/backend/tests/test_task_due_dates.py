"""Task due dates: set, clear, and the overdue answer computed from them."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import DEMO_WORKSPACE_ID, ws_headers


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def _create(client, **body):
    payload = {"title": "Ship the thing", "assignee": "user-1", "checklist": [], **body}
    response = client.post("/task/", headers=ws_headers(), json=payload)
    assert response.status_code in (200, 201), response.text
    return response.json()


def test_a_due_date_round_trips(client):
    created = _create(client, due_date="2027-01-15")
    assert created["due_date"] == "2027-01-15"
    assert created["overdue"] is False


def test_a_past_due_date_is_overdue(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    created = _create(client, due_date=yesterday)
    assert created["overdue"] is True

    listed = client.get("/task/", headers=ws_headers()).json()
    row = [t for t in listed if t["task_id"] == created["task_id"]][0]
    assert row["overdue"] is True


def test_a_completed_task_is_not_overdue(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    created = _create(client, due_date=yesterday)
    completed = client.patch(
        f"/task/{created['task_id']}", headers=ws_headers(), json={"status": "completed"}
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["overdue"] is False


def test_a_due_date_can_be_moved(client):
    created = _create(client, due_date="2027-01-15")
    moved = client.patch(f"/task/{created['task_id']}", headers=ws_headers(), json={"due_date": "2027-02-01"})
    assert moved.status_code == 200, moved.text
    assert moved.json()["due_date"] == "2027-02-01"


def test_a_due_date_can_be_cleared(client):
    created = _create(client, due_date="2027-01-15")
    cleared = client.patch(f"/task/{created['task_id']}", headers=ws_headers(), json={"due_date": ""})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["due_date"] is None
    assert cleared.json()["overdue"] is False


def test_an_impossible_date_is_refused(client):
    response = client.post(
        "/task/", headers=ws_headers(), json={"title": "Bad date", "checklist": [], "due_date": "2027-02-30"}
    )
    assert response.status_code in (400, 422), response.text


def test_a_date_in_the_wrong_shape_is_refused(client):
    response = client.post(
        "/task/", headers=ws_headers(), json={"title": "Bad shape", "checklist": [], "due_date": "15/01/2027"}
    )
    assert response.status_code == 422


def test_a_task_without_a_due_date_is_not_overdue(client):
    created = _create(client)
    assert created["due_date"] is None
    assert created["overdue"] is False
