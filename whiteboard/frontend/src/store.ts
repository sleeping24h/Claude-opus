import { create } from "zustand";
import { ClientDoc, applyOp, hydrate, materialise, newDoc } from "./crdt";
import { History, invert } from "./history";
import { Op, PresenceUser, Shape, Tool } from "./types";

interface LiveStroke {
  author_id: string;
  color: string;
  points: number[];
}

interface Cursor {
  author_id: string;
  x: number; y: number;
  color: string;
  name: string;
}

interface Store {
  // identity
  userId: string;
  color: string;
  users: PresenceUser[];

  // connection
  connected: boolean;

  // document
  doc: ClientDoc;
  shapes: Record<string, Shape>;   // derived mirror (for quick re-render)

  // live / transient
  liveStrokes: Record<string, LiveStroke>;
  cursors: Record<string, Cursor>;

  // UI
  tool: Tool;
  color_picker: string;
  strokeWidth: number;

  // undo
  history: History;
  canUndo: boolean;
  canRedo: boolean;

  // ---- actions ----
  setIdentity: (userId: string, color: string) => void;
  setConnected: (v: boolean) => void;
  setTool: (t: Tool) => void;
  setColor: (c: string) => void;
  setStrokeWidth: (n: number) => void;
  setUsers: (u: PresenceUser[]) => void;

  hydrateDoc: (shapes: Record<string, Shape>, lamport: number) => void;
  applyRemote: (op: Op, lamport: number, author: string) => void;

  /**
   * Apply a local op optimistically, record it in history, and return
   * (op, lamport) so the WS layer can send it upstream.
   */
  applyLocal: (op: Op) => { op: Op; lamport: number };

  pushLive: (author_id: string, color: string, points: number[]) => void;
  clearLive: (author_id: string) => void;

  setCursor: (c: Cursor) => void;
  dropCursor: (author_id: string) => void;

  undo: () => { op: Op; lamport: number } | null;
  redo: () => { op: Op; lamport: number } | null;
}

export const useStore = create<Store>((set, get) => ({
  userId: "",
  color: "#000",
  users: [],

  connected: false,

  doc: newDoc(),
  shapes: {},

  liveStrokes: {},
  cursors: {},

  tool: "pen",
  color_picker: "#222",
  strokeWidth: 3,

  history: new History(),
  canUndo: false,
  canRedo: false,

  setIdentity: (userId, color) => set({ userId, color }),
  setConnected: (v) => set({ connected: v }),
  setTool: (t) => set({ tool: t }),
  setColor: (c) => set({ color_picker: c }),
  setStrokeWidth: (n) => set({ strokeWidth: n }),
  setUsers: (users) => set({ users }),

  hydrateDoc: (shapes, lamport) => {
    const doc = get().doc;
    hydrate(doc, shapes, lamport);
    set({ shapes: materialise(doc) });
  },

  applyRemote: (op, lamport, author) => {
    const doc = get().doc;
    const changed = applyOp(doc, op, lamport, author);
    if (changed) set({ shapes: materialise(doc) });
  },

  applyLocal: (op) => {
    const { doc, userId, history } = get();
    const previous: Shape | undefined =
      op.type !== "add" ? (doc.shapes.get(op.shape_id)?.props as Shape) : undefined;
    const prevClone = previous ? JSON.parse(JSON.stringify(previous)) : undefined;

    const lamport = doc.lamport + 1;
    applyOp(doc, op, lamport, userId);

    // Record inverse (skip for system ops produced by undo/redo itself).
    const inv = invert(op, prevClone);
    history.push(op, inv);

    set({
      shapes: materialise(doc),
      canUndo: history.canUndo(),
      canRedo: history.canRedo(),
    });
    return { op, lamport };
  },

  pushLive: (author_id, color, points) =>
    set((s) => ({ liveStrokes: { ...s.liveStrokes, [author_id]: { author_id, color, points } } })),

  clearLive: (author_id) =>
    set((s) => {
      const { [author_id]: _, ...rest } = s.liveStrokes;
      return { liveStrokes: rest };
    }),

  setCursor: (c) =>
    set((s) => ({ cursors: { ...s.cursors, [c.author_id]: c } })),

  dropCursor: (author_id) =>
    set((s) => {
      const { [author_id]: _, ...rest } = s.cursors;
      return { cursors: rest };
    }),

  undo: () => {
    const { history, doc, userId } = get();
    const entry = history.popUndo();
    if (!entry) return null;
    const lamport = doc.lamport + 1;
    applyOp(doc, entry.inverse, lamport, userId);
    set({
      shapes: materialise(doc),
      canUndo: history.canUndo(),
      canRedo: history.canRedo(),
    });
    return { op: entry.inverse, lamport };
  },

  redo: () => {
    const { history, doc, userId } = get();
    const entry = history.popRedo();
    if (!entry) return null;
    const lamport = doc.lamport + 1;
    applyOp(doc, entry.forward, lamport, userId);
    set({
      shapes: materialise(doc),
      canUndo: history.canUndo(),
      canRedo: history.canRedo(),
    });
    return { op: entry.forward, lamport };
  },
}));
