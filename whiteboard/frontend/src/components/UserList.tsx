import { useStore } from "../store";

export default function UserList() {
  const { users, userId } = useStore();
  return (
    <div style={wrap}>
      <div style={header}>Online ({users.length})</div>
      {users.map((u) => (
        <div key={u.user_id} style={row}>
          <div style={{ ...dot, background: u.color }} />
          <div style={{ flex: 1 }}>
            {u.name}
            {u.user_id === userId && <span style={{ color: "#999" }}> (you)</span>}
          </div>
        </div>
      ))}
    </div>
  );
}

const wrap: React.CSSProperties = {
  width: 200,
  borderLeft: "1px solid #e5e5e5",
  background: "#fafafa",
  padding: 12,
  fontSize: 13,
  overflowY: "auto",
};
const header: React.CSSProperties = {
  fontSize: 12,
  color: "#888",
  textTransform: "uppercase",
  letterSpacing: 0.5,
  marginBottom: 8,
};
const row: React.CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 8,
  padding: "6px 0",
};
const dot: React.CSSProperties = {
  width: 10,
  height: 10,
  borderRadius: "50%",
  flexShrink: 0,
};
