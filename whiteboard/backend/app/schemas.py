from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------- HTTP ----------

class CreateRoomResponse(BaseModel):
    code: str


class JoinRoomResponse(BaseModel):
    code: str
    exists: bool


# ---------- CRDT ops (validated at WebSocket boundary) ----------

ShapeKind = Literal["pen", "rect", "ellipse", "text"]


class OpAdd(BaseModel):
    type: Literal["add"] = "add"
    shape_id: str
    shape: dict[str, Any]  # free-form; rendered by clients


class OpUpdate(BaseModel):
    type: Literal["update"] = "update"
    shape_id: str
    patch: dict[str, Any]  # partial props to overwrite (LWW per field)


class OpDelete(BaseModel):
    type: Literal["delete"] = "delete"
    shape_id: str


Op = OpAdd | OpUpdate | OpDelete


class ClientMessage(BaseModel):
    """Anything the client can send over the WS."""
    kind: Literal["op", "live_stroke", "cursor", "hello"]
    # --- for kind="op" ---
    op: Op | None = None
    client_lamport: int | None = Field(default=None, ge=0)
    # --- for kind="live_stroke" & "cursor" ---
    payload: dict[str, Any] | None = None


class ServerOp(BaseModel):
    kind: Literal["op"] = "op"
    lamport: int
    author_id: str
    op: Op


class ServerHello(BaseModel):
    kind: Literal["hello"] = "hello"
    user_id: str
    color: str
    lamport: int
    shapes: dict[str, dict[str, Any]]  # current materialised state
    users: list[dict[str, Any]]


class ServerPresence(BaseModel):
    kind: Literal["presence"] = "presence"
    users: list[dict[str, Any]]


class ServerRelay(BaseModel):
    """Ephemeral relay (live stroke / cursor), not persisted."""
    kind: Literal["live_stroke", "cursor"]
    author_id: str
    payload: dict[str, Any]
