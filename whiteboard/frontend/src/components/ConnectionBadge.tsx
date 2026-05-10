import { useStore } from "../store";

export default function ConnectionBadge({ code }: { code: string }) {
  const connected = useStore((s) => s.connected);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <span style={{
        width: 8, height: 8, borderRadius: "50%",
        background: connected ? "#22c55e" : "#ef4444",
      }} />
      <span style={{ fontSize: 13, color: "#555" }}>
        Room <b style={{ fontFamily: "monospace" }}>{code}</b>
        {!connected && <span style={{ color: "#ef4444" }}> · reconnecting</span>}
      </span>
    </div>
  );
}
