import { api, connect, esc, fmt, label, piece } from "./common.js";

const $ = (id) => document.getElementById(id);
const screen = $("screen");
let S = null;          // latest state from the server
let built = null;      // which screen is currently built
let catalog = [];
let lastMsg = 0;
let doneTimer = null;

const act = (path, body) => api(path, body ?? {}).catch((e) => toast(e.message, "error"));

function toast(text, level = "info") {
  const t = $("toast");
  t.textContent = text;
  t.className = "show " + level;
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = ""), 3500);
}

// ---------------------------------------------------------------- scanning
function buildScanning() {
  const groups = {};
  for (const p of catalog.filter((p) => p.lookup)) (groups[p.lookup] ||= []).push(p);
  screen.innerHTML = `
    <section class="card basket">
      <h2>Your basket</h2>
      <div class="lines" id="lines"></div>
      <div class="total-row"><span>Total</span><span class="amount num" id="total"></span></div>
    </section>
    <section class="side">
      <div class="card scan">
        <h2>Scan an item</h2>
        <input id="code" placeholder="Scan a barcode or a voucher code" autocomplete="off">
      </div>
      <div class="card">
        <h2>Items without a barcode</h2>
        <div class="lookup">
          ${Object.entries(groups).map(([g, ps]) => `<h3>${esc(g)}</h3>` + ps.map((p) =>
            `<button data-code="${esc(p.code)}">${esc(p.name)}<small>${fmt(p.price)}</small></button>`).join("")).join("")}
        </div>
      </div>
      <div class="pay" id="pay"></div>
    </section>`;
  const input = $("code");
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && input.value.trim()) {
      act("/api/scan", { code: input.value.trim() });
      input.value = "";
    }
  });
  screen.querySelectorAll(".lookup button").forEach((b) => (b.onclick = () => act("/api/scan", { code: b.dataset.code })));
  input.focus();
}

function updateScanning() {
  const s = S.session;
  $("lines").innerHTML = s.items.length || s.vouchers_in.length
    ? s.items.map((i) => `
        <div class="line">
          <div>${esc(i.name)}<div class="muted num">${fmt(i.price)} each</div></div>
          <div class="qty">
            <button data-q="${esc(i.code)}" data-d="-1">−</button>
            <span class="num">${i.qty}</span>
            <button data-q="${esc(i.code)}" data-d="1">+</button>
          </div>
          <div class="price num">${fmt(i.price * i.qty)}</div>
        </div>`).join("") +
      s.vouchers_in.map((v) => `
        <div class="line voucher"><div>Voucher ${esc(v.code)}</div><div></div><div class="price num">${fmt(-v.amount)}</div></div>`).join("")
    : `<div class="empty">Scan your first item to start.</div>`;
  $("lines").querySelectorAll("button[data-q]").forEach((b) => (b.onclick = () => {
    const item = s.items.find((i) => i.code === b.dataset.q);
    act("/api/qty", { code: item.code, qty: item.qty + Number(b.dataset.d) });
  }));
  $("total").textContent = fmt(s.vouchers_in.length ? s.remaining : s.total);

  const empty = !s.items.length;
  $("pay").innerHTML = !empty && s.remaining === 0
    ? `<button class="primary big wide" id="finish">Finish (paid by voucher)</button>`
    : `<button class="primary big" id="cash" ${empty ? "disabled" : ""}>Pay with cash</button>
       <button class="primary big" id="card" ${empty ? "disabled" : ""}>Pay with card</button>
       <button class="danger wide" id="clear" ${empty && !s.vouchers_in.length ? "disabled" : ""}>Clear basket</button>`;
  $("cash") && ($("cash").onclick = () => act("/api/pay/cash"));
  $("card") && ($("card").onclick = () => act("/api/pay/card"));
  $("clear") && ($("clear").onclick = () => act("/api/cancel"));
  $("finish") && ($("finish").onclick = () => act("/api/pay/finish"));
}

// ---------------------------------------------------------------- cash
function buildCash() {
  screen.innerHTML = `
    <section class="card paybox">
      <div class="muted">Left to pay</div>
      <div class="due num" id="due"></div>
      <div class="figures">
        <div><span class="muted">Total</span><b class="num" id="ftotal"></b></div>
        <div><span class="muted">Cash in</span><b class="num" id="fcash"></b></div>
      </div>
      <div>
        <div class="muted" style="margin-bottom:10px">The machine can take right now</div>
        <div class="accepts" id="accepts"></div>
      </div>
      <p class="muted hint" id="hint"></p>
      <div class="inserted" id="inserted"></div>
      <div class="actions" id="cashActions"></div>
    </section>`;
}

