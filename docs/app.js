/* qayd demo: runs the exported token model and the ledger rules in the browser. */
let MODEL = null, SAMPLES = null;
const $ = (id) => document.getElementById(id);
const money = (v) => Number(v).toFixed(2);

const ACCOUNTS = [
  ["6100", "Groceries & pantry", ["market", "grocer", "super", "fresh", "mart"]],
  ["6200", "Fuel & vehicle", ["petrol", "shell", "petronas", "caltex", "fuel"]],
  ["6300", "Pharmacy & health", ["pharmacy", "farmasi", "clinic", "medical", "dental"]],
  ["6400", "Dining & hospitality", ["restaurant", "cafe", "coffee", "kitchen", "bistro"]],
  ["6500", "Hardware & maintenance", ["hardware", "trading", "electrical", "plumb", "tools"]],
  ["6600", "Office & stationery", ["stationery", "book", "office", "print", "copy"]],
  ["6700", "Transport & delivery", ["taxi", "ride", "courier", "logistic", "transport"]],
  ["6800", "Utilities", ["utility", "electric", "water", "telecom", "mobile", "internet"]],
];
const TOTAL_KEYWORDS = ["total", "jumlah", "grand", "amount", "net", "bayar", "tunai",
  "cash", "round", "balance", "due", "subtotal", "sub-total"];

const num = (t) => {
  const cleaned = String(t).replace(/[^\d,.]/g, "");
  if (!cleaned) return null;
  let s = cleaned;
  const hasComma = s.includes(","), hasDot = s.includes(".");
  if (hasComma && hasDot) {
    s = s.lastIndexOf(",") > s.lastIndexOf(".")
      ? s.replace(/\./g, "").replace(",", ".")
      : s.replace(/,/g, "");
  } else if (hasComma) {
    const i = s.lastIndexOf(",");
    const tail = s.slice(i + 1);
    s = tail.length === 2 ? s.slice(0, i) + "." + tail : s.replace(/,/g, "");
  }
  const v = parseFloat(s);
  return Number.isFinite(v) && v >= 0 ? v : null;
};

function lines(tokens) {
  const map = new Map();
  tokens.forEach((t) => {
    if (!map.has(t.line)) map.set(t.line, []);
    map.get(t.line).push(t);
  });
  return [...map.keys()].sort((a, b) => a - b)
    .map((k) => ({ key: k, row: map.get(k).sort((a, b) => a.left - b.left) }));
}
const rowText = (row) => row.map((t) => t.text).join(" ");
const hasKw = (s) => TOTAL_KEYWORDS.some((k) => s.toLowerCase().includes(k));

function candidates(tokens) {
  const ls = lines(tokens);
  const nLines = Math.max(ls.length, 1);
  const heights = tokens.map((t) => t.height).sort((a, b) => a - b);
  const medH = heights[Math.floor(heights.length / 2)] || 1;
  const maxTop = Math.max(...tokens.map((t) => t.top + t.height), 1);
  const maxLeft = Math.max(...tokens.map((t) => t.left + t.width), 1);
  const numeric = [];
  ls.forEach((entry, li) => {
    entry.row.forEach((t) => {
      const v = num(t.text);
      if (v !== null && /\d/.test(t.text)) numeric.push({ li, t, v, text: rowText(entry.row) });
    });
  });
  if (!numeric.length) return [];
  const maxV = Math.max(...numeric.map((n) => n.v)) || 1;
  const ranked = [...numeric.keys()].sort((a, b) => numeric[b].v - numeric[a].v);
  const rankOf = new Map(ranked.map((idx, r) => [idx, r]));
  const kwLines = ls.map((e, i) => (hasKw(rowText(e.row)) ? i : -1)).filter((i) => i >= 0);

  return numeric.map((n, i) => {
    const prev = ls.slice(Math.max(0, n.li - 2), n.li).map((e) => rowText(e.row).toLowerCase());
    const dist = kwLines.length ? Math.min(...kwLines.map((k) => Math.abs(n.li - k))) : 99;
    const f = [
      /[.,]\d{2}$/.test(n.t.text) ? 1 : 0,
      /(rm|myr|usd|\$|egp|sr|aed)/i.test(n.t.text) ? 1 : 0,
      Math.min(n.v / maxV, 2),
      rankOf.get(i) === 0 ? 1 : 0,
      rankOf.get(i) <= 2 ? 1 : 0,
      n.li / nLines,
      n.t.top / maxTop,
      n.t.left / maxLeft,
      Math.min(n.t.height / medH, 3),
      hasKw(n.text) ? 1 : 0,
      prev.some((p) => hasKw(p)) ? 1 : 0,
      Math.min(dist, 12) / 12,
      kwLines.length && n.li > Math.min(...kwLines) ? 1 : 0,
      ls[n.li].row.length / 6,
      Math.min(n.t.text.length, 12) / 12,
    ];
    const z = MODEL.intercept + f.reduce((s, x, k) => s + x * MODEL.weights[k], 0);
    return { value: n.v, text: n.t.text, p: 1 / (1 + Math.exp(-z)) };
  });
}

