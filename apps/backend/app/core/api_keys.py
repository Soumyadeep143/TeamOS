"""Workspace-owned API keys.

A key belongs to a workspace with an owner recorded, never to a person's session, so a script
cannot act as somebody and revoking a person's access does not silently break every integration.

Only a SHA-256 hash of the secret is stored. The plaintext is returned once, at creation, and
cannot be read back afterwards by anyone, including an owner.

Scopes are deliberately coarse: `read` and `write`. A key without `write` may call any read route
and is refused on anything that changes state, which is enforced at one choke point rather than in
each route.
"""
from __future__ import annotations

import hashlib
import secrets
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.store import db

KEY_PREFIX = "tk"
PREFIX_LENGTH = 8
VALID_SCOPES = ("read", "write")


class ApiKeyError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def create_key(
    workspace_id: str, name: str, scopes: List[str], created_by: str
) -> Dict[str, Any]:
    cleaned_name = (name or "").strip()
    if not cleaned_name:
        raise ApiKeyError("A key needs a name so it can be recognised later.")
    if len(cleaned_name) > 80:
        raise ApiKeyError("A key name is limited to 80 characters.")
    unknown = [scope for scope in scopes if scope not in VALID_SCOPES]
    if unknown:
        raise ApiKeyError(f"Unknown scope: {', '.join(unknown)}. Valid scopes are read and write.")
    if not scopes:
        raise ApiKeyError("A key needs at least one scope.")

    prefix = secrets.token_hex(PREFIX_LENGTH // 2)
    secret = secrets.token_urlsafe(32)
    plaintext = f"{KEY_PREFIX}_{prefix}_{secret}"

    record = {
        "key_id": f"key-{secrets.token_hex(8)}",
        "workspace_id": workspace_id,
        "name": cleaned_name,
        "prefix": prefix,
        "secret_hash": _hash(plaintext),
        "scopes": ",".join(sorted(set(scopes))),
        "created_by": created_by,
        "created_at": datetime.now(),
        "last_used_at": None,
        "revoked_at": None,
    }
    db.api_keys[record["key_id"]] = record
    from app.db import persistence

    persistence.save_api_key(record)
    # The only time the plaintext exists.
    return {**public_view(record), "key": plaintext}


def public_view(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "key_id": record["key_id"],
        "workspace_id": record["workspace_id"],
        "name": record["name"],
        "prefix": record["prefix"],
        "scopes": record["scopes"].split(",") if record["scopes"] else [],
        "created_by": record["created_by"],
        "created_at": record["created_at"],
        "last_used_at": record["last_used_at"],
        "revoked": record["revoked_at"] is not None,
    }


def list_keys(workspace_id: str) -> List[Dict[str, Any]]:
    return [public_view(record) for record in db.api_keys.values() if record["workspace_id"] == workspace_id]


def revoke_key(workspace_id: str, key_id: str) -> None:
    record = db.api_keys.get(key_id)
    if record is None or record["workspace_id"] != workspace_id:
        raise ApiKeyError("API key not found.", status_code=404)
    record["revoked_at"] = datetime.now()
    from app.db import persistence

    persistence.save_api_key(record)


def resolve(plaintext: str) -> Optional[Dict[str, Any]]:
    """The key record for a presented secret, or None. A revoked key resolves to None."""
    if not plaintext or not plaintext.startswith(f"{KEY_PREFIX}_"):
        return None
    digest = _hash(plaintext)
    for record in db.api_keys.values():
        if record["secret_hash"] == digest:
            if record["revoked_at"] is not None:
                return None
            record["last_used_at"] = datetime.now()
            return record
    return None


def scopes_of(record: Dict[str, Any]) -> List[str]:
    return record["scopes"].split(",") if record["scopes"] else []