function updateCash() {
  const s = S.session;
  $("due").textContent = fmt(s.remaining);
  $("ftotal").textContent = fmt(s.total - s.vouchers_in.reduce((a, v) => a + v.amount, 0));
  $("fcash").textContent = fmt(s.cash_total);
  $("accepts").innerHTML = S.accepted_now.map((a) => piece(a.denom, a.ok ? "" : "off")).join("");
  const refused = S.accepted_now.filter((a) => !a.ok).map((a) => label(a.denom));
  const list = refused.length > 6 ? "" : " Not taken now: " + refused.join(", ") + ".";
  $("hint").textContent = !refused.length
    ? "Insert notes or coins. Change comes out automatically."
    : S.devices.dispenser_fault
      ? "Change is out of order, so the machine only takes money up to what is left to pay." + list
      : "Greyed out pieces would need more change than the machine holds, so it will hand them back." + list;
  $("inserted").innerHTML = s.cash_in.map((d) => piece(d)).join("");
  $("cashActions").innerHTML = `
    <button class="big" id="restCard">${s.cash_in.length ? "Pay the rest by card" : "Pay by card instead"}</button>
    ${s.cash_in.length
      ? `<button class="big danger" id="refund">Cancel and refund ${fmt(s.cash_total)}</button>`
      : `<button class="big" id="back">Back to basket</button>`}`;
  $("restCard").onclick = () => act("/api/pay/card");
  $("refund") && ($("refund").onclick = () => act("/api/cancel"));
  $("back") && ($("back").onclick = () => act("/api/back"));
}

// ---------------------------------------------------------------- simple screens
function buildWaiting(title, sub) {
  screen.innerHTML = `
    <section class="card paybox" style="justify-content:center">
      <div class="spinner"></div>
      <div class="due" style="font-size:2rem">${title}</div>
      <p class="muted">${sub}</p>
    </section>`;
}

function buildDone() {
  const s = S.session;
  const given = s.change_given.reduce((a, c) => a + c.denom * c.count, 0);
  const lines = s.items.map((i) => `<div><span>${i.qty} x ${esc(i.name)}</span><span>${fmt(i.price * i.qty)}</span></div>`).join("");
  const pays = [
    ...s.vouchers_in.map((v) => `<div><span>Voucher ${esc(v.code)}</span><span>${fmt(v.amount)}</span></div>`),
    s.cash_total ? `<div><span>Cash</span><span>${fmt(s.cash_total)}</span></div>` : "",
    s.card_paid ? `<div><span>Card</span><span>${fmt(s.card_paid)}</span></div>` : "",
    s.change_due ? `<div><span>${s.cancelled ? "Refund" : "Change"}</span><span>${fmt(given)}</span></div>` : "",
    s.voucher_out ? `<div><span>Voucher ${esc(s.voucher_out.code)}</span><span>${fmt(s.voucher_out.amount)}</span></div>` : "",
  ].join("");
  screen.innerHTML = `
    <section class="card paybox">
      <div class="due" style="font-size:2.4rem">${s.cancelled ? "Payment cancelled" : "Thank you!"}</div>
      ${s.change_given.length ? `
        <div><div class="muted" style="margin-bottom:8px">Take your ${s.cancelled ? "money" : "change"}: <b>${fmt(given)}</b></div>
        <div class="inserted">${s.change_given.flatMap((c) => Array(c.count).fill(piece(c.denom))).join("")}</div></div>` : ""}
      ${s.voucher_out ? `
        <div class="voucher-box">
          <div class="muted">The machine could not pay ${fmt(s.voucher_out.amount)} in cash. This voucher is on your receipt.</div>
          <div class="code">${esc(s.voucher_out.code)}</div>
          <div class="muted">Scan it at any lane, or show it at the service desk.</div>
        </div>` : ""}
      ${s.cancelled ? "" : `<div class="receipt">${lines}<hr><div><b>Total</b><b>${fmt(s.total)}</b></div><hr>${pays}</div>`}
      <button class="primary big" id="again">Start a new shop</button>
      <p class="muted">This screen resets in a few seconds.</p>
    </section>`;
  $("again").onclick = () => act("/api/new");
  clearTimeout(doneTimer);
  doneTimer = setTimeout(() => S.session.state === "done" && act("/api/new"), s.voucher_out ? 45000 : 20000);
}

