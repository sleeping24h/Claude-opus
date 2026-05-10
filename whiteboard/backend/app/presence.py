"""
Presence tracking: who's in each room, what color do they have.

Color is derived from user_id by hashing to an HSL hue, so assignment is
deterministic and requires no central allocator. Two users with colliding
hues is rare in practice (~1/360 per pair) and acceptable for a toy.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class PresenceUser:
    user_id: str
    name: str
    color: str


@dataclass
class PresenceRegistry:
    """In-memory presence keyed by room code."""

    rooms: dict[str, dict[str, PresenceUser]] = field(default_factory=dict)

    def add(self, code: str, user: PresenceUser) -> None:
        self.rooms.setdefault(code, {})[user.user_id] = user

    def remove(self, code: str, user_id: str) -> None:
        room = self.rooms.get(code)
        if not room:
            return
        room.pop(user_id, None)
        if not room:
            self.rooms.pop(code, None)

    def list(self, code: str) -> list[dict[str, str]]:
        return [
            {"user_id": u.user_id, "name": u.name, "color": u.color}
            for u in self.rooms.get(code, {}).values()
        ]


def color_for(user_id: str) -> str:
    """Deterministic HSL color for a given userId."""
    h = int(hashlib.md5(user_id.encode()).hexdigest()[:8], 16) % 360
    return f"hsl({h}, 70%, 50%)"


# Process-wide singleton (single-node presence). For multi-node deployments,
# back this with Redis sets + TTL heartbeats; the API stays the same.
registry = PresenceRegistry()
