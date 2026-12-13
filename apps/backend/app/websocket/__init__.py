import logging
from typing import Any, Dict, List

from fastapi import WebSocket
from fastapi.encoders import jsonable_encoder

logger = logging.getLogger("teamos.websocket")


class ConnectionManager:
    """
    Tracks active WebSocket connections grouped by workspace_id room.

    Every entity now carries a workspace_id, so broadcasts are room scoped: an
    event never leaves the workspace it was raised in. broadcast_all() is kept as
    the name callers use and delegates to broadcast().
    """

    def __init__(self):
        self.rooms: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, workspace_id: str):
        await websocket.accept()
        self.rooms.setdefault(workspace_id, []).append(websocket)
        logger.info("WebSocket connected to workspace %s (%d total)", workspace_id, len(self.rooms[workspace_id]))

    def disconnect(self, websocket: WebSocket, workspace_id: str):
        conns = self.rooms.get(workspace_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns and workspace_id in self.rooms:
            del self.rooms[workspace_id]
        logger.info("WebSocket disconnected from workspace %s", workspace_id)

    async def broadcast(self, workspace_id: str, event: str, data: Any):
        payload = {"event": event, "data": jsonable_encoder(data)}
        dead: List[WebSocket] = []
        for ws in self.rooms.get(workspace_id, []):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, workspace_id)

    async def broadcast_all(self, workspace_id: str, event: str, data: Any):
        """Room-scoped broadcast. Nothing crosses a workspace boundary."""
        await self.broadcast(workspace_id, event, data)


manager = ConnectionManager()
