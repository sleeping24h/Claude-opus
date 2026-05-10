/**
 * Resilient WebSocket client with auto-reconnect and exponential backoff.
 *
 * - Reconnects on any close that isn't explicit disconnect().
 * - Upon reconnect, sends "hello" again with the user's display name; the
 *   server responds with a fresh snapshot which we hydrate into the store.
 *   All local ops issued while offline stay in the History; user can retry
 *   by hitting undo/redo or re-drawing (we keep local state intact).
 */
import { useStore } from "./store";
import type { Op, ServerMsg } from "./types";

export class WB {
  private ws: WebSocket | null = null;
  private url: string;
  private name: string;
  private closedByClient = false;
  private backoff = 500;

  constructor(url: string, name: string) {
    this.url = url;
    this.name = name;
  }

  connect() {
    this.closedByClient = false;
    const ws = new WebSocket(this.url);
    this.ws = ws;

    ws.onopen = () => {
      this.backoff = 500;
      useStore.getState().setConnected(true);
      ws.send(JSON.stringify({ kind: "hello", name: this.name }));
    };

    ws.onmessage = (e) => this.onServer(JSON.parse(e.data));

    ws.onclose = () => {
      useStore.getState().setConnected(false);
      this.ws = null;
      if (!this.closedByClient) {
        const delay = Math.min(this.backoff, 10_000);
        setTimeout(() => this.connect(), delay);
        this.backoff = Math.min(this.backoff * 2, 10_000);
      }
    };

    ws.onerror = () => {
      try { ws.close(); } catch { /* ignore */ }
    };
  }

  disconnect() {
    this.closedByClient = true;
    this.ws?.close();
    this.ws = null;
  }

  /** Send a CRDT op upstream after applying it locally (see store.applyLocal). */
  sendOp(op: Op, client_lamport: number) {
    this.send({ kind: "op", op, client_lamport });
  }

  sendLive(payload: unknown) {
    this.send({ kind: "live_stroke", payload });
  }

  sendCursor(x: number, y: number) {
    this.send({ kind: "cursor", payload: { x, y } });
  }

  private send(msg: unknown) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(msg));
    }
  }

  private onServer(msg: ServerMsg) {
    const s = useStore.getState();
    switch (msg.kind) {
      case "hello":
        s.setIdentity(msg.user_id, msg.color);
        s.setUsers(msg.users);
        s.hydrateDoc(msg.shapes, msg.lamport);
        break;
      case "op":
        // Ignore echo of our own authored ops — we already applied optimistically.
        if (msg.author_id === s.userId) return;
        s.applyRemote(msg.op, msg.lamport, msg.author_id);
        break;
      case "live_stroke":
        if (msg.author_id === s.userId) return;
        s.pushLive(
          msg.author_id,
          s.users.find(u => u.user_id === msg.author_id)?.color ?? "#888",
          msg.payload?.points ?? []
        );
        if (msg.payload?.done) s.clearLive(msg.author_id);
        break;
      case "cursor":
        if (msg.author_id === s.userId) return;
        {
          const u = s.users.find(x => x.user_id === msg.author_id);
          if (!u) return;
          s.setCursor({
            author_id: msg.author_id,
            x: msg.payload?.x ?? 0,
            y: msg.payload?.y ?? 0,
            color: u.color,
            name: u.name,
          });
        }
        break;
      case "presence":
        s.setUsers(msg.users);
        // Drop cursors for users who left.
        const present = new Set(msg.users.map(u => u.user_id));
        for (const id of Object.keys(s.cursors)) {
          if (!present.has(id)) s.dropCursor(id);
        }
        break;
    }
  }
}

export function wsUrl(code: string): string {
  const loc = window.location;
  const proto = loc.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${loc.host}/ws/rooms/${code}`;
}
