"""Token verification for TeamOS.

Two modes, selected by TEAMOS_AUTH_MODE:

- ``local``: HS256 tokens signed with TEAMOS_JWT_SECRET. Issued by
  ``POST /auth/dev-token`` and used by the test suite and local development.
- ``supabase``: tokens issued by Supabase Auth. Verified against the project's
  public JWKS for asymmetric signing keys, or against TEAMOS_SUPABASE_JWT_SECRET
  for legacy HS256 projects. Only the project URL is needed for the JWKS path.

The verifier never trusts a claim without checking the signature first, and the
audience is pinned to "authenticated" so a token minted for another purpose is
rejected.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import jwt
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

AUDIENCE = "authenticated"
JWKS_TTL_SECONDS = int(os.getenv("TEAMOS_JWKS_TTL_SECONDS", "600"))


class TokenError(Exception):
    """Raised when a token is missing, malformed, expired or unverifiable."""


@dataclass
class Principal:
    user_id: str
    email: Optional[str] = None
    claims: Dict[str, Any] = field(default_factory=dict)


def auth_mode() -> str:
    return os.getenv("TEAMOS_AUTH_MODE", "local").strip().lower()


def _local_secret() -> str:
    secret = os.getenv("TEAMOS_JWT_SECRET", "").strip()
    if not secret:
        # A development default keeps `uvicorn app.main:app` usable out of the
        # box. It is refused in supabase mode and logged as a warning at startup.
        return "teamos-local-development-secret-change-me"
    return secret


def issue_local_token(user_id: str, email: Optional[str] = None, ttl_seconds: int = 3600) -> str:
    if auth_mode() != "local":
        raise TokenError("dev tokens are only issued in local auth mode")
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email or f"{user_id}@teamos.local",
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + ttl_seconds,
        "iss": "teamos-local",
    }
    return jwt.encode(payload, _local_secret(), algorithm="HS256")


class _JwksCache:
    """Small TTL cache around the Supabase JWKS document."""

    def __init__(self) -> None:
        self._keys: Dict[str, Any] = {}
        self._fetched_at: float = 0.0
        self._lock = threading.Lock()

    def get(self, supabase_url: str) -> Dict[str, Any]:
        with self._lock:
            fresh = (time.time() - self._fetched_at) < JWKS_TTL_SECONDS
            if self._keys and fresh:
                return self._keys
            url = supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
            try:
                with urllib.request.urlopen(url, timeout=5) as response:
                    document = json.loads(response.read().decode("utf-8"))
            except Exception as exc:  # network, DNS, HTTP error, bad JSON
                raise TokenError(f"could not fetch Supabase signing keys: {exc}") from exc
            keys: Dict[str, Any] = {}
            for jwk in document.get("keys", []):
                kid = jwk.get("kid", "")
                kty = jwk.get("kty")
                if kty == "RSA":
                    keys[kid] = RSAAlgorithm.from_jwk(json.dumps(jwk))
                elif kty == "EC":
                    keys[kid] = ECAlgorithm.from_jwk(json.dumps(jwk))
            if not keys:
                raise TokenError("Supabase JWKS contained no usable signing keys")
            self._keys = keys
            self._fetched_at = time.time()
            return keys

    def clear(self) -> None:
        with self._lock:
            self._keys = {}
            self._fetched_at = 0.0


jwks_cache = _JwksCache()


def _verify_supabase(token: str) -> Dict[str, Any]:
    supabase_url = os.getenv("TEAMOS_SUPABASE_URL", "").strip()
    if not supabase_url:
        raise TokenError("TEAMOS_SUPABASE_URL is not configured")
    header = jwt.get_unverified_header(token)
    alg = header.get("alg", "")
    kid = header.get("kid", "")
    options = {"verify_aud": True}

    if alg == "HS256":
        secret = os.getenv("TEAMOS_SUPABASE_JWT_SECRET", "").strip()
        if not secret:
            raise TokenError(
                "project signs tokens with HS256 but TEAMOS_SUPABASE_JWT_SECRET is not set"
            )
        key: Any = secret
    else:
        keys = jwks_cache.get(supabase_url)
        if kid and kid in keys:
            key = keys[kid]
        elif len(keys) == 1:
            key = next(iter(keys.values()))
        else:
            raise TokenError(f"no signing key matches kid '{kid}'")

    try:
        return jwt.decode(token, key, algorithms=[alg], audience=AUDIENCE, options=options)
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("token expired") from exc
    except jwt.InvalidAudienceError as exc:
        raise TokenError("token audience is not 'authenticated'") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError(f"token rejected: {exc}") from exc


def verify_token(token: str) -> Principal:
    if not token:
        raise TokenError("missing token")
    mode = auth_mode()
    if mode == "supabase":
        claims = _verify_supabase(token)
    elif mode == "local":
        try:
            claims = jwt.decode(
                token,
                _local_secret(),
                algorithms=["HS256"],
                audience=AUDIENCE,
                options={"verify_aud": True},
            )
        except jwt.ExpiredSignatureError as exc:
            raise TokenError("token expired") from exc
        except jwt.InvalidTokenError as exc:
            raise TokenError(f"token rejected: {exc}") from exc
    else:
        raise TokenError(f"unknown TEAMOS_AUTH_MODE '{mode}'")

    user_id = claims.get("sub")
    if not user_id:
        raise TokenError("token has no subject")
    return Principal(user_id=str(user_id), email=claims.get("email"), claims=claims)
