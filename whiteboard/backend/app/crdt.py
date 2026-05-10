"""
CRDT core used by both the in-memory hub and snapshotter.

Semantics
---------
- ADD(shape_id, shape): adds a shape. Add-wins: if the id was previously
  deleted, we DO NOT resurrect it (tombstones are permanent). If ADD arrives
  after a later UPDATE (out-of-order), the UPDATE still applies on top.
- UPDATE(shape_id, patch): last-writer-wins per field. The comparison key
  is (lamport, author_id). A field is only overwritten if the incoming key
  dominates the stored one.
- DELETE(shape_id): tombstones the id. All future updates are ignored.

Total order used for tie-breaks: (lamport, author_id) with author_id compared
lexicographically. This gives convergent state regardless of delivery order.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FieldMeta:
    lamport: int
    author_id: str

    def dominates(self, other: "FieldMeta") -> bool:
        # Strict > using (lamport, author_id) lexicographic order.
        return (self.lamport, self.author_id) > (other.lamport, other.author_id)


@dataclass
class DocumentState:
    """Materialised whiteboard state for a single room."""

    # shape_id -> {"props": {...}, "_meta": {field -> FieldMeta}}
    shapes: dict[str, dict[str, Any]] = field(default_factory=dict)
    tombstones: set[str] = field(default_factory=set)
    lamport: int = 0

    # ------------------------------------------------------------------ #
    # Op application                                                     #
    # ------------------------------------------------------------------ #
    def apply(self, op: dict[str, Any], lamport: int, author_id: str) -> bool:
        """Apply one op in place. Returns True if state actually changed."""
        self.lamport = max(self.lamport, lamport)
        kind = op.get("type")
        shape_id = op.get("shape_id")
        if not shape_id:
            return False

        if kind == "delete":
            if shape_id in self.tombstones:
                return False
            self.tombstones.add(shape_id)
            self.shapes.pop(shape_id, None)
            return True

        if shape_id in self.tombstones:
            # Remove-wins: ignore any op on a tombstoned shape.
            return False

        if kind == "add":
            if shape_id in self.shapes:
                # Duplicate add (e.g. replay). Still merge fields LWW.
                return self._merge_props(shape_id, op.get("shape", {}), lamport, author_id)
            props = dict(op.get("shape", {}))
            meta = {k: FieldMeta(lamport, author_id) for k in props}
            self.shapes[shape_id] = {"props": props, "_meta": meta}
            return True

        if kind == "update":
            if shape_id not in self.shapes:
                # Update-before-add: buffer as a skeleton so the later add
                # (or snapshot replay) will converge. We still record meta.
                self.shapes[shape_id] = {"props": {}, "_meta": {}}
            return self._merge_props(shape_id, op.get("patch", {}), lamport, author_id)

        return False

    def _merge_props(
        self,
        shape_id: str,
        patch: dict[str, Any],
        lamport: int,
        author_id: str,
    ) -> bool:
        entry = self.shapes[shape_id]
        meta: dict[str, FieldMeta] = entry["_meta"]
        props: dict[str, Any] = entry["props"]
        incoming = FieldMeta(lamport, author_id)
        changed = False
        for k, v in patch.items():
            cur = meta.get(k)
            if cur is None or incoming.dominates(cur):
                props[k] = v
                meta[k] = incoming
                changed = True
        return changed

    # ------------------------------------------------------------------ #
    # Serialisation                                                      #
    # ------------------------------------------------------------------ #
    def materialise(self) -> dict[str, dict[str, Any]]:
        """Return {shape_id: flat props} for clients (meta stripped)."""
        return {sid: dict(entry["props"]) for sid, entry in self.shapes.items()}

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "lamport": self.lamport,
            "tombstones": sorted(self.tombstones),
            "shapes": {
                sid: {
                    "props": entry["props"],
                    "_meta": {k: [m.lamport, m.author_id] for k, m in entry["_meta"].items()},
                }
                for sid, entry in self.shapes.items()
            },
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any] | None) -> "DocumentState":
        doc = cls()
        if not data:
            return doc
        doc.lamport = int(data.get("lamport", 0))
        doc.tombstones = set(data.get("tombstones", []))
        for sid, entry in data.get("shapes", {}).items():
            props = dict(entry.get("props", {}))
            meta_raw = entry.get("_meta", {})
            meta = {k: FieldMeta(int(v[0]), str(v[1])) for k, v in meta_raw.items()}
            doc.shapes[sid] = {"props": props, "_meta": meta}
        return doc
