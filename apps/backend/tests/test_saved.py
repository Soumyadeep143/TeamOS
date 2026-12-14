"""Saved items: one member's collections, private to them."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import ws_headers


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def _share(client, headers, title, visibility="workspace"):
    response = client.post(
        "/context/share",
        headers=headers,
        json={"type": "page", "title": title, "url": "https://example.com/x", "visibility": visibility},
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["context_id"]


def test_an_item_can_be_saved_and_listed(client):
    context_id = _share(client, ws_headers("user-1"), "Saved page")
    saved = client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={"label": "Q1 research"})
    assert saved.status_code == 201, saved.text

    listed = client.get("/saved/", headers=ws_headers("user-1")).json()
    assert listed["total"] == 1
    assert listed["collections"][0]["label"] == "Q1 research"
    assert listed["collections"][0]["items"][0]["title"] == "Saved page"


def test_an_unlabelled_save_lands_in_unsorted(client):
    context_id = _share(client, ws_headers("user-1"), "Loose page")
    client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={})
    listed = client.get("/saved/", headers=ws_headers("user-1")).json()
    assert listed["collections"][0]["label"] == "Unsorted"


def test_saving_twice_moves_it_rather_than_duplicating(client):
    context_id = _share(client, ws_headers("user-1"), "Moving page")
    client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={"label": "First"})
    client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={"label": "Second"})

    listed = client.get("/saved/", headers=ws_headers("user-1")).json()
    assert listed["total"] == 1
    assert listed["collections"][0]["label"] == "Second"


def test_another_members_saves_are_invisible(client):
    context_id = _share(client, ws_headers("user-1"), "Mine")
    client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={"label": "Mine"})

    theirs = client.get("/saved/", headers=ws_headers("user-2")).json()
    assert theirs["total"] == 0


def test_an_item_can_be_unsaved(client):
    context_id = _share(client, ws_headers("user-1"), "Temporary")
    client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={})
    assert client.delete(f"/saved/{context_id}", headers=ws_headers("user-1")).status_code == 204
    assert client.get("/saved/", headers=ws_headers("user-1")).json()["total"] == 0


def test_unsaving_something_not_saved_is_refused(client):
    context_id = _share(client, ws_headers("user-1"), "Never saved")
    assert client.delete(f"/saved/{context_id}", headers=ws_headers("user-1")).status_code == 404


def test_a_private_item_you_cannot_see_cannot_be_saved(client):
    context_id = _share(client, ws_headers("user-1"), "Owner only", visibility="private")
    response = client.post(f"/saved/{context_id}", headers=ws_headers("user-2"), json={})
    assert response.status_code == 404
    assert client.get("/saved/", headers=ws_headers("user-2")).json()["total"] == 0


def test_an_over_long_label_is_refused(client):
    context_id = _share(client, ws_headers("user-1"), "Label test")
    response = client.post(f"/saved/{context_id}", headers=ws_headers("user-1"), json={"label": "x" * 81})
    assert response.status_code in (413, 422)
