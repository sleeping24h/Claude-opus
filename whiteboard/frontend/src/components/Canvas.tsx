/**
 * Main canvas: handles pointer events, emits ops, renders shapes + live
 * strokes + remote cursors on every frame via requestAnimationFrame.
 */
import { useEffect, useRef } from "react";
import { useStore } from "../store";
import { drawCursor, drawLiveStroke, drawShape } from "../draw/renderer";
import { PenSession, RectDraft, extendPen, finishEllipse, finishPen, finishRect, makeText, startPen } from "../draw/tools";
import type { WB } from "../ws";

const THROTTLE_MS = 25;  // ~40 fps live stroke broadcast

export default function Canvas({ ws }: { ws: WB }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const rafRef = useRef<number | null>(null);

  // Tool-local state (kept out of Zustand because it changes at pointer rate).
  const penRef = useRef<PenSession | null>(null);
  const rectRef = useRef<RectDraft | null>(null);
  const lastEmitRef = useRef<number>(0);
  const lastCursorRef = useRef<number>(0);

  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d")!;

    function resize() {
      const { clientWidth, clientHeight } = canvas;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = clientWidth * dpr;
      canvas.height = clientHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    window.addEventListener("resize", resize);

    function frame() {
      const { shapes, liveStrokes, cursors } = useStore.getState();
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Committed shapes.
      for (const id of Object.keys(shapes)) drawShape(ctx, shapes[id]);

      // Local preview for rect/ellipse draft.
      if (rectRef.current) {
        const s = useStore.getState();
        const d = rectRef.current;
        ctx.save();
        ctx.strokeStyle = s.color_picker;
        ctx.lineWidth = s.strokeWidth;
        if (s.tool === "rect") {
          ctx.strokeRect(
            Math.min(d.x0, d.x1), Math.min(d.y0, d.y1),
            Math.abs(d.x1 - d.x0), Math.abs(d.y1 - d.y0)
          );
        } else if (s.tool === "ellipse") {
          ctx.beginPath();
          ctx.ellipse(
            (d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2,
            Math.abs(d.x1 - d.x0) / 2, Math.abs(d.y1 - d.y0) / 2,
            0, 0, Math.PI * 2
          );
          ctx.stroke();
        }
        ctx.restore();
      }

      // Remote live strokes.
      for (const k of Object.keys(liveStrokes)) {
        const ls = liveStrokes[k];
        drawLiveStroke(ctx, ls.color, ls.points);
      }

      // Local pen in-flight.
      if (penRef.current) {
        const s = useStore.getState();
        drawLiveStroke(ctx, s.color_picker, penRef.current.points);
      }

      // Remote cursors.
      for (const k of Object.keys(cursors)) {
        const c = cursors[k];
        drawCursor(ctx, c.x, c.y, c.color, c.name);
      }

      rafRef.current = requestAnimationFrame(frame);
    }
    rafRef.current = requestAnimationFrame(frame);

    return () => {
      window.removeEventListener("resize", resize);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  function pointFor(e: React.PointerEvent): { x: number; y: number } {
    const rect = (e.target as HTMLCanvasElement).getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top };
  }

  function onPointerDown(e: React.PointerEvent) {
    (e.target as HTMLCanvasElement).setPointerCapture(e.pointerId);
    const { x, y } = pointFor(e);
    const s = useStore.getState();
    if (s.tool === "pen") {
      penRef.current = startPen(x, y);
    } else if (s.tool === "rect" || s.tool === "ellipse") {
      rectRef.current = { x0: x, y0: y, x1: x, y1: y };
    } else if (s.tool === "text") {
      const text = window.prompt("Text:");
      if (text && text.trim()) {
        const op = makeText(x, y, text.trim(), s.color_picker);
        const { op: applied, lamport } = s.applyLocal(op);
        ws.sendOp(applied, lamport);
      }
    }
  }

  function onPointerMove(e: React.PointerEvent) {
    const { x, y } = pointFor(e);
    const now = performance.now();

    // Throttle cursor broadcast.
    if (now - lastCursorRef.current > THROTTLE_MS) {
      ws.sendCursor(x, y);
      lastCursorRef.current = now;
    }

    if (penRef.current) {
      extendPen(penRef.current, x, y);
      if (now - lastEmitRef.current > THROTTLE_MS) {
        ws.sendLive({ points: penRef.current.points });
        lastEmitRef.current = now;
      }
    } else if (rectRef.current) {
      rectRef.current.x1 = x;
      rectRef.current.y1 = y;
    }
  }

  function onPointerUp(_e: React.PointerEvent) {
    const s = useStore.getState();
    if (penRef.current) {
      const op = finishPen(penRef.current, s.color_picker, s.strokeWidth);
      if (op) {
        const { op: applied, lamport } = s.applyLocal(op);
        ws.sendOp(applied, lamport);
      }
      ws.sendLive({ points: [], done: true });
      penRef.current = null;
    } else if (rectRef.current) {
      const d = rectRef.current;
      if (Math.abs(d.x1 - d.x0) > 3 && Math.abs(d.y1 - d.y0) > 3) {
        const op = s.tool === "rect"
          ? finishRect(d, s.color_picker, s.strokeWidth)
          : finishEllipse(d, s.color_picker, s.strokeWidth);
        const { op: applied, lamport } = s.applyLocal(op);
        ws.sendOp(applied, lamport);
      }
      rectRef.current = null;
    }
  }

  return (
    <canvas
      ref={ref}
      style={{ width: "100%", height: "100%", cursor: "crosshair", background: "#fff", touchAction: "none" }}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
    />
  );
}
