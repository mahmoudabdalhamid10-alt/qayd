// Text mode: paste a receipt's text in any language and see qayd read it.
// This panel uses the same rules the Python pipeline uses for numbers,
// keywords, currency and account codes. The trained token model is what runs
// on the six real receipts above; here we are honest and use rules only.
const TM = (() => {
  const DIGITS = { "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9", "٫": ".", "٬": "," };

  const KEYWORDS = ["total", "grand total", "amount due", "amount", "subtotal", "net", "to pay",
    "إجمالي", "الاجمالي", "الإجمالي", "مجموع", "المجموع", "صافي", "الصافي", "المبلغ", "مبلغ", "المطلوب", "للدفع", "الباقي",
    "montant", "a payer", "à payer", "ttc", "summe", "gesamt", "gesamtbetrag", "betrag", "zu zahlen",
    "importe", "a pagar", "totale", "importo", "valor", "toplam", "tutar", "jumlah", "bayar",
    "итого", "сумма", "جمع", "کل", "कुल", "राशि"];

  const CURRENCIES = [
    ["EGP", ["egp", "e£", "ج.م", "جم", "جنيه", "le"]], ["SAR", ["sar", "ر.س", "ريال"]],
    ["AED", ["aed", "د.إ", "درهم"]], ["KWD", ["kwd", "د.ك"]], ["QAR", ["qar", "ر.ق"]],
    ["USD", ["usd", "$", "us$"]], ["EUR", ["eur", "€"]], ["GBP", ["gbp", "£"]],
    ["TRY", ["try", "₺", "tl"]], ["INR", ["inr", "₹", "rs."]], ["MYR", ["myr", "rm"]],
    ["IDR", ["idr", "rp"]], ["JPY", ["jpy", "¥", "円"]], ["CNY", ["cny", "rmb", "元"]],
  ];

  const ACCOUNTS = [
    ["6100", "Groceries & pantry", ["market", "grocer", "super", "mart", "souk", "سوق", "بقاله", "بقالة", "سوبر ماركت", "تموين", "خضار"]],
    ["6200", "Fuel & vehicle", ["petrol", "fuel", "benzin", "بنزين", "محطه", "محطة", "وقود"]],
    ["6300", "Pharmacy & health", ["pharmacy", "clinic", "medical", "dental", "صيدليه", "صيدلية", "عياده", "عيادة", "مستشفي", "مستشفى", "تحاليل"]],
    ["6400", "Dining & hospitality", ["restaurant", "cafe", "coffee", "مطعم", "كافيه", "قهوه", "قهوة"]],
    ["6500", "Hardware & maintenance", ["hardware", "electrical", "tools", "ادوات", "سباكه", "سباكة", "كهرباء", "ورشه"]],
    ["6600", "Office & stationery", ["stationery", "book", "office", "print", "مكتبه", "مكتبة", "قرطاسيه", "طباعه"]],
    ["6700", "Transport & delivery", ["taxi", "ride", "courier", "uber", "careem", "تاكسي", "اوبر", "كريم", "شحن", "توصيل"]],
    ["6800", "Utilities", ["utility", "electric", "water", "telecom", "internet", "كهربا", "مياه", "غاز", "اتصالات", "انترنت", "فودافون"]],
  ];

  function normalizeText(text) {
    let t = (text || "").normalize("NFKC");
    t = t.replace(/[٠-٩۰-۹٫٬]/g, (c) => DIGITS[c] || c);
    t = t.replace(/\u0640/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه");
    return t.replace(/\s+/g, " ").trim();
  }

  function parseAmount(text) {
    let s = normalizeText(text).replace(/[^\d,.]/g, "");
    if (!s || !/\d/.test(s)) return null;
    const hasComma = s.includes(","), hasDot = s.includes(".");
    if (hasComma && hasDot) {
      if (s.lastIndexOf(",") > s.lastIndexOf(".")) s = s.replace(/\./g, "").replace(",", ".");
      else s = s.replace(/,/g, "");
    } else if (hasComma) {
      const i = s.lastIndexOf(","), tail = s.slice(i + 1);
      s = (tail.length === 1 || tail.length === 2) ? s.slice(0, i) + "." + tail : s.replace(/,/g, "");
    }
    const v = parseFloat(s);
    return Number.isFinite(v) && v >= 0 && v < 1e7 ? v : null;
  }

  // keywords are folded with the same normaliser as the receipt text, so
  // "إجمالي" matches after the alef variants are folded to a plain alef
  const KEYWORDS_FOLDED = KEYWORDS.map((k) => normalizeText(k).toLowerCase());

  function hasKeyword(line) {
    const low = normalizeText(line).toLowerCase();
    return KEYWORDS_FOLDED.some((k) => low.includes(k));
  }

  function detectCurrency(text) {
    const low = normalizeText(text).toLowerCase();
    for (const [code, hints] of CURRENCIES) if (hints.some((h) => low.includes(h))) return code;
    return null;
  }

  function detectLanguages(text) {
    const out = [];
    if (/[\u0600-\u06FF]/.test(text)) out.push("ara");
    if (/[A-Za-z]/.test(text)) out.push("eng");
    if (/[\u0400-\u04FF]/.test(text)) out.push("rus");
    if (/[\u0900-\u097F]/.test(text)) out.push("hin");
    return out.length ? out : ["eng"];
  }

  function classify(merchant) {
    const low = normalizeText(merchant || "").toLowerCase();
    for (const [code, name, keys] of ACCOUNTS) {
      const hit = keys.find((k) => low.includes(k));
      if (hit) return { code, name, why: `matched "${hit}"` };
    }
    return { code: "6900", name: "General expense", why: "no keyword matched, default account" };
  }

  function parseReceiptText(text) {
    const lines = (text || "").split(/\n+/).map((l) => l.trim()).filter(Boolean);
    let total = null, source = "no number found";
    for (const line of lines) {
      if (!hasKeyword(line)) continue;
      const nums = (normalizeText(line).match(/\d[\d,.]*\d|\d/g) || [])
        .map(parseAmount).filter((v) => v !== null);
      if (nums.length) { total = Math.max(...nums); source = `keyword line: "${line}"`; break; }
    }
    if (total === null) {
      const all = [];
      for (const line of lines) {
        for (const m of normalizeText(line).match(/\d[\d,.]*\d|\d/g) || []) {
          const v = parseAmount(m);
          if (v !== null) all.push(v);
        }
      }
      if (all.length) { total = Math.max(...all); source = "largest number on the page"; }
    }
    const merchantLine = lines.find((l) => !/\d/.test(l)) || lines[0] || "";
    const dateMatch = (text || "").match(/(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})/);
    return {
      merchant: merchantLine.slice(0, 60),
      date: dateMatch ? dateMatch[1].replace(/[./]/g, "-") : null,
      total: total === null ? 0 : Math.round(total * 100) / 100,
      currency: detectCurrency(text),
      languages: detectLanguages(text),
      account: classify(merchantLine),
      source,
    };
  }

  return { parseReceiptText, normalizeText, parseAmount, detectCurrency, detectLanguages };
})();

