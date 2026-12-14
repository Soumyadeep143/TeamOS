"""First sign-in provisioning.

A Supabase account can exist before anyone has invited it. Without provisioning such
an account authenticates and then resolves to no workspace, which is the gap that made
"reliable authentication" unprovable. These tests pin the rule and its default: on in
supabase mode, off in local mode, and switchable either way with
TEAMOS_AUTO_PROVISION.
"""
import pytest
from fastapi import HTTPException

from app.core.auth import auto_provision_enabled, get_workspace
from app.core.security import Principal
from app.core.store import db


def _resolve(user_id: str):
    # get_workspace takes the request for API-key scope checks; a plain principal never reads it.
    return get_workspace(principal=Principal(user_id=user_id), x_workspace_id=None, ws=None, request=None)


def test_a_first_sign_in_gets_a_workspace_of_its_own(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTO_PROVISION", "1")
    context = _resolve("brand-new-account")

    assert context.workspace_id.startswith("ws-")
    assert context.role == "owner"
    assert db.role_for(context.workspace_id, "brand-new-account") == "owner"
    assert context.workspace_id in db.workspaces
    # The member row exists too, so the presence view has something to show.
    assert db.member(context.workspace_id, "brand-new-account") is not None


def test_the_same_account_does_not_get_a_second_workspace(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTO_PROVISION", "1")
    first = _resolve("repeat-account").workspace_id
    second = _resolve("repeat-account").workspace_id
    assert first == second
    assert db.workspaces_for("repeat-account") == [first]


def test_provisioning_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTO_PROVISION", "0")
    with pytest.raises(HTTPException) as error:
        _resolve("no-provisioning")
    assert error.value.status_code == 403
    assert "no workspace" in error.value.detail.lower()


def test_local_mode_does_not_provision_by_default(monkeypatch):
    """The demo seed is the point in local mode; a fresh user id is a fixture."""
    monkeypatch.delenv("TEAMOS_AUTO_PROVISION", raising=False)
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    assert auto_provision_enabled() is False
    with pytest.raises(HTTPException) as error:
        _resolve("local-stranger")
    assert error.value.status_code == 403


def test_supabase_mode_provisions_by_default(monkeypatch):
    monkeypatch.delenv("TEAMOS_AUTO_PROVISION", raising=False)
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    assert auto_provision_enabled() is True


def test_an_existing_member_is_not_provisioned_again(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTO_PROVISION", "1")
    context = _resolve("user-2")
    assert context.workspace_id == "demo-workspace-123"
    assert len(db.workspaces_for("user-2")) == 1
