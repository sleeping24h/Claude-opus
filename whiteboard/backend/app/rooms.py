"""HTTP routes for creating / joining rooms."""
from __future__ import annotations

import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Room
from app.schemas import CreateRoomResponse, JoinRoomResponse

router = APIRouter(prefix="/api", tags=["rooms"])

ALPHABET = string.ascii_uppercase + string.digits  # unambiguous enough for a demo
CODE_LEN = 6
MAX_ATTEMPTS = 8


def _random_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LEN))


@router.post("/rooms", response_model=CreateRoomResponse, status_code=status.HTTP_201_CREATED)
async def create_room(db: AsyncSession = Depends(get_db)) -> CreateRoomResponse:
    """Create a fresh room with a unique 6-char invite code."""
    for _ in range(MAX_ATTEMPTS):
        code = _random_code()
        room = Room(code=code, lamport=0)
        db.add(room)
        try:
            await db.commit()
            return CreateRoomResponse(code=code)
        except IntegrityError:
            await db.rollback()
            continue
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Could not allocate a unique room code")


@router.get("/rooms/{code}", response_model=JoinRoomResponse)
async def join_room(code: str, db: AsyncSession = Depends(get_db)) -> JoinRoomResponse:
    """Check whether a room exists (used by the join screen)."""
    code = code.upper().strip()
    if len(code) != CODE_LEN:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invite code must be 6 chars")
    row = (await db.execute(select(Room).where(Room.code == code))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Room not found")
    return JoinRoomResponse(code=code, exists=True)
