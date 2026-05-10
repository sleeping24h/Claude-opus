import { useStore } from "../store";
import { Tool } from "../types";

interface Props {
  onUndo: () => void;
  onRedo: () => void;
}

export default function Toolbar({ onUndo, onRedo }: Props) {
  const { tool, setTool, color_picker, setColor, strokeWidth, setStrokeWidth, canUndo, canRedo } = useStore();

  const tools: { id: Tool; label: string }[] = [
    { id: "pen", label: "Pen" },
    { id: "rect", label: "Rect" },
    { id: "ellipse", label: "Ellipse" },
    { id: "text", label: "Text" },
  ];

  return (
    <div style={bar}>
      {tools.map(t => (
        <button
          key={t.id}
          onClick={() => setTool(t.id)}
          style={{ ...btn, background: tool === t.id ? "#0070f3" : "#eee", color: tool === t.id ? "#fff" : "#222" }}
        >
          {t.label}
        </button>
      ))}

      <div style={sep} />

      <label style={{ fontSize: 13, color: "#555" }}>
        Color:&nbsp;
        <input type="color" value={color_picker} onChange={(e) => setColor(e.target.value)} />
      </label>

      <label style={{ fontSize: 13, color: "#555", marginLeft: 12 }}>
        Width:&nbsp;
        <input
          type="range" min={1} max={20}
          value={strokeWidth}
          onChange={(e) => setStrokeWidth(parseInt(e.target.value))}
        />
        <span style={{ marginLeft: 6 }}>{strokeWidth}</span>
      </label>

      <div style={sep} />

      <button style={btn} disabled={!canUndo} onClick={onUndo}>Undo</button>
      <button style={btn} disabled={!canRedo} onClick={onRedo}>Redo</button>
    </div>
  );
}

const bar: React.CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 6,
  padding: "8px 12px",
  borderBottom: "1px solid #e5e5e5",
  background: "#fafafa",
};
const btn: React.CSSProperties = {
  padding: "6px 12px",
  border: "none",
  borderRadius: 4,
  background: "#eee",
  fontSize: 13,
  cursor: "pointer",
};
const sep: React.CSSProperties = {
  width: 1,
  height: 24,
  background: "#ddd",
  margin: "0 8px",
};
