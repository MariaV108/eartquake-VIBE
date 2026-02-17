import asyncio
import json
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        data = json.dumps(payload, default=str)
        stale_connections: list[WebSocket] = []
        async with self._lock:
            sockets = list(self.active_connections)
        for websocket in sockets:
            try:
                await websocket.send_text(data)
            except Exception:
                stale_connections.append(websocket)
        if stale_connections:
            async with self._lock:
                for websocket in stale_connections:
                    self.active_connections.discard(websocket)


manager = ConnectionManager()
