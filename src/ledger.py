"""Map an extracted receipt to double-entry accounting lines."""
from __future__ import annotations

ACCOUNTS = [
    ("6100", "Groceries & pantry", (
        "market", "grocer", "super", "fresh", "mart", "food mart", "souk", "supermarch",
        "سوق", "بقاله", "سوبر ماركت", "تموين", "بقالة", "خضار")),
    ("6200", "Fuel & vehicle", (
        "petrol", "shell", "petronas", "caltex", "fuel", "gas station", "essence", "benzin",
        "بنزين", "محطه", "محطة", "وقود")),
    ("6300", "Pharmacy & health", (
        "pharmacy", "farmasi", "clinic", "medical", "dental", "pharmacie", "apotheke",
        "صيدليه", "صيدلية", "عياده", "عيادة", "مستشفي", "مستشفى", "تحاليل")),
    ("6400", "Dining & hospitality", (
        "restaurant", "cafe", "coffee", "kitchen", "bistro", "eatery", "brasserie",
        "مطعم", "كافيه", "قهوه", "قهوة", "بوفيه")),
    ("6500", "Hardware & maintenance", (
        "hardware", "trading", "electrical", "plumb", "tools", "quincaillerie", "baumarkt",
        "ادوات", "سباكه", "سباكة", "كهرباء", "ورشه", "ورشة")),
    ("6600", "Office & stationery", (
        "stationery", "book", "office", "print", "copy", "papeterie", "papier",
        "مكتبه", "مكتبة", "قرطاسيه", "طباعه", "طباعة")),
    ("6700", "Transport & delivery", (
        "taxi", "ride", "courier", "logistic", "transport", "uber", "careem",
        "تاكسي", "اوبر", "أوبر", "كريم", "شحن", "توصيل", "مواصلات")),
    ("6800", "Utilities", (
        "utility", "electric", "water", "telecom", "mobile", "internet", "vodafone",
        "كهربا", "مياه", "غاز", "اتصالات", "انترنت", "إنترنت", "فودافون")),
]
DEFAULT_ACCOUNT = ("6900", "General expense")
CASH = ("1010", "Cash on hand")


def classify(merchant: str) -> tuple[str, str, str]:
    try:
        import normalize
        low = normalize.normalize_text(merchant or "").lower()
    except ImportError:
        low = (merchant or "").lower()
    for code, name, keys in ACCOUNTS:
        if any(k in low for k in keys):
            return code, name, f"matched '{next(k for k in keys if k in low)}'"
    return DEFAULT_ACCOUNT[0], DEFAULT_ACCOUNT[1], "no keyword matched, default account"


def journal(merchant: str, total: float, date: str | None, tax: float = 0.0,
            currency: str | None = None) -> dict:
    code, name, why = classify(merchant)
    net = round(total - tax, 2)
    lines = [
        {"account": code, "name": name, "debit": net, "credit": 0.0},
    ]
    if tax > 0:
        lines.append({"account": "1400", "name": "Input tax receivable", "debit": round(tax, 2), "credit": 0.0})
    lines.append({"account": CASH[0], "name": CASH[1], "debit": 0.0, "credit": round(total, 2)})
    return {
        "date": date,
        "currency": currency,
        "memo": (merchant or "Receipt")[:60],
        "lines": lines,
        "balanced": abs(sum(l["debit"] for l in lines) - sum(l["credit"] for l in lines)) < 0.005,
        "classification": why,
    }


def extract_tax(text: str, total: float) -> float:
    """Pull an explicit tax amount when the receipt prints one (GST/SST/VAT)."""
    import re
    for line in text.splitlines():
        low = line.lower()
        if any(k in low for k in ("gst", "sst", "vat", "tax")):
            nums = [float(m) for m in re.findall(r"\d+[.,]\d{2}", line.replace(",", "."))]
            for n in nums:
                if 0 < n < total * 0.5:
                    return round(n, 2)
    return 0.0
