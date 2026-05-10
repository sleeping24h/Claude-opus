/**
 * Tool state machines driven by pointer events.
 *
 * - PenTool emits live strokes during drag, then a committed ADD op on up.
 * - Shape tools (rect/ellipse) show a local preview via a "draft" shape and
 *   commit on up.
 * - TextTool prompts for content on click.
 */
import type { Op, Shape } from "../types";

export function newId(): string {
  // Enough entropy for collision avoidance in a session.
  return Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
}

export interface PenSession {
  points: number[];
}

export function startPen(x: number, y: number): PenSession {
  return { points: [x, y] };
}

export function extendPen(s: PenSession, x: number, y: number): PenSession {
  // Dedup consecutive identical points to keep payload small.
  const n = s.points.length;
  if (n >= 2 && s.points[n - 2] === x && s.points[n - 1] === y) return s;
  s.points.push(x, y);
  return s;
}

export function finishPen(s: PenSession, color: string, strokeWidth: number): Op | null {
  if (s.points.length < 2) return null;
  const id = newId();
  const shape: Shape = { id, kind: "pen", color, strokeWidth, points: s.points.slice() };
  return { type: "add", shape_id: id, shape };
}

export interface RectDraft {
  x0: number; y0: number; x1: number; y1: number;
}

export function finishRect(d: RectDraft, color: string, strokeWidth: number): Op {
  const id = newId();
  const x = Math.min(d.x0, d.x1), y = Math.min(d.y0, d.y1);
  const w = Math.abs(d.x1 - d.x0), h = Math.abs(d.y1 - d.y0);
  const shape: Shape = { id, kind: "rect", color, strokeWidth, x, y, w, h };
  return { type: "add", shape_id: id, shape };
}

export function finishEllipse(d: RectDraft, color: string, strokeWidth: number): Op {
  const id = newId();
  const x = Math.min(d.x0, d.x1), y = Math.min(d.y0, d.y1);
  const w = Math.abs(d.x1 - d.x0), h = Math.abs(d.y1 - d.y0);
  const shape: Shape = { id, kind: "ellipse", color, strokeWidth, x, y, w, h };
  return { type: "add", shape_id: id, shape };
}

export function makeText(x: number, y: number, text: string, color: string, size = 18): Op {
  const id = newId();
  const shape: Shape = { id, kind: "text", color, strokeWidth: 1, x, y, text, size };
  return { type: "add", shape_id: id, shape };
}
