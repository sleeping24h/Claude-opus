"""
Persistence helpers: load/save the materialised DocumentState via
(latest snapshot + ops-since-snapshot) and append new ops.

Strategy: after every op we increment a counter; when it crosses
``snapshot_every_n_ops`` we materialise a snapshot and reset.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.crdt import DocumentState
from app.models import Operation, Room, Snapshot


async def get_or_create_room(db: AsyncSession, code: str) -> Room:
    room = (await db.execute(select(Room).where(Room.code == code))).scalar_one_or_none()
    if room is None:
        room = Room(code=code, lamport=0)
        db.add(room)
        await db.commit()
        await db.refresh(room)
    return room


async def load_state(db: AsyncSession, room_id: int) -> tuple[DocumentState, int]:
    """Return (state, latest_lamport). Replays snapshot + ops after it."""
    snap = (
        await db.execute(
            select(Snapshot)
            .where(Snapshot.room_id == room_id)
            .order_by(Snapshot.up_to_lamport.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if snap:
        state = DocumentState.from_snapshot(snap.state)
        since = snap.up_to_lamport
    else:
        state = DocumentState()
        since = 0

    ops = (
        await db.execute(
            select(Operation)
            .where(Operation.room_id == room_id, Operation.lamport > since)
            .order_by(Operation.lamport.asc(), Operation.author_id.asc())
        )
    ).scalars().all()

    for op in ops:
        state.apply(op.payload, op.lamport, op.author_id)

    return state, state.lamport


async def append_op(
    db: AsyncSession,
    room_id: int,
    lamport: int,
    author_id: str,
    payload: dict,
) -> None:
    db.add(Operation(room_id=room_id, lamport=lamport, author_id=author_id, payload=payload))
    await db.commit()


async def maybe_snapshot(
    db: AsyncSession,
    room: Room,
    state: DocumentState,
    ops_since_last: int,
) -> bool:
    """Create a new snapshot if we've accumulated enough ops. Returns True if taken."""
    if ops_since_last < settings.snapshot_every_n_ops:
        return False
    db.add(
        Snapshot(
            room_id=room.id,
            up_to_lamport=state.lamport,
            state=state.to_snapshot(),
            op_count_since=ops_since_last,
        )
    )
    await db.commit()
    return True
