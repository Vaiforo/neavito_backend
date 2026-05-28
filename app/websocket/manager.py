from __future__ import annotations

from collections import defaultdict
from typing import DefaultDict, Dict

from fastapi import WebSocket


class ChatConnectionManager:
    def __init__(self) -> None:
        self.active_connections: DefaultDict[int, Dict[int, WebSocket]] = defaultdict(dict)

    async def connect(self, chat_id: int, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections[chat_id][user_id] = websocket

    def disconnect(self, chat_id: int, user_id: int) -> None:
        if chat_id in self.active_connections and user_id in self.active_connections[chat_id]:
            self.active_connections[chat_id].pop(user_id, None)
        if chat_id in self.active_connections and not self.active_connections[chat_id]:
            self.active_connections.pop(chat_id, None)

    async def broadcast(self, chat_id: int, payload: dict) -> None:
        connections = list(self.active_connections.get(chat_id, {}).values())
        for websocket in connections:
            await websocket.send_json(payload)


chat_manager = ChatConnectionManager()
