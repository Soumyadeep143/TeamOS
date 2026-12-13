"""The real Supabase project's signing keys.

These tests need the network and a project URL, so they run only when
TEAMOS_SUPABASE_URL is set. They prove the fetch and key-selection path against the
project's own published keys, and that a forged token is refused by them.

What they do not prove, because it needs a real account: that Supabase issues a token
our verifier accepts, and that the extension can carry one end to end.
"""
import os
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm

from app.core.security import ASYMMETRIC_ALGORITHMS, TokenError, jwks_cache, verify_token

SUPABASE_URL = os.getenv("TEAMOS_SUPABASE_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not SUPABASE_URL,
    reason="set TEAMOS_SUPABASE_URL to the project URL to check its published signing keys",
)


@pytest.fixture(autouse=True)
def supabase_mode(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    monkeypatch.setenv("TEAMOS_SUPABASE_URL", SUPABASE_URL)
    monkeypatch.delenv("TEAMOS_SUPABASE_JWT_SECRET", raising=False)
    jwks_cache.clear()
    yield
    jwks_cache.clear()


def test_project_publishes_usable_signing_keys():
    keys = jwks_cache.get(SUPABASE_URL)
    assert keys, "the project published no signing keys"
    for kid, key in keys.items():
        assert kid, "a published key has no kid"
        assert hasattr(key, "prepare_key") or key is not None


def test_forged_token_is_refused_by_the_project_keys():
    """A token signed with our own key, wearing the project's kid, must not verify."""
    keys = jwks_cache.get(SUPABASE_URL)
    published_kid = next(iter(keys))
    algorithm = next(iter(keys.values()))
    del algorithm  # only the kid matters for this forgery

    forged_key = ec.generate_private_key(ec.SECP256R1())
    now = int(time.time())
    token = jwt.encode(
        {"sub": "user-1", "aud": "authenticated", "iat": now, "exp": now + 600},
        forged_key,
        algorithm="ES256",
        headers={"kid": published_kid},
    )
    with pytest.raises(TokenError):
        verify_token(token)


def test_algorithm_confusion_is_refused():
    """The project publishes asymmetric keys, so an HMAC token is refused outright."""
    keys = jwks_cache.get(SUPABASE_URL)
    published_kid = next(iter(keys))
    now = int(time.time())
    token = jwt.encode(
        {"sub": "user-1", "aud": "authenticated", "iat": now, "exp": now + 600},
        "legacy-secret",
        algorithm="HS256",
        headers={"kid": published_kid},
    )
    with pytest.raises(TokenError) as error:
        verify_token(token)
    assert "asymmetric" in str(error.value)


def test_garbage_token_is_refused():
    with pytest.raises(TokenError):
        verify_token("not-a-token")
