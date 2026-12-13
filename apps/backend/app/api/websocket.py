import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.security import TokenError, verify_token
from app.core.store import db
from app.websocket import manager

logger = logging.getLogger("teamos.api.websocket")

router = APIRouter(prefix="/browser", tags=["websocket"])


@router.get("/status")
def websocket_status():
    return {
        "status": "websocket endpoint active",
        "active_rooms": {room: len(conns) for room, conns in manager.rooms.items()},
    }


ws_router = APIRouter()


@ws_router.websocket("/ws/{workspace_id}")
async def workspace_websocket(websocket: WebSocket, workspace_id: str, token: Optional[str] = None):
    """
    Real-time channel for a workspace (NFR-2).

    The token arrives as a query parameter because the browser WebSocket API
    cannot set headers. It is verified before the connection is accepted, and the
    caller must be a member of the workspace, so a socket cannot subscribe to a
    workspace it has no access to.
    """
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="missing token")
        return
    try:
        principal = verify_token(token)
    except TokenError as exc:
        logger.warning("Rejected websocket for workspace %s: %s", workspace_id, exc)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="invalid token")
        return

    if not db.is_member(workspace_id, principal.user_id):
        logger.warning("User %s tried to subscribe to workspace %s", principal.user_id, workspace_id)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="not a member")
        return

    await manager.connect(websocket, workspace_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, workspace_id)
    except Exception:
        logger.exception("WebSocket error for workspace %s", workspace_id)
        manager.disconnect(websocket, workspace_id)
