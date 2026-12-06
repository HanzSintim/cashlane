// Print a receipt on this computer's printer (or "Save as PDF"), laid out
// like the 80 mm thermal receipt, with real scannable QR codes for vouchers.
import { esc } from "./common.js";

export function printReceipt(text, qrCodes = []) {
  if (!text) return;
  const codes = [...qrCodes];
  const body = text.split("\n").map((line) => {
    if (line.trim() === "[QR]" && codes.length) {
      const code = codes.shift();
      return `<div class="qr"><img src="/api/qr.svg?code=${encodeURIComponent(code)}" alt="${esc(code)}"></div>`;
    }
    return `<div class="l">${esc(line) || "&nbsp;"}</div>`;
  }).join("");
  const frame = document.createElement("iframe");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  document.body.appendChild(frame);
  const doc = frame.contentDocument;
  doc.open();
  doc.write(`<!doctype html><html><head><meta charset="utf-8"><title>CashLane</title><style>
    @page { size: 80mm auto; margin: 4mm 3mm; }
    body { margin: 0; font: 10.5pt/1.3 Consolas, "Courier New", monospace; color: #000; }
    .l { white-space: pre; }
    .qr { text-align: center; margin: 2mm 0; }
    .qr img { width: 32mm; height: 32mm; }
  </style></head><body>${body}</body></html>`);
  doc.close();
  const imgs = [...doc.images];
  Promise.all(imgs.map((i) => (i.complete ? null : new Promise((r) => { i.onload = i.onerror = r; }))))
    .then(() => {
      frame.contentWindow.focus();
      frame.contentWindow.print();
      setTimeout(() => frame.remove(), 1000);
    });
}