// ---------------------------------------------------------------- dispatch
function render() {
  const s = S.session;
  const key = s.state + ":" + s.id;
  if (key !== built) {
    clearTimeout(doneTimer);
    built = key;
    if (s.state === "scanning") buildScanning();
    else if (s.state === "cash") buildCash();
    else if (s.state === "card") buildWaiting("Follow the card reader", `Paying ${fmt(s.remaining)} by card.`);
    else if (s.state === "dispensing") buildWaiting(s.cancelled ? "Returning your money" : "Paying your change", `${fmt(s.change_due)} is coming out below.`);
    else if (s.state === "done") buildDone();
  }
  if (s.state === "scanning") updateScanning();
  if (s.state === "cash") updateCash();

  if (S.message && S.message.id !== lastMsg) {
    lastMsg = S.message.id;
    toast(S.message.text, S.message.level);
  }
  renderSim();
}

// ---------------------------------------------------------------- simulator
function buildSim() {
  const notes = [20000, 10000, 5000, 2000, 1000, 500];
  const coins = [200, 100, 50, 20, 10, 5, 2, 1];
  const tray = (el, list) => {
    el.innerHTML = list.map((d) => `<button data-d="${d}" title="Insert ${label(d)}">${piece(d)}</button>`).join("");
    el.querySelectorAll("button").forEach((b) => (b.onclick = () => act("/api/sim/insert", { denom: Number(b.dataset.d) })));
  };
  tray($("simNotes"), notes);
  tray($("simCoins"), coins);
  $("simFake").onclick = () => act("/api/sim/insert", { denom: 2000, fake: true });
  $("simJam").onclick = () => act("/api/sim/jam", { on: !S.devices.dispenser_jam_next });
  $("simCard").onclick = () => act("/api/sim/card", { on: S.devices.card_mode !== "approve" });
  $("simPaper").onclick = async () => {
    const r = await api("/api/sim/paper", { on: $("simPaper").dataset.paper !== "1" });
    showPaper(r.paper);
  };
  api("/api/sim/receipt").then((r) => showPaper(r.paper));
  const scan = catalog.filter((p) => p.barcode).slice(0, 8);
  $("simScan").innerHTML = scan.map((p) => `<button class="" style="background:#3a4148;color:#e7eaee;border:1px solid #4b535c;padding:6px 10px;font-size:.82rem" data-b="${p.barcode}">${esc(p.name)}</button>`).join("");
  $("simScan").querySelectorAll("button").forEach((b) => (b.onclick = () => act("/api/scan", { code: b.dataset.b })));
  $("simToggle").onclick = () => $("kiosk").classList.toggle("with-sim");
}

function showPaper(on) {
  $("simPaper").dataset.paper = on ? "1" : "0";
  $("simPaper").textContent = on ? "Paper: loaded" : "Paper: out";
  $("simPaper").classList.toggle("on", !on);
}

let receiptsSeen = -1;
async function refreshReceipt() {
  const r = await api("/api/sim/receipt");
  if (r.count !== receiptsSeen) {
    receiptsSeen = r.count;
    $("simReceipt").textContent = r.text;
  }
}

function renderSim() {
  if (S.session.state === "done") setTimeout(refreshReceipt, 300);
  const d = S.devices;
  $("simJam").classList.toggle("on", d.dispenser_jam_next);
  $("simJam").textContent = d.dispenser_jam_next ? "Next payout will jam" : "Jam the next payout";
  $("simFault").textContent = d.dispenser_fault ? `Fault: ${d.dispenser_fault}. Clear it on the staff screen.` : "";
  $("simCard").classList.toggle("on", d.card_mode !== "approve");
  $("simCard").textContent = d.card_mode === "approve" ? "Next card: approve" : "Next card: decline";
}

// ---------------------------------------------------------------- start
catalog = await api("/api/catalog");
buildSim();
connect((state) => {
  S = state;
  $("lane").textContent = state.lane;
  render();
}, (up) => $("link").classList.toggle("on", up));
