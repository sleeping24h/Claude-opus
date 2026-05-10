from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Room(Base):
    """A collaborative whiteboard room, identified by a 6-char invite code."""

    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(6), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Monotonic per-room lamport clock used as source of truth on the server.
    lamport: Mapped[int] = mapped_column(BigInteger, default=0)

    operations: Mapped[list["Operation"]] = relationship(back_populates="room", cascade="all, delete-orphan")
    snapshots:  Mapped[list["Snapshot"]]  = relationship(back_populates="room", cascade="all, delete-orphan")


class Operation(Base):
    """Append-only CRDT operation log. Each op is (lamport, author_id)-ordered."""

    __tablename__ = "operations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    # Server-assigned lamport value (also echoed back to the author).
    lamport: Mapped[int] = mapped_column(BigInteger, index=True)
    author_id: Mapped[str] = mapped_column(String(64))
    # Full op payload: {"type": "add|update|delete", "shape_id": "...", ...}
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    room: Mapped[Room] = relationship(back_populates="operations")


# Composite index to accelerate replay queries (by room, ordered by lamport).
Index("ix_ops_room_lamport", Operation.room_id, Operation.lamport)


class Snapshot(Base):
    """Periodic materialised state so reconnects don't replay the whole log."""

    __tablename__ = "snapshots"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    up_to_lamport: Mapped[int] = mapped_column(BigInteger)
    # {"shapes": {shape_id: shape_dict}, "tombstones": [...]}
    state: Mapped[dict] = mapped_column(JSONB)
    op_count_since: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    room: Mapped[Room] = relationship(back_populates="snapshots")
