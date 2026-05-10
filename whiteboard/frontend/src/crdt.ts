/**
 * Client-side mirror of the server CRDT.
 * Must converge with backend/app/crdt.py for consistency.
 *
 * Differences from the Python version:
 * - No persistence; state lives in the Zustand store.
 * - We track per-field (lamport, authorId) metadata for LWW resolution.
 */
import { Op, Shape } from "./types";

export interface FieldMeta { lamport: number; author: string }
export interface ShapeEntry {
  props: Partial<Shape>;
  meta: Record<string, FieldMeta>;
}

export interface ClientDoc {
  shapes: Map<string, ShapeEntry>;
  tombstones: Set<string>;
  lamport: number;
}

export function newDoc(): ClientDoc {
  return { shapes: new Map(), tombstones: new Set(), lamport: 0 };
}

function dominates(a: FieldMeta, b: FieldMeta): boolean {
  if (a.lamport !== b.lamport) return a.lamport > b.lamport;
  return a.author > b.author;
}

export function applyOp(doc: ClientDoc, op: Op, lamport: number, author: string): boolean {
  doc.lamport = Math.max(doc.lamport, lamport);
  const id = op.shape_id;
  if (!id) return false;

  if (op.type === "delete") {
    if (doc.tombstones.has(id)) return false;
    doc.tombstones.add(id);
    doc.shapes.delete(id);
    return true;
  }
  if (doc.tombstones.has(id)) return false;

  const incoming: FieldMeta = { lamport, author };

  if (op.type === "add") {
    const existing = doc.shapes.get(id);
    if (existing) {
      return mergeProps(existing, op.shape as any, incoming);
    }
    const props = { ...op.shape } as Partial<Shape>;
    const meta: Record<string, FieldMeta> = {};
    for (const k of Object.keys(props)) meta[k] = incoming;
    doc.shapes.set(id, { props, meta });
    return true;
  }

  if (op.type === "update") {
    let entry = doc.shapes.get(id);
    if (!entry) {
      entry = { props: {}, meta: {} };
      doc.shapes.set(id, entry);
    }
    return mergeProps(entry, op.patch as any, incoming);
  }
  return false;
}

function mergeProps(entry: ShapeEntry, patch: Record<string, unknown>, incoming: FieldMeta): boolean {
  let changed = false;
  for (const [k, v] of Object.entries(patch)) {
    const cur = entry.meta[k];
    if (!cur || dominates(incoming, cur)) {
      (entry.props as any)[k] = v;
      entry.meta[k] = incoming;
      changed = true;
    }
  }
  return changed;
}

export function materialise(doc: ClientDoc): Record<string, Shape> {
  const out: Record<string, Shape> = {};
  for (const [id, entry] of doc.shapes) {
    out[id] = entry.props as Shape;
  }
  return out;
}

/** Seed from server snapshot (authoritative). */
export function hydrate(doc: ClientDoc, shapes: Record<string, Shape>, lamport: number) {
  doc.shapes.clear();
  doc.tombstones.clear();
  doc.lamport = lamport;
  for (const [id, s] of Object.entries(shapes)) {
    // Metadata unknown at hydration — use the current lamport with a
    // server-like author "_hydrate" so any later real op can dominate.
    const meta: Record<string, FieldMeta> = {};
    for (const k of Object.keys(s)) meta[k] = { lamport, author: "\0" };
    doc.shapes.set(id, { props: { ...s }, meta });
  }
}
