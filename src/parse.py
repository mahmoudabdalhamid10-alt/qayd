"""Turn OCR tokens into receipt fields: candidates, features, date, merchant."""
from __future__ import annotations

import re

try:  # package import
    from . import normalize
except ImportError:  # direct script import
    import normalize

CURRENCY = ("rm", "myr", "usd", "$", "egp", "le", "sr", "aed", "total", "amount")
TOTAL_KEYWORDS = ("total", "jumlah", "grand", "amount", "net", "bayar", "tunai",
                  "cash", "round", "balance", "due", "subtotal", "sub-total")
SKIP_MERCHANT = ("invoice", "receipt", "cash bill", "tax", "thank", "welcome",
                 "gst", "sst", "document", "original", "duplicate", "tel", "fax")

NUM_RE = re.compile(r"^[^\d]*?(\d[\d,.\s]*\d|\d)[^\d]*$")


def normalize_number(text: str) -> float | None:
    """Parse an amount written in any language or digit system."""
    return normalize.parse_amount(text)


def _legacy_normalize_number(text: str) -> float | None:
    """Kept for reference: the English/Malay-only parser qayd started with."""
    cleaned = re.sub(r"[^\d,.]", "", text)
    if not cleaned:
        return None
    has_comma, has_dot = "," in cleaned, "." in cleaned
    if has_comma and has_dot:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif has_comma:
        head, _, tail = cleaned.rpartition(",")
        cleaned = f"{head}.{tail}" if len(tail) == 2 else cleaned.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if 0 <= value < 10_000_000 else None


def lines_of(tokens: list[dict]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for t in tokens:
        out.setdefault(t["line"], []).append(t)
    for row in out.values():
        row.sort(key=lambda t: t["left"])
    return out


def line_text(row: list[dict]) -> str:
    return " ".join(t["text"] for t in row)


def has_keyword(text: str) -> bool:
    """True when the line carries a 'total' word in any supported language."""
    return normalize.has_total_keyword(text)


def candidates(tokens: list[dict]) -> list[dict]:
    """Every numeric token with the features the model scores."""
    lines = lines_of(tokens)
    order = sorted(lines)
    line_index = {k: i for i, k in enumerate(order)}
    n_lines = max(len(order), 1)
    heights = [t["height"] for t in tokens] or [1]
    med_height = sorted(heights)[len(heights) // 2] or 1
    max_top = max((t["top"] + t["height"] for t in tokens), default=1) or 1
    max_left = max((t["left"] + t["width"] for t in tokens), default=1) or 1

    numeric = []
    for key in order:
        for t in lines[key]:
            value = normalize_number(t["text"])
            if value is not None and re.search(r"\d", t["text"]):
                numeric.append((key, t, value))
    if not numeric:
        return []
    max_value = max(v for _, _, v in numeric) or 1.0
    ranked = sorted(range(len(numeric)), key=lambda i: -numeric[i][2])
    rank_of = {i: r for r, i in enumerate(ranked)}

    keyword_lines = [line_index[k] for k in order if has_keyword(line_text(lines[k]))]
    out = []
    for i, (key, tok, value) in enumerate(numeric):
        li = line_index[key]
        row = lines[key]
        text = tok["text"].lower()
        prev_lines = [line_text(lines[order[j]]).lower() for j in range(max(0, li - 2), li)]
        dist = min((abs(li - kl) for kl in keyword_lines), default=99)
        out.append({
            "text": tok["text"], "value": value, "line": li,
            "features": [
                1.0 if re.search(r"[.,]\d{2}$", tok["text"]) else 0.0,
                1.0 if re.search(r"(rm|myr|usd|\$|egp|sr|aed)", text) else 0.0,
                min(value / max_value, 2.0),
                1.0 if rank_of[i] == 0 else 0.0,
                1.0 if rank_of[i] <= 2 else 0.0,
                li / n_lines,
                tok["top"] / max_top,
                tok["left"] / max_left,
                min(tok["height"] / med_height, 3.0),
                1.0 if has_keyword(line_text(row)) else 0.0,
                1.0 if any(has_keyword(p) for p in prev_lines) else 0.0,
                min(dist, 12) / 12.0,
                1.0 if keyword_lines and li > min(keyword_lines) else 0.0,
                len(row) / 6.0,
                min(len(tok["text"]), 12) / 12.0,
            ],
        })
    return out


FEATURE_NAMES = [
    "has_cents", "has_currency", "value_ratio", "is_max", "top2_value",
    "line_position", "vertical_position", "horizontal_position", "font_size",
    "keyword_same_line", "keyword_prev_lines", "keyword_distance",
    "after_first_keyword", "tokens_on_line", "text_length",
]


DATE_RE = re.compile(r"(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{2,4})")


def extract_date(tokens: list[dict]) -> str | None:
    lines = lines_of(tokens)
    found = []
    for key in sorted(lines):
        text = line_text(lines[key])
        for m in DATE_RE.finditer(text):
            d, mo, y = (int(g) for g in m.groups())
            y = y + 2000 if y < 100 else y
            if not (2015 <= y <= 2026 and 1 <= mo <= 12 and 1 <= d <= 31):
                continue
            low = text.lower()
            score = 0
            if "date" in low or "tarikh" in low:
                score -= 2
            if re.search(r"\d{1,2}:\d{2}", text):
                score -= 1
            if re.search(r"(expiry|exp|valid|member|card)", low):
                score += 3
            found.append((score, key, f"{y:04d}-{mo:02d}-{d:02d}"))
    if not found:
        return None
    found.sort()
    return found[0][2]


def extract_merchant(tokens: list[dict]) -> str:
    lines = lines_of(tokens)
    best, best_score = "", -1
    for key in sorted(lines)[:6]:
        text = line_text(lines[key]).strip()
        low = text.lower()
        if len(text) < 4 or any(s in low for s in SKIP_MERCHANT):
            continue
        letters = sum(ch.isalpha() for ch in text)
        score = letters - abs(len(text) - 24) * 0.2
        if score > best_score:
            best, best_score = text, score
    return best


def text_of(tokens: list[dict]) -> str:
    lines = lines_of(tokens)
    return "\n".join(line_text(lines[k]) for k in sorted(lines))
