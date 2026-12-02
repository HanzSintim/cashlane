// Shared helpers for both screens.
export const fmt = (c) => (c < 0 ? "-" : "") + "€" + Math.floor(Math.abs(c) / 100) + "." + String(Math.abs(c) % 100).padStart(2, "0");
export const label = (d) => (d >= 100 && d % 100 === 0 ? "€" + d / 100 : d + "c");
export const isNote = (d) => d >= 500;

export function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = sessionStorage.getItem("staffToken");
  if (token) headers["X-Staff-Token"] = token;
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const err = new Error((d && d.en) || d || res.statusText);
    err.fr = d && d.fr;
    err.status = res.status;
    throw err;
  }
  return data;
}

// Live state over a WebSocket, reconnecting if the server restarts.
// The staff feed (path "/ws/staff") sends the token as its first message.
// onRefused is called if the server rejects it; no reconnect then.
export function connect(onState, onStatus, { path = "/ws", token = null, onRefused = null } = {}) {
  let ws;
  const open = () => {
    ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + path);
    ws.onopen = () => {
      if (token) ws.send(JSON.stringify({ token }));
      onStatus && onStatus(true);
    };
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (!data.error) onState(data);
    };
    ws.onclose = (e) => {
      onStatus && onStatus(false);
      if (e.code === 4401) return onRefused && onRefused();
      setTimeout(open, 1000);
    };
  };
  open();
  return { close: () => { ws.onclose = null; ws.close(); } };
}

// A note or coin drawn in its real colours.
const NOTE_COLOURS = { 500: "#8b8f94", 1000: "#c8474b", 2000: "#3e6fb8", 5000: "#e08a2c", 10000: "#3f9a5a", 20000: "#d6b23a", 50000: "#8a5a9e" };
export function piece(d, extra = "") {
  if (isNote(d)) {
    return `<span class="note ${extra}" style="--c:${NOTE_COLOURS[d] || "#888"}">${label(d)}</span>`;
  }
  const kind = d <= 5 ? "copper" : d <= 50 ? "gold" : "bimetal";
  return `<span class="coin ${kind} ${extra}">${label(d)}</span>`;
}
