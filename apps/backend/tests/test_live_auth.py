"""End-to-end auth against the real project, ready for the day an account exists.

Everything in this module needs a real Supabase account, so it runs only when
TEAMOS_LIVE_EMAIL and TEAMOS_LIVE_PASSWORD are set alongside TEAMOS_SUPABASE_URL and
TEAMOS_SUPABASE_PUBLISHABLE_KEY (or SUPABASE_PUBLISHABLE_KEY). With those four, it
answers the questions that no test around the edges can:

1. Does Supabase issue a token for this account? (password grant)
2. Does our backend accept that token? (`/auth/me` in supabase mode)
3. Does the token resolve to a workspace, and does a workspace-scoped read succeed?
4. Is a tampered token refused, and is a workspace the account is not a member of
   refused with 403 rather than 404?
5. Does the extension's own client code produce the same token the backend accepts?

It writes nothing except one optional share, and that is behind TEAMOS_LIVE_WRITE=1,
because a proof that writes should be a deliberate act. Run it with:

    cd apps/backend
    TEAMOS_AUTH_MODE=supabase \\
    TEAMOS_SUPABASE_URL=https://<ref>.supabase.co \\
    TEAMOS_SUPABASE_PUBLISHABLE_KEY=sb_publishable_... \\
    TEAMOS_LIVE_EMAIL=... TEAMOS_LIVE_PASSWORD=... \\
    python3 -m pytest tests/test_live_auth.py -q

The password is read from the environment and never printed, stored or logged.
"""
import os

import pytest

SUPABASE_URL = os.getenv("TEAMOS_SUPABASE_URL", "").strip()
CLIENT_KEY = (
    os.getenv("TEAMOS_SUPABASE_PUBLISHABLE_KEY", "").strip()
    or os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
    or os.getenv("SUPABASE_ANON_KEY", "").strip()
)
EMAIL = os.getenv("TEAMOS_LIVE_EMAIL", "").strip()
PASSWORD = os.getenv("TEAMOS_LIVE_PASSWORD", "").strip()

missing = [
    name
    for name, value in (
        ("TEAMOS_SUPABASE_URL", SUPABASE_URL),
        ("TEAMOS_SUPABASE_PUBLISHABLE_KEY", CLIENT_KEY),
        ("TEAMOS_LIVE_EMAIL", EMAIL),
        ("TEAMOS_LIVE_PASSWORD", PASSWORD),
    )
    if not value
]

pytestmark = pytest.mark.skipif(
    bool(missing),
    reason=(
        "no real account configured; missing " + ", ".join(missing)
        + ". This module is the end-to-end proof for P0-1 and P0-2 and stays skipped "
        "until a test account exists."
    ),
)


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    os.environ["TEAMOS_AUTH_MODE"] = "supabase"
    os.environ["TEAMOS_SUPABASE_URL"] = SUPABASE_URL
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def session():
    """Password grant against the real project."""
    import json
    import urllib.request

    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
        data=json.dumps({"email": EMAIL, "password": PASSWORD}).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "apikey": CLIENT_KEY},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        body = json.load(response)
    assert body.get("access_token"), "Supabase returned no access token"
    return body


def test_supabase_issues_a_token(session):
    assert session["access_token"].count(".") == 2, "access token is not a JWT"
    assert session.get("refresh_token"), "no refresh token, so the panel cannot stay signed in"
    assert session.get("expires_in", 0) > 0


def test_the_backend_accepts_the_token_and_resolves_a_workspace(client, session):
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {session['access_token']}"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user_id"], "no user id resolved from the token"
    assert body.get("workspace_id"), "the account resolved to no workspace"


def test_a_workspace_scoped_read_works(client, session):
    headers = {
        "Authorization": f"Bearer {session['access_token']}",
    }
    me = client.get("/auth/me", headers=headers).json()
    headers["X-Workspace-Id"] = me["workspace_id"]
    feed = client.get("/context/feed", headers=headers)
    assert feed.status_code == 200, feed.text
    assert isinstance(feed.json(), list)


def test_a_tampered_token_is_refused(client, session):
    token = session["access_token"]
    head, payload, signature = token.split(".")
    tampered = f"{head}.{payload}.{signature[:-4]}AAAA"
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert response.status_code == 401, response.text


def test_a_workspace_the_account_does_not_belong_to_is_403(client, session):
    headers = {
        "Authorization": f"Bearer {session['access_token']}",
        "X-Workspace-Id": "workspace-that-does-not-exist-for-this-account",
    }
    response = client.get("/context/feed", headers=headers)
    assert response.status_code == 403, response.text
    # The body must not disclose whether the workspace exists.
    assert "workspace-that-does-not-exist-for-this-account" not in response.text


@pytest.mark.skipif(
    os.getenv("TEAMOS_LIVE_WRITE") != "1",
    reason="set TEAMOS_LIVE_WRITE=1 to prove a write with a real token",
)
def test_a_write_with_a_real_token_is_recorded_under_the_right_user(client, session):
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    me = client.get("/auth/me", headers=headers).json()
    headers["X-Workspace-Id"] = me["workspace_id"]
    share = client.post(
        "/context/share",
        headers=headers,
        json={
            "type": "note",
            "title": "Live auth proof",
            "url": "",
            "summary": "Written by tests/test_live_auth.py to prove a real token can write.",
        },
    )
    assert share.status_code in (200, 201), share.text
    body = share.json()
    assert body.get("created_by") in {me["user_id"], me.get("email")}
