"""Refuse to serve a configuration that is not actually authenticated.

The default that made this necessary: with nothing set, the service runs in local
auth mode and signs tokens with a secret that is written in this repository. That
is the right default for a clone and the wrong default for a deployment, and the
difference used to be invisible. Anyone who has read the source could mint a token
for any user id and the service would accept it.

So the deployment says what it is with TEAMOS_ENV=production, and in production
every one of these has to hold or the process refuses to start:

- the auth mode is set explicitly, and it is not ``local``
- the local signing secret is not the built-in default
- supabase mode has a project URL to verify tokens against

Refusing to start is the point. A service that boots with forgeable credentials
and logs a warning is a service that will run that way for a month.
"""
from __future__ import annotations

import os
from typing import List

DEFAULT_LOCAL_SECRET = "teamos-local-development-secret-change-me"

PRODUCTION_VALUES = {"production", "prod"}

# Hosts that can only be the machine the service runs on. "testclient" is what
# Starlette's TestClient reports, and is loopback by construction.
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient", "::ffff:127.0.0.1"}


def is_loopback_host(host: str | None) -> bool:
    return bool(host) and host.strip().lower() in LOOPBACK_HOSTS


def environment() -> str:
    return os.getenv("TEAMOS_ENV", "development").strip().lower()


def is_production() -> bool:
    return environment() in PRODUCTION_VALUES


def effective_auth_mode() -> str:
    """The auth mode this process will actually use.

    Unset means local in development, and a refusal in production: guessing is what
    fail-open defaults are made of.
    """
    configured = os.getenv("TEAMOS_AUTH_MODE", "").strip().lower()
    if configured:
        return configured
    return "local" if not is_production() else "unset"


def startup_problems() -> List[str]:
    """Configuration that must not serve. Empty means the service may start."""
    problems: List[str] = []
    mode = effective_auth_mode()

    if mode == "unset":
        problems.append(
            "TEAMOS_ENV=production requires TEAMOS_AUTH_MODE to be set explicitly (supabase)."
        )
        return problems

    if mode not in ("local", "supabase"):
        problems.append(f"TEAMOS_AUTH_MODE={mode!r} is not one of 'local' or 'supabase'.")

    if mode == "local" and is_production():
        problems.append(
            "TEAMOS_ENV=production refuses local auth mode: its tokens are signed with a secret "
            "that is public in this repository, so anyone could forge one."
        )

    # The local secret only matters to local mode; supabase mode verifies against the
    # project's published keys and never touches this one.
    secret = os.getenv("TEAMOS_JWT_SECRET", "").strip()
    if mode == "local" and is_production() and (not secret or secret == DEFAULT_LOCAL_SECRET):
        problems.append(
            "TEAMOS_ENV=production requires a real TEAMOS_JWT_SECRET; the built-in development "
            "secret is public."
        )

    if is_production() and not os.getenv("TEAMOS_STORAGE_KEY", "").strip():
        problems.append(
            "TEAMOS_ENV=production requires TEAMOS_STORAGE_KEY: without it attachment bytes are "
            "encrypted with a key derived from a secret that is public in this repository."
        )

    if mode == "supabase":
        url = os.getenv("TEAMOS_SUPABASE_URL", "").strip()
        legacy_secret = os.getenv("TEAMOS_SUPABASE_JWT_SECRET", "").strip()
        if not url and not legacy_secret:
            problems.append(
                "supabase auth mode needs TEAMOS_SUPABASE_URL for JWKS verification, or "
                "TEAMOS_SUPABASE_JWT_SECRET for a legacy HS256 project."
            )

    return problems


def enforce_startup_configuration() -> None:
    problems = startup_problems()
    if problems:
        raise RuntimeError(
            "Refusing to start: " + " ".join(problems)
        )
