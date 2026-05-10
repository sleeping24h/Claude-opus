# Whiteboard — realtime collaborative canvas

Multi-user drawing with CRDT-based conflict resolution, per-room invite codes,
presence, cursors, undo/redo, and persistence.

## Quick start

```bash
cd whiteboard
docker compose up --build
# open http://localhost:5173
# create a room → copy code → open in another tab → both tabs see live strokes
```

Services:
- **frontend** (nginx + SPA) on `:5173`, proxies `/api` and `/ws` to backend
- **backend** (FastAPI) on `:8000`
- **postgres 16** (persistence) on `:5432`
- **redis 7** (pub/sub for multi-node fanout) on `:6379`

## Feature map

| Requirement | Where |
|---|---|
| Realtime sync <100ms | `backend/app/hub.py` (in-process broadcast) + `backend/app/redis_client.py` (cross-node) |
| Pen / rect / ellipse / text | `frontend/src/draw/tools.ts`, `renderer.ts` |
| Undo/redo ≤ 50 | `frontend/src/history.ts` (local stack, inverse ops) |
| 6-char invite codes | `backend/app/rooms.py` |
| Persistence + replay | `backend/app/persistence.py` (append-only ops + periodic snapshots) |
| Reconnect → restore | `backend/app/ws.py` `hello` handshake sends full materialised state |
| Presence + per-user color | `backend/app/presence.py` (md5(user_id) → HSL hue) |

## CRDT design

See `backend/app/crdt.py` for the canonical implementation; `frontend/src/crdt.ts`
mirrors it. Summary:

- **Add-wins** for `ADD(shape_id, shape)` — duplicate adds merge fields via LWW.
- **Per-field LWW** for `UPDATE(shape_id, patch)` with tie-break on `(lamport, author_id)`.
- **Remove-wins** for `DELETE(shape_id)` — tombstones are permanent.

Convergence: for any delivery order of the same op set, all replicas reach
identical state (see `scripts/crdt_fuzz.py` style test in commit message).

## Architecture decisions

1. **Server assigns lamport** rather than trusting clients. Clients send
   `client_lamport` as a hint; server takes `max(server, client) + 1`. This
   keeps a strict total order even with malicious clients.
2. **Live strokes (mid-drag) are not persisted**. Only the committed ADD on
   pointer-up lands in the op log — cuts write amplification ~50x.
3. **Per-room hub + Redis pub/sub**. Single-node: direct in-process fanout for
   sub-ms latency. Multi-node: Redis fans the same envelope to peer nodes; we
   drop our own echoes via a `node_id` field to avoid loops.
4. **Undo is local-only**. Multi-user joint undo has famously ambiguous
   semantics; Figma/Google Docs make the same call.
5. **Snapshots every N ops** bound replay time on reconnect to O(N) regardless
   of room age. Configurable via `SNAPSHOT_EVERY_N_OPS`.

## Known limitations / future work

- **Transport is JSON text frames**. Fine for pen strokes up to ~50 pts; beyond
  that a binary protocol (msgpack, or custom varint for polylines) halves
  bandwidth.
- **Presence is single-node**. For HA, back `PresenceRegistry` with Redis sets
  + TTL heartbeats. Same API, different storage.
- **No auth**. Anyone with the 6-char code can draw. Add a signed JWT if
  deploying publicly.
- **No selection / move / resize tool**. All shapes are immutable once drawn.
  The CRDT already supports `UPDATE`; wire a select tool to emit it.