function classify(merchant) {
  const low = (merchant || "").toLowerCase();
  for (const [code, name, keys] of ACCOUNTS) {
    const hit = keys.find((k) => low.includes(k));
    if (hit) return { code, name, why: `matched "${hit}"` };
  }
  return { code: "6900", name: "General expense", why: "no keyword matched, default account" };
}

function taxOf(text, total) {
  for (const line of String(text).split("\n")) {
    if (/(gst|sst|vat|tax)/i.test(line)) {
      const nums = (line.replace(/,/g, ".").match(/\d+\.\d{2}/g) || []).map(Number);
      const hit = nums.find((n) => n > 0 && n < total * 0.5);
      if (hit) return hit;
    }
  }
  return 0;
}

function render(index) {
  const r = SAMPLES[index];
  $("receiptImage").src = r.image;
  $("receiptName").textContent = `receipt ${r.id}`;

  const cands = candidates(r.tokens);
  const best = cands.reduce((a, b) => (b.p > a.p ? b : a), cands[0]);
  const total = best.value;
  const acct = classify(r.merchant);
  const tax = taxOf(r.text, total);
  const net = Math.max(total - tax, 0);

  $("merchant").textContent = r.merchant || "(not found)";
  $("date").textContent = r.date || "not found";
  $("total").textContent = money(total);
  $("confidence").textContent = `${(best.p * 100).toFixed(0)}% confidence`;
  $("account").textContent = `${acct.code} ${acct.name}`;
  $("accountWhy").textContent = acct.why;
  $("expected").textContent = `dataset answer ${money(r.expected_total)} ` +
    (Math.abs(r.expected_total - total) < 0.011 ? "(match)" : "(differs)");

  const rows = [{ account: acct.code, name: acct.name, debit: net, credit: 0 }];
  if (tax > 0) rows.push({ account: "1400", name: "Input tax receivable", debit: tax, credit: 0 });
  rows.push({ account: "1010", name: "Cash on hand", debit: 0, credit: total });
  $("journalRows").innerHTML = rows.map((l) => `<tr>
      <td>${l.account}</td><td>${l.name}</td>
      <td>${l.debit ? money(l.debit) : ""}</td><td>${l.credit ? money(l.credit) : ""}</td>
    </tr>`).join("") + `<tr class="totals"><td></td><td>Total</td>
      <td>${money(rows.reduce((s, l) => s + l.debit, 0))}</td>
      <td>${money(rows.reduce((s, l) => s + l.credit, 0))}</td></tr>`;

  $("ocrText").textContent = r.text;
  $("csv").onclick = () => downloadCsv(r, rows);
}

function downloadCsv(r, rows) {
  const head = "date,memo,account,account_name,debit,credit\n";
  const body = rows.map((l) =>
    [r.date || "", (r.merchant || "").replace(/,/g, " "), l.account, l.name, l.debit || "", l.credit || ""].join(",")).join("\n");
  const blob = new Blob([head + body], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `journal-${r.id}.csv`;
  a.click();
}

async function init() {
  MODEL = await (await fetch("model.json")).json();
  SAMPLES = await (await fetch("samples.json")).json();
  const m = MODEL.metrics;
  $("stats").innerHTML = [
    ["Receipts", m.n_receipts], ["Total exact", (m.total_exact_ml * 100).toFixed(0) + "%"],
    ["Regex baseline", (m.total_exact_regex * 100).toFixed(0) + "%"],
    ["Date exact", (m.date_exact * 100).toFixed(0) + "%"], ["Token AUC", m.token_auc],
  ].map(([k, v]) => `<span class="pill">${k} <strong>${v}</strong></span>`).join("");
  const strip = $("strip");
  SAMPLES.forEach((r, i) => {
    const b = document.createElement("button");
    b.className = "thumb";
    b.innerHTML = `<img src="${r.image}" alt="receipt ${r.id}"><span>${r.id}</span>`;
    b.onclick = () => {
      [...strip.children].forEach((c) => c.classList.remove("active"));
      b.classList.add("active");
      render(i);
    };
    if (i === 0) b.classList.add("active");
    strip.appendChild(b);
  });
  render(0);
}

init();
