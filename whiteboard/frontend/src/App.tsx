import { Route, Routes } from "react-router-dom";
import RoomGate from "./components/RoomGate";
import Whiteboard from "./components/Whiteboard";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RoomGate />} />
      <Route path="/room/:code" element={<Whiteboard />} />
    </Routes>
  );
}
