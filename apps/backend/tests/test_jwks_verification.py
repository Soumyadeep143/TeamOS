"""Supabase token verification, exercised through a real JWKS fetch.

The backend verifies a Supabase access token by fetching the project's JWKS and
checking the signature against the key that matches the token's `kid`. Until a real
project is reachable, this module stands a local HTTP server in for the JWKS endpoint
and signs tokens with locally generated RSA keys. That is not a mock of our own code:
the real fetch, JSON parse, key selection, signature check, audience check and expiry
check all run. What it cannot prove is interop with Supabase's own keys, which needs
the project.

Covered here: a valid RS256 token, a token signed by a different key under the same
kid, an unknown kid when several keys are published, a wrong audience, an expired
token, HS256 with and without the legacy secret, an unreachable JWKS, and the cache
making one fetch serve several verifications.
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from app.core.security import jwks_cache, verify_token
from app.core.security import TokenError

AUDIENCE = "authenticated"


def _keypair():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = json.loads(RSAAlgorithm.to_jwk(private.public_key()))
    return private, public_jwk


class _JwksServer:
    def __init__(self, document):
        self.document = document
        self.requests = 0
        self.status = 200
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 - http.server API
                outer.requests += 1
                if outer.status != 200:
                    self.send_response(outer.status)
                    self.end_headers()
                    return
                body = json.dumps(outer.document).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"


@pytest.fixture
def supabase_mode(monkeypatch):
    """Put the backend in Supabase mode with no project configured yet."""
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    monkeypatch.delenv("TEAMOS_SUPABASE_JWT_SECRET", raising=False)
    jwks_cache.clear()
    yield monkeypatch
    jwks_cache.clear()


def _token(private, kid="key-1", **overrides):
    now = int(time.time())
    claims = {
        "sub": "user-1",
        "email": "user-1@example.com",
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 600,
        "role": "authenticated",
    }
    claims.update(overrides)
    headers = {"kid": kid} if kid else {}
    return jwt.encode(claims, private, algorithm="RS256", headers=headers)


def test_valid_token_is_accepted(supabase_mode):
    private, jwk = _keypair()
    jwk["kid"] = "key-1"
    jwk["use"] = "sig"
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        principal = verify_token(_token(private))
    assert principal.user_id == "user-1"
    assert principal.email == "user-1@example.com"


def test_token_signed_by_another_key_with_the_same_kid_is_rejected(supabase_mode):
    published_private, jwk = _keypair()
    jwk["kid"] = "key-1"
    attacker_private, _ = _keypair()
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        with pytest.raises(TokenError):
            verify_token(_token(attacker_private, kid="key-1"))


def test_unknown_kid_with_several_keys_is_rejected(supabase_mode):
    first_private, first_jwk = _keypair()
    first_jwk["kid"] = "key-1"
    _, second_jwk = _keypair()
    second_jwk["kid"] = "key-2"
    with _JwksServer({"keys": [first_jwk, second_jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        with pytest.raises(TokenError) as error:
            verify_token(_token(first_private, kid="key-9"))
    assert "no signing key matches" in str(error.value)


def test_single_published_key_is_used_when_the_token_has_no_kid(supabase_mode):
    private, jwk = _keypair()
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        principal = verify_token(_token(private, kid=None))
    assert principal.user_id == "user-1"


def test_wrong_audience_is_rejected(supabase_mode):
    private, jwk = _keypair()
    jwk["kid"] = "key-1"
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        with pytest.raises(TokenError) as error:
            verify_token(_token(private, aud="anon"))
    assert "audience" in str(error.value)


def test_expired_token_is_rejected(supabase_mode):
    private, jwk = _keypair()
    jwk["kid"] = "key-1"
    past = int(time.time()) - 3600
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        with pytest.raises(TokenError) as error:
            verify_token(_token(private, iat=past, exp=past + 60))
    assert "expired" in str(error.value)


def test_hs256_is_refused_when_the_project_publishes_keys(supabase_mode):
    """A project with asymmetric keys must never be asked to verify an HMAC token."""
    _, jwk = _keypair()
    jwk["kid"] = "key-1"
    claims = {"sub": "user-1", "aud": AUDIENCE, "exp": int(time.time()) + 600}
    token = jwt.encode(claims, "legacy-secret", algorithm="HS256", headers={"kid": "key-1"})
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        supabase_mode.setenv("TEAMOS_SUPABASE_JWT_SECRET", "legacy-secret")
        with pytest.raises(TokenError) as error:
            verify_token(token)
    assert "asymmetric" in str(error.value)


def test_hs256_works_for_a_legacy_project_with_no_published_keys(supabase_mode):
    claims = {"sub": "user-1", "aud": AUDIENCE, "exp": int(time.time()) + 600}
    token = jwt.encode(claims, "legacy-secret", algorithm="HS256", headers={"kid": "h1"})
    with _JwksServer({"keys": []}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)

        # No secret configured: refuse, and say which variable is missing.
        with pytest.raises(TokenError) as error:
            verify_token(token)
        assert "TEAMOS_SUPABASE_JWT_SECRET" in str(error.value)

        supabase_mode.setenv("TEAMOS_SUPABASE_JWT_SECRET", "legacy-secret")
        assert verify_token(token).user_id == "user-1"


def test_empty_jwks_is_cached_so_it_is_not_refetched(supabase_mode):
    claims = {"sub": "user-1", "aud": AUDIENCE, "exp": int(time.time()) + 600}
    token = jwt.encode(claims, "legacy-secret", algorithm="HS256")
    with _JwksServer({"keys": []}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        supabase_mode.setenv("TEAMOS_SUPABASE_JWT_SECRET", "legacy-secret")
        for _ in range(3):
            assert verify_token(token).user_id == "user-1"
        assert server.requests == 1


def test_unreachable_jwks_fails_closed(supabase_mode):
    private, _ = _keypair()
    supabase_mode.setenv("TEAMOS_SUPABASE_URL", "http://127.0.0.1:1")
    with pytest.raises(TokenError) as error:
        verify_token(_token(private))
    assert "could not fetch" in str(error.value)


def test_error_status_on_the_jwks_endpoint_fails_closed(supabase_mode):
    private, jwk = _keypair()
    jwk["kid"] = "key-1"
    with _JwksServer({"keys": [jwk]}) as server:
        server.status = 500
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        with pytest.raises(TokenError) as error:
            verify_token(_token(private))
    assert "could not fetch" in str(error.value)


def test_the_jwks_document_is_cached_between_verifications(supabase_mode):
    private, jwk = _keypair()
    jwk["kid"] = "key-1"
    with _JwksServer({"keys": [jwk]}) as server:
        supabase_mode.setenv("TEAMOS_SUPABASE_URL", server.url)
        for _ in range(3):
            assert verify_token(_token(private)).user_id == "user-1"
        assert server.requests == 1, f"JWKS was fetched {server.requests} times for three tokens"


def test_supabase_mode_without_a_project_url_fails_closed(supabase_mode):
    private, _ = _keypair()
    supabase_mode.delenv("TEAMOS_SUPABASE_URL", raising=False)
    with pytest.raises(TokenError) as error:
        verify_token(_token(private))
    assert "TEAMOS_SUPABASE_URL" in str(error.value)


def test_malformed_bearer_is_a_401_not_a_500(supabase_mode):
    """A bearer value that is not a JWT used to escape as a 500 from the JWKS path."""
    from fastapi.testclient import TestClient

    from app.main import app

    supabase_mode.setenv("TEAMOS_SUPABASE_URL", "http://127.0.0.1:1")
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401, response.text
