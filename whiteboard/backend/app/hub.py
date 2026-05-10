"""
Per-room hub: owns the live DocumentState in memory, fans messages out to
all connected sockets in this process, and also publishes/subscribes to
Redis so other backend nodes stay in sync.

Concurrency model
-----------------
- Each hub has an ``asyncio.Lock`` guarding state mutation.
- All mutation happens in ``apply_client_op`` which:
    1) increments lamport (server is authority on ordering),
    2) applies to in-memory state,
    3) schedules a DB append (fire-and-forget via a bounded queue),
    4) broadcasts to local sockets,
    5) publishes to Redis for other nodes.
- Inbound Redis messages are applied with the same lock but WITHOUT
  rebroadcasting (to avoid loops).
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from app.config import settings
from app.crdt import DocumentState
from app.db import SessionLocal
from app.persistence import append_op, get_or_create_room, load_state, maybe_snapshot
from app.redis_client import get_redis, room_channel

log = logging.getLogger(__name__)


@dataclass
class Hub:
    code: str
    room_id: int
    state: DocumentState
    sockets: set[WebSocket] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    ops_since_snapshot: int = 0

    # Outbound write queue: decouples WS latency from DB latency.
    _write_q: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=1000))
    _writer_task: asyncio.Task | None = None
    _redis_task: asyncio.Task | None = None
    _node_id: str = ""

    # -------------------- lifecycle -------------------- #

    async def start(self, node_id: str) -> None:
        self._node_id = node_id
        self._writer_task = asyncio.create_task(self._writer_loop(), name=f"wb-writer-{self.code}")
        self._redis_task = asyncio.create_task(self._redis_loop(), name=f"wb-redis-{self.code}")

    async def stop(self) -> None:
        for t in (self._writer_task, self._redis_task):
            if t and not t.done():
                t.cancel()
        for t in (self._writer_task, self._redis_task):
            if t:
                try:
                    await t
                except (asyncio.CancelledError, Exception):
                    pass

    # -------------------- socket bookkeeping -------------------- #

    def attach(self, ws: WebSocket) -> None:
        self.sockets.add(ws)

    def detach(self, ws: WebSocket) -> None:
        self.sockets.discard(ws)

    def is_empty(self) -> bool:
        return not self.sockets

    # -------------------- message handling -------------------- #

    async def apply_client_op(
        self,
        author_id: str,
        op: dict[str, Any],
        client_lamport: int,
    ) -> dict[str, Any]:
        """Serialise an op: assign lamport, apply, persist, broadcast."""
        async with self.lock:
            self.state.lamport = max(self.state.lamport, client_lamport) + 1
            lamport = self.state.lamport
            changed = self.state.apply(op, lamport, author_id)
            if not changed:
                # Still return ack so client advances its clock.
                return {"kind": "op", "lamport": lamport, "author_id": author_id, "op": op}

            message = {"kind": "op", "lamport": lamport, "author_id": author_id, "op": op}

            # Persist async; bounded queue back-pressures on DB saturation.
            try:
                self._write_q.put_nowait(("op", lamport, author_id, op))
            except asyncio.QueueFull:
                log.warning("write queue full for room %s — dropping op from persistence", self.code)

        # Fan-out outside the lock (I/O).
        await self._broadcast_local(message)
        await self._publish_remote(message)
        return message

    async def broadcast_relay(self, author_id: str, kind: str, payload: dict[str, Any]) -> None:
        """Ephemeral broadcast (live stroke / cursor). Not persisted, not locked."""
        message = {"kind": kind, "author_id": author_id, "payload": payload}
        await self._broadcast_local(message)
        await self._publish_remote(message)

    async def broadcast_presence(self, users: list[dict[str, Any]]) -> None:
        await self._broadcast_local({"kind": "presence", "users": users})
        await self._publish_remote({"kind": "presence", "users": users})

    # -------------------- internals -------------------- #

    async def _broadcast_local(self, msg: dict[str, Any]) -> None:
        if not self.sockets:
            return
        text = json.dumps(msg, separators=(",", ":"))
        dead: list[WebSocket] = []
        # Iterate over snapshot to allow concurrent mutations.
        for ws in list(self.sockets):
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.sockets.discard(ws)

    async def _publish_remote(self, msg: dict[str, Any]) -> None:
        redis = get_redis()
        envelope = {"from": self._node_id, "msg": msg}
        try:
            await redis.publish(room_channel(self.code), json.dumps(envelope))
        except Exception as e:  # pragma: no cover - redis transient
            log.warning("redis publish failed for %s: %s", self.code, e)

    async def _redis_loop(self) -> None:
        redis = get_redis()
        pubsub = redis.pubsub()
        await pubsub.subscribe(room_channel(self.code))
        try:
            async for raw in pubsub.listen():
                if raw.get("type") != "message":
                    continue
                try:
                    envelope = json.loads(raw["data"])
                except (ValueError, TypeError):
                    continue
                if envelope.get("from") == self._node_id:
                    continue  # our own message, already broadcast locally
                msg = envelope.get("msg") or {}
                # Apply ops from other nodes to our state too.
                if msg.get("kind") == "op":
                    op = msg.get("op") or {}
                    lamport = int(msg.get("lamport", 0))
                    author_id = str(msg.get("author_id", ""))
                    async with self.lock:
                        self.state.apply(op, lamport, author_id)
                await self._broadcast_local(msg)
        finally:
            try:
                await pubsub.unsubscribe(room_channel(self.code))
                await pubsub.aclose()
            except Exception:
                pass

    async def _writer_loop(self) -> None:
        """Persist ops & take periodic snapshots off the hot path."""
        while True:
            item = await self._write_q.get()
            if item is None:  # pragma: no cover - graceful shutdown sentinel
                break
            _tag, lamport, author_id, payload = item
            try:
                async with SessionLocal() as db:
                    room = await get_or_create_room(db, self.code)
                    await append_op(db, room.id, lamport, author_id, payload)
                    self.ops_since_snapshot += 1
                    if self.ops_since_snapshot >= settings.snapshot_every_n_ops:
                        await maybe_snapshot(db, room, self.state, self.ops_since_snapshot)
                        self.ops_since_snapshot = 0
            except Exception as e:
                log.exception("failed to persist op in %s: %s", self.code, e)
            finally:
                self._write_q.task_done()


# ---------------------- hub registry ---------------------- #


class HubRegistry:
    """Lazy per-room hub factory; one hub per room per process."""

    def __init__(self, node_id: str) -> None:
        self._hubs: dict[str, Hub] = {}
        self._lock = asyncio.Lock()
        self._node_id = node_id

    async def get(self, code: str) -> Hub:
        if (hub := self._hubs.get(code)) is not None:
            return hub
        async with self._lock:
            if (hub := self._hubs.get(code)) is not None:
                return hub
            async with SessionLocal() as db:
                room = await get_or_create_room(db, code)
                state, _ = await load_state(db, room.id)
                hub = Hub(code=code, room_id=room.id, state=state)
            await hub.start(self._node_id)
            self._hubs[code] = hub
            return hub

    async def discard_if_empty(self, code: str) -> None:
        hub = self._hubs.get(code)
        if hub and hub.is_empty():
            await hub.stop()
            self._hubs.pop(code, None)

    async def stop_all(self) -> None:
        for hub in list(self._hubs.values()):
            await hub.stop()
        self._hubs.clear()
