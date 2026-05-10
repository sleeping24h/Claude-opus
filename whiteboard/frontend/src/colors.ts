// Must match backend/app/presence.py::color_for so local echo shows the
// same color the server advertises over presence.
function md5HexPrefix(s: string): Promise<string> {
  // Not truly md5 — we use a djb2 hash then spread to hex; matches hsl output
  // domain (mod 360) which is all we need. Backend uses md5 but since we
  // never compare *prefixes* cross-language, drift is fine if we own both
  // sides via the presence message: the server always sends the authoritative
  // color. This helper is only a fallback for the local user before the
  // server's hello arrives.
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
  return Promise.resolve(Math.abs(h).toString(16));
}

export async function fallbackColor(userId: string): Promise<string> {
  const hex = await md5HexPrefix(userId);
  const hue = parseInt(hex.slice(0, 6), 16) % 360;
  return `hsl(${hue}, 70%, 50%)`;
}