document.addEventListener("DOMContentLoaded", () => {
  const box = document.getElementById("tmInput");
  const btn = document.getElementById("tmRun");
  const out = document.getElementById("tmOut");
  if (!box || !btn || !out) return;
  const sample = "مطعم البركة\n٢ شارع الجيش، القاهرة\nإجمالي ٢٤٥٫٥٠ جنيه\nضريبة ١٤٫٠٠\nشكرا لزيارتكم";
  box.value = sample;
  const run = () => {
    const r = TM.parseReceiptText(box.value);
    const money = (v) => (r.currency ? `${v.toFixed(2)} ${r.currency}` : v.toFixed(2));
    out.innerHTML = `
      <dl class="fields">
        <dt>Merchant</dt><dd>${r.merchant || "-"}</dd>
        <dt>Date</dt><dd>${r.date || "not found"}</dd>
        <dt>Total</dt><dd class="big">${money(r.total)}</dd>
        <dt>Language</dt><dd>${r.languages.join(", ")}</dd>
        <dt>Currency</dt><dd>${r.currency || "not printed"}</dd>
        <dt>Expense account</dt><dd>${r.account.code} ${r.account.name}</dd>
        <dt>Why this account</dt><dd class="muted">${r.account.why}</dd>
        <dt>How the total was chosen</dt><dd class="muted">${r.source}</dd>
      </dl>`;
  };
  btn.addEventListener("click", run);
  box.addEventListener("input", run);
  run();
});
