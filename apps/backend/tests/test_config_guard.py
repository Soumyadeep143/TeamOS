"""The fail-closed start-up guard.

Each refusal below is a configuration that used to boot happily and serve
forgeable credentials, so each test is a control: the guard is what turns it into
a process that will not start.
"""
import pytest

from app.core import config_guard
from app.core.config_guard import enforce_startup_configuration, startup_problems


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in (
        "TEAMOS_ENV",
        "TEAMOS_AUTH_MODE",
        "TEAMOS_JWT_SECRET",
        "TEAMOS_SUPABASE_URL",
        "TEAMOS_SUPABASE_JWT_SECRET",
        "TEAMOS_STORAGE_KEY",
    ):
        monkeypatch.delenv(key, raising=False)


def test_development_with_nothing_set_still_starts():
    assert startup_problems() == []
    enforce_startup_configuration()


def test_production_refuses_a_missing_auth_mode(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    assert any("TEAMOS_AUTH_MODE" in p for p in startup_problems())
    with pytest.raises(RuntimeError):
        enforce_startup_configuration()


def test_production_refuses_local_mode(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    problems = startup_problems()
    assert any("local auth mode" in p for p in problems)
    assert any("TEAMOS_JWT_SECRET" in p for p in problems)
    with pytest.raises(RuntimeError):
        enforce_startup_configuration()


def test_production_local_mode_with_a_real_secret_is_still_refused(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    monkeypatch.setenv("TEAMOS_JWT_SECRET", "a-real-secret-that-is-not-in-git")
    problems = startup_problems()
    assert any("local auth mode" in p for p in problems)
    assert not any("TEAMOS_JWT_SECRET" in p for p in problems)


def test_production_supabase_needs_a_verification_source(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    assert any("TEAMOS_SUPABASE_URL" in p for p in startup_problems())
    monkeypatch.setenv("TEAMOS_SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-real-storage-key")
    assert startup_problems() == []


def test_production_supabase_with_only_a_legacy_secret_is_allowed(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    monkeypatch.setenv("TEAMOS_SUPABASE_JWT_SECRET", "legacy-project-secret")
    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-real-storage-key")
    assert startup_problems() == []


def test_an_unknown_auth_mode_is_refused(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "none")
    assert any("not one of" in p for p in startup_problems())


def test_effective_mode_does_not_guess_in_production(monkeypatch):
    assert config_guard.effective_auth_mode() == "local"
    monkeypatch.setenv("TEAMOS_ENV", "production")
    assert config_guard.effective_auth_mode() == "unset"


def test_auth_mode_and_the_guard_agree(monkeypatch):
    from app.core.security import auth_mode

    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    assert auth_mode() == config_guard.effective_auth_mode() == "supabase"


def test_production_refuses_without_a_storage_key(monkeypatch):
    monkeypatch.setenv("TEAMOS_ENV", "production")
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    monkeypatch.setenv("TEAMOS_SUPABASE_URL", "https://project.supabase.co")
    assert any("TEAMOS_STORAGE_KEY" in p for p in startup_problems())

    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-real-storage-key")
    assert startup_problems() == []
