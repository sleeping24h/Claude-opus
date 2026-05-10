"""WebSocket endpoint for collaborative whiteboard."""
from __future__ import annotations

import json
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.hub import HubRegistry
from app.presence import PresenceUser, color_for, registry as presence

router = APIRouter()
log = logging.getLogger(__name__)

NODE_ID = uuid.uuid4().hex[:8]
hub_registry = HubRegistry(node_id=NODE_ID)


@router.websocket("/ws/rooms/{code}")
async def ws_endpoint(ws: WebSocket, code: str) -> None:
    """
    Protocol (JSON text frames):
      C->S  {kind:"hello", name}
      C->S  {kind:"op", op:{...}, client_lamport}
      C->S  {kind:"live_stroke", payload:{...}}
      C->S  {kind:"cursor", payload:{x,y}}
      S->C  {kind:"hello", user_id, color, lamport, shapes:{...}, users:[...]}
      S->C  {kind:"op", lamport, author_id, op:{...}}
      S->C  {kind:"live_stroke"|"cursor", author_id, payload}
      S->C  {kind:"presence", users:[...]}
    """
    await ws.accept()
    code = code.upper().strip()
    user_id = uuid.uuid4().hex[:12]
    hub = await hub_registry.get(code)

    try:
        # ------ handshake: wait for hello with display name ------
        first = await ws.receive_text()
        try:
            hello = json.loads(first)
        except json.JSONDecodeError:
            await ws.close(code=1003)
            return
        name = (hello.get("name") or f"user-{user_id[:4]}").strip()[:32]

        user = PresenceUser(user_id=user_id, name=name, color=color_for(user_id))
        presence.add(code, user)
        hub.attach(ws)

        # Send initial snapshot so the client has immediate state.
        await ws.send_text(json.dumps({
            "kind": "hello",
            "user_id": user_id,
            "color": user.color,
            "lamport": hub.state.lamport,
            "shapes": hub.state.materialise(),
            "users": presence.list(code),
        }, separators=(",", ":")))

        await hub.broadcast_presence(presence.list(code))

        # ------ main message loop ------
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            kind = msg.get("kind")

            if kind == "op":
                op = msg.get("op") or {}
                client_lamport = int(msg.get("client_lamport", 0))
                if op.get("type") not in ("add", "update", "delete"):
                    continue
                if not isinstance(op.get("shape_id"), str) or not op["shape_id"]:
                    continue
                try:
                    await hub.apply_client_op(user_id, op, client_lamport)
                except ValidationError:
                    continue
            elif kind in ("live_stroke", "cursor"):
                payload = msg.get("payload") or {}
                if isinstance(payload, dict):
                    await hub.broadcast_relay(user_id, kind, payload)
            # Silently ignore unknown kinds (forward compatibility).

    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.exception("ws handler error: %s", e)
    finally:
        hub.detach(ws)
        presence.remove(code, user_id)
        try:
            await hub.broadcast_presence(presence.list(code))
        except Exception:
            pass
        await hub_registry.discard_if_empty(code)
