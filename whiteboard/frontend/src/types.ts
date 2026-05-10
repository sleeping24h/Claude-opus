export type ShapeKind = "pen" | "rect" | "ellipse" | "text";

export interface BaseShape {
  id: string;
  kind: ShapeKind;
  color: string;
  strokeWidth: number;
}

export interface PenShape extends BaseShape {
  kind: "pen";
  points: number[]; // flat [x0,y0,x1,y1,...]
}
export interface RectShape extends BaseShape {
  kind: "rect";
  x: number; y: number; w: number; h: number;
}
export interface EllipseShape extends BaseShape {
  kind: "ellipse";
  x: number; y: number; w: number; h: number;
}
export interface TextShape extends BaseShape {
  kind: "text";
  x: number; y: number; text: string; size: number;
}

export type Shape = PenShape | RectShape | EllipseShape | TextShape;

export type Op =
  | { type: "add";    shape_id: string; shape: Shape }
  | { type: "update"; shape_id: string; patch: Partial<Shape> }
  | { type: "delete"; shape_id: string };

export interface PresenceUser {
  user_id: string;
  name: string;
  color: string;
}

export interface ServerMsg_Hello {
  kind: "hello";
  user_id: string;
  color: string;
  lamport: number;
  shapes: Record<string, Shape>;
  users: PresenceUser[];
}
export interface ServerMsg_Op {
  kind: "op";
  lamport: number;
  author_id: string;
  op: Op;
}
export interface ServerMsg_Relay {
  kind: "live_stroke" | "cursor";
  author_id: string;
  payload: any;
}
export interface ServerMsg_Presence {
  kind: "presence";
  users: PresenceUser[];
}
export type ServerMsg = ServerMsg_Hello | ServerMsg_Op | ServerMsg_Relay | ServerMsg_Presence;

export type Tool = "pen" | "rect" | "ellipse" | "text" | "select";
