"""Shared fixtures.

Every request in this suite authenticates. Tokens are minted by the same
`issue_local_token` the dev route uses, so the tests exercise the real
verification path (signature, audience, expiry) rather than bypassing it.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("TEAMOS_AUTH_MODE", "local")
os.environ.setdefault("TEAMOS_JWT_SECRET", "test-suite-secret")

from app.core.security import issue_local_token  # noqa: E402
from app.core.store import db  # noqa: E402

DEMO_WORKSPACE_ID = "demo-workspace-123"


def bearer(user_id: str = "user-1") -> dict:
    return {"Authorization": f"Bearer {issue_local_token(user_id)}"}


def ws_headers(user_id: str = "user-1", workspace_id: str = DEMO_WORKSPACE_ID) -> dict:
    headers = bearer(user_id)
    headers["X-Workspace-Id"] = workspace_id
    return headers


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """The dev-token limiter is process-wide; a suite that mints tokens must not trip it."""
    from app.core.rate_limit import dev_token_limiter

    dev_token_limiter.reset()
    yield
    dev_token_limiter.reset()


@pytest.fixture(autouse=True)
def reset_store():
    db.workspaces.clear()
    db.members.clear()
    db.tasks.clear()
    db.contexts.clear()
    db.notifications.clear()
    db.memberships.clear()
    db.invites.clear()
    db.comments.clear()
    db.saved.clear()
    db.api_keys.clear()
    db.webhook_endpoints.clear()
    db.webhook_deliveries.clear()
    db._init_demo_data()
    yield
