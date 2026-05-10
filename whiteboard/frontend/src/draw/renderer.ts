import type { Shape } from "../types";

/** Draw a single shape on a 2D context. Pure, no side-effects on inputs. */
export function drawShape(ctx: CanvasRenderingContext2D, s: Shape) {
  ctx.save();
  ctx.strokeStyle = s.color;
  ctx.fillStyle = s.color;
  ctx.lineWidth = s.strokeWidth;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  switch (s.kind) {
    case "pen":
      drawPolyline(ctx, s.points);
      break;
    case "rect":
      ctx.strokeRect(s.x, s.y, s.w, s.h);
      break;
    case "ellipse":
      ctx.beginPath();
      ctx.ellipse(s.x + s.w / 2, s.y + s.h / 2, Math.abs(s.w / 2), Math.abs(s.h / 2), 0, 0, Math.PI * 2);
      ctx.stroke();
      break;
    case "text":
      ctx.font = `${s.size}px -apple-system, Segoe UI, Roboto, sans-serif`;
      ctx.textBaseline = "top";
      ctx.fillText(s.text, s.x, s.y);
      break;
  }
  ctx.restore();
}

export function drawLiveStroke(ctx: CanvasRenderingContext2D, color: string, points: number[]) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  ctx.globalAlpha = 0.8;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  drawPolyline(ctx, points);
  ctx.restore();
}

function drawPolyline(ctx: CanvasRenderingContext2D, points: number[]) {
  if (points.length < 2) return;
  ctx.beginPath();
  ctx.moveTo(points[0], points[1]);
  for (let i = 2; i < points.length; i += 2) {
    ctx.lineTo(points[i], points[i + 1]);
  }
  ctx.stroke();
}

export function drawCursor(
  ctx: CanvasRenderingContext2D,
  x: number, y: number, color: string, name: string
) {
  ctx.save();
  ctx.fillStyle = color;
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 1.5;

  // Arrow (triangle)
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x + 12, y + 4);
  ctx.lineTo(x + 4, y + 12);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Name pill
  ctx.font = "12px -apple-system, Segoe UI, Roboto, sans-serif";
  const w = ctx.measureText(name).width + 10;
  ctx.fillStyle = color;
  ctx.fillRect(x + 12, y + 12, w, 18);
  ctx.fillStyle = "#fff";
  ctx.fillText(name, x + 17, y + 15);
  ctx.restore();
}
