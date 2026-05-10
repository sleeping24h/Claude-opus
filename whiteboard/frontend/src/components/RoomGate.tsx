import { useState } from "react";
import { useNavigate } from "react-router-dom";

/** Landing screen: create a new room or join by invite code. */
export default function RoomGate() {
  const nav = useNavigate();
  const [code, setCode] = useState("");
  const [name, setName] = useState(localStorage.getItem("wb:name") ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function persistName() {
    localStorage.setItem("wb:name", name.trim() || "anon");
  }

  async function onCreate() {
    setError(null);
    setBusy(true);
    try {
      persistName();
      const r = await fetch("/api/rooms", { method: "POST" });
      if (!r.ok) throw new Error(`create failed: ${r.status}`);
      const j = await r.json();
      nav(`/room/${j.code}`);
    } catch (e: any) {
      setError(e.message ?? "failed");
    } finally {
      setBusy(false);
    }
  }

  async function onJoin() {
    setError(null);
    const c = code.trim().toUpperCase();
    if (c.length !== 6) {
      setError("Invite code must be 6 characters");
      return;
    }
    setBusy(true);
    try {
      persistName();
      const r = await fetch(`/api/rooms/${c}`);
      if (r.status === 404) { setError("Room not found"); return; }
      if (!r.ok) throw new Error(`lookup failed: ${r.status}`);
      nav(`/room/${c}`);
    } catch (e: any) {
      setError(e.message ?? "failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={wrap}>
      <div style={card}>
        <h1 style={{ margin: 0, fontSize: 28 }}>Whiteboard</h1>
        <p style={{ color: "#666", marginTop: 8 }}>
          Collaborative drawing with realtime sync.
        </p>

        <label style={label}>Your name</label>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="anon"
          maxLength={32}
          style={input}
        />

        <button style={primaryBtn} disabled={busy} onClick={onCreate}>
          {busy ? "..." : "Create new room"}
        </button>

        <div style={{ textAlign: "center", color: "#aaa", margin: "16px 0" }}>or</div>

        <label style={label}>Invite code</label>
        <input
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          placeholder="ABC123"
          maxLength={6}
          style={{ ...input, fontFamily: "monospace", letterSpacing: 2, fontSize: 18 }}
        />
        <button style={secondaryBtn} disabled={busy} onClick={onJoin}>
          {busy ? "..." : "Join room"}
        </button>

        {error && <div style={errorStyle}>{error}</div>}
      </div>
    </div>
  );
}

const wrap: React.CSSProperties = {
  height: "100%",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
};
const card: React.CSSProperties = {
  background: "#fff",
  padding: 32,
  borderRadius: 12,
  width: 360,
  boxShadow: "0 4px 20px rgba(0,0,0,0.08)",
};
const label: React.CSSProperties = {
  display: "block",
  marginTop: 16,
  marginBottom: 6,
  fontSize: 13,
  color: "#666",
};
const input: React.CSSProperties = {
  width: "100%",
  padding: "10px 12px",
  border: "1px solid #ddd",
  borderRadius: 6,
  fontSize: 14,
  boxSizing: "border-box",
};
const primaryBtn: React.CSSProperties = {
  width: "100%",
  marginTop: 16,
  padding: "12px 16px",
  border: "none",
  background: "#0070f3",
  color: "#fff",
  borderRadius: 6,
  fontSize: 14,
  cursor: "pointer",
};
const secondaryBtn: React.CSSProperties = { ...primaryBtn, background: "#222" };
const errorStyle: React.CSSProperties = {
  marginTop: 12,
  padding: 10,
  background: "#fee",
  border: "1px solid #fcc",
  borderRadius: 6,
  color: "#c00",
  fontSize: 13,
};
