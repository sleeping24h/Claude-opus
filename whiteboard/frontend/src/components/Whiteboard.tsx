import { useEffect, useMemo } from "react";
import { useParams } from "react-router-dom";
import Canvas from "./Canvas";
import ConnectionBadge from "./ConnectionBadge";
import Toolbar from "./Toolbar";
import UserList from "./UserList";
import { useStore } from "../store";
import { WB, wsUrl } from "../ws";

export default function Whiteboard() {
  const { code = "" } = useParams();
  const name = localStorage.getItem("wb:name") || "anon";

  const ws = useMemo(() => new WB(wsUrl(code), name), [code, name]);

  useEffect(() => {
    ws.connect();
    return () => ws.disconnect();
  }, [ws]);

  function onUndo() {
    const r = useStore.getState().undo();
    if (r) ws.sendOp(r.op, r.lamport);
  }
  function onRedo() {
    const r = useStore.getState().redo();
    if (r) ws.sendOp(r.op, r.lamport);
  }

  return (
    <div style={layout}>
      <div style={topBar}>
        <ConnectionBadge code={code} />
        <button
          style={copyBtn}
          onClick={() => navigator.clipboard.writeText(code)}
          title="Copy invite code"
        >
          Copy code
        </button>
      </div>

      <Toolbar onUndo={onUndo} onRedo={onRedo} />

      <div style={{ flex: 1, display: "flex", minHeight: 0 }}>
        <div style={{ flex: 1, position: "relative" }}>
          <Canvas ws={ws} />
        </div>
        <UserList />
      </div>
    </div>
  );
}

const layout: React.CSSProperties = {
  height: "100%",
  display: "flex",
  flexDirection: "column",
};
const topBar: React.CSSProperties = {
  padding: "8px 16px",
  borderBottom: "1px solid #e5e5e5",
  background: "#fff",
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
};
const copyBtn: React.CSSProperties = {
  padding: "6px 12px",
  border: "1px solid #ddd",
  background: "#fff",
  borderRadius: 4,
  fontSize: 12,
  cursor: "pointer",
};
