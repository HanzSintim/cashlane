import { api, connect, esc, fmt, label, piece } from "./common.js";

const $ = (id) => document.getElementById(id);
const act = (path, body) => api(path, body ?? {}).catch((e) => (e.status === 401 ? askPin() : alert(e.message)));

let feed = null;
function startFeed() {
  if (feed) feed.close();
  feed = connect(render, (up) => $("link").classList.toggle("on", up), {
    path: "/ws/staff",
    token: sessionStorage.getItem("staffToken"),
    onRefused: () => askPin(),
  });
}

function askPin(msg = "") {
  if (feed) { feed.close(); feed = null; }
  sessionStorage.removeItem("staffToken");
  $("signin").hidden = false;
  $("signinMsg").textContent = msg;
  $("pin").value = "";
  $("pin").focus();
}

$("signinForm").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const { token } = await api("/api/staff/login", { pin: $("pin").value });
    sessionStorage.setItem("staffToken", token);
    $("signin").hidden = true;
    startFeed();
  } catch (err) {
    askPin(err.message);
  }
};
$("signout").onclick = async () => {
  await api("/api/staff/logout", {}).catch(() => 0);
  askPin();
};
api("/api/op/check").then(startFeed).catch(() => askPin());

const STATE_NAMES = { scanning: "Customer scanning", cash: "Customer paying cash", card: "Card payment", dispensing: "Paying out", done: "Sale finished" };
const ALERT_TEXT = {
  empty: (d) => `${label(d)} is empty. The machine refuses notes that would need it as change.`,
  low: (d) => `${label(d)} is running low.`,
  full: (d) => `${label(d)} recycler is full. New ones go to the cashbox.`,
  cashbox_full: () => "Cashbox is nearly full. Empty it soon.",
};

function render(S) {
  $("lane").textContent = S.lane;
  $("laneState").textContent = STATE_NAMES[S.session.state] || S.session.state;
  const inv = S.inventory;
  $("sSales").textContent = `${fmt(S.today.sales)} · ${S.today.count} sales`;
  $("sCash").textContent = fmt(S.today.cash);
  $("sCard").textContent = fmt(S.today.card);
  $("sFloat").textContent = fmt(inv.recycler_value);
  $("sBox").textContent = fmt(inv.cashbox_value);

  $("levels").innerHTML = inv.recyclers.map((r) => {
    const pct = Math.round((100 * r.count) / r.capacity);
    const cls = r.count === 0 ? "empty" : r.count < r.low ? "low" : "";
    return `<tr>
      <td>${piece(r.denom)}</td>
      <td class="num">${r.count} / ${r.capacity}</td>
      <td><div class="meter ${cls}"><i style="width:${pct}%"></i></div></td>
      <td><button data-d="${r.denom}" data-n="10">+10</button> <button data-d="${r.denom}" data-n="-1">Fill</button></td>
    </tr>`;
  }).join("");
  $("levels").querySelectorAll("button").forEach((b) => (b.onclick = () => {
    const r = inv.recyclers.find((x) => x.denom === Number(b.dataset.d));
    const n = Number(b.dataset.n) < 0 ? r.capacity - r.count : Number(b.dataset.n);
    act("/api/op/refill", { denom: r.denom, count: n });
  }));

  $("alerts").innerHTML = S.alerts.length
    ? S.alerts.map((a) => `<li class="${a.level}">${esc(a.kind === "fault" ? a.text : ALERT_TEXT[a.kind](a.denom))}</li>`).join("")
    : `<li class="good">All good.</li>`;

  $("cashbox").innerHTML = inv.cashbox.length
    ? `<div class="inserted" style="justify-content:flex-start">${inv.cashbox.map((c) => `${piece(c.denom)} <span class="num">x ${c.count}</span>`).join("&nbsp;&nbsp;")}</div>
       <p class="muted">${inv.cashbox_pieces} of ${inv.cashbox_capacity} pieces</p>`
    : `<p class="muted">Empty.</p>`;

  $("log").innerHTML = S.events.map((e) => `<li><time>${new Date(e.ts * 1000).toLocaleTimeString()}</time><span class="${e.level}">${esc(e.text)}</span></li>`).join("");
  $("clear").disabled = !S.alerts.some((a) => a.kind === "fault");
  $("logStatus").textContent = S.log.ok
    ? `Sales log intact: ${S.log.records} sealed records.`
    : `Sales log broken: ${S.log.why}.`;
}

$("float").onclick = () => act("/api/op/float");
$("empty").onclick = () => confirm("Mark the cashbox as emptied?") && act("/api/op/empty-cashbox");
$("clear").onclick = () => act("/api/op/clear-fault");
