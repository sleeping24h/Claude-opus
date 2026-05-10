/**
 * Per-user undo/redo stack.
 *
 * - Stores up to 50 "inverses" (the op that would undo the user's action).
 * - Only tracks the local user's own ops (multi-user joint undo is out of
 *   scope — Figma/Google Docs have the same limitation).
 */
import { Op, Shape } from "./types";

const MAX = 50;

export interface HistoryEntry {
  forward: Op;
  inverse: Op;
}

export class History {
  private undoStack: HistoryEntry[] = [];
  private redoStack: HistoryEntry[] = [];

  push(forward: Op, inverse: Op) {
    this.undoStack.push({ forward, inverse });
    if (this.undoStack.length > MAX) this.undoStack.shift();
    this.redoStack.length = 0; // any new action invalidates redo
  }

  canUndo() { return this.undoStack.length > 0; }
  canRedo() { return this.redoStack.length > 0; }

  popUndo(): HistoryEntry | undefined {
    const e = this.undoStack.pop();
    if (e) this.redoStack.push(e);
    return e;
  }

  popRedo(): HistoryEntry | undefined {
    const e = this.redoStack.pop();
    if (e) this.undoStack.push(e);
    return e;
  }

  clear() {
    this.undoStack.length = 0;
    this.redoStack.length = 0;
  }
}

/** Build an inverse op so undo is just "apply inverse". */
export function invert(forward: Op, previous: Shape | undefined): Op {
  switch (forward.type) {
    case "add":
      return { type: "delete", shape_id: forward.shape_id };
    case "delete":
      if (!previous) {
        // Shouldn't happen in practice; we fall back to a no-op re-delete.
        return { type: "delete", shape_id: forward.shape_id };
      }
      return { type: "add", shape_id: forward.shape_id, shape: previous };
    case "update": {
      if (!previous) return { type: "delete", shape_id: forward.shape_id };
      const inversePatch: Record<string, unknown> = {};
      for (const k of Object.keys(forward.patch)) {
        // @ts-ignore — dynamic field copy
        inversePatch[k] = previous[k];
      }
      return { type: "update", shape_id: forward.shape_id, patch: inversePatch as any };
    }
  }
}
