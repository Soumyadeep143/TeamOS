"""An append-only record of the changes that matter after the fact.

Membership changes and deletions are the two kinds of action where the useful
question later is "who did this", and the workspace state alone cannot answer it:
a deleted item leaves nothing behind, and a membership row says who belongs now,
not who put them there.

Records are kept in a bounded in-memory ring per process. That is the honest scope:
they survive the request, not the process, and a multi-worker deployment keeps one
ring per worker. Persisting them belongs with the Postgres work that already owns
durability, and is not claimed here.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional


@dataclass(frozen=True)
class AuditRecord:
    at: float
    action: str
    workspace_id: str
    actor: str
    target: Optional[str] = None
    detail: Dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, object]:
        return {
            "at": self.at,
            "action": self.action,
            "workspace_id": self.workspace_id,
            "actor": self.actor,
            "target": self.target,
            "detail": dict(self.detail),
        }


class AuditLog:
    def __init__(self, capacity: int = 5000) -> None:
        self._records: Deque[AuditRecord] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def record(
        self,
        action: str,
        workspace_id: str,
        actor: str,
        target: Optional[str] = None,
        **detail: object,
    ) -> AuditRecord:
        entry = AuditRecord(
            at=time.time(),
            action=action,
            workspace_id=workspace_id,
            actor=actor,
            target=target,
            detail=detail,
        )
        with self._lock:
            self._records.append(entry)
        return entry

    def recent(self, workspace_id: str, limit: int = 100, action: Optional[str] = None) -> List[AuditRecord]:
        with self._lock:
            entries = [r for r in self._records if r.workspace_id == workspace_id]
        if action:
            entries = [r for r in entries if r.action == action]
        return list(reversed(entries))[:limit]

    def clear(self) -> None:
        with self._lock:
            self._records.clear()


audit_log = AuditLog()
