"""Language handling shared by the parser: digits, separators, words, currency.

A receipt can arrive in any language and any digit system. Everything that
looks at a number or at the word "total" goes through this module first, so the
rest of the pipeline only ever sees ASCII digits and one keyword list.
"""
from __future__ import annotations

import re
import unicodedata

# Arabic-Indic (U+0660-0669) and Extended Arabic-Indic / Persian (U+06F0-06F9)
_DIGITS = {0x0660 + i: str(i) for i in range(10)}
_DIGITS.update({0x06F0 + i: str(i) for i in range(10)})
# Arabic decimal separator and thousands separator
_DIGITS[0x066B] = "."
_DIGITS[0x066C] = ","

# words that mean "total" or "amount due", by language
TOTAL_KEYWORDS = {
    "en": ["total", "grand total", "amount due", "amount", "balance due", "net", "subtotal", "sub-total", "to pay", "cash", "change"],
    "ar": ["إجمالي", "الاجمالي", "الإجمالي", "مجموع", "المجموع", "صافي", "الصافي", "المبلغ", "مبلغ", "المطلوب", "للدفع", "الدفع", "نقدا", "نقداً", "الباقي", "ضريبة"],
    "fr": ["total", "montant", "a payer", "à payer", "net a payer", "net à payer", "ttc", "espece", "espèce", "rendu"],
    "de": ["summe", "gesamt", "gesamtbetrag", "betrag", "zu zahlen", "zwischensumme", "bar", "ruckgeld", "rückgeld"],
    "es": ["total", "importe", "a pagar", "subtotal", "efectivo", "cambio"],
    "it": ["totale", "importo", "da pagare", "contanti", "resto"],
    "pt": ["total", "valor", "a pagar", "dinheiro", "troco"],
    "tr": ["toplam", "tutar", "odenecek", "ödenecek", "nakit", "para üstü"],
    "id": ["jumlah", "total", "bayar", "tunai", "kembali"],
    "ms": ["jumlah", "total", "bayar", "tunai", "baki"],
    "ru": ["итого", "сумма", "к оплате", "наличные", "сдача"],
    "fa": ["جمع", "مبلغ", "قابل پرداخت", "نقدی"],
    "ur": ["کل", "رقم", "کل رقم", "ادا"],
    "hi": ["कुल", "राशि", "देय"],
}

CURRENCY_HINTS = [
    ("EGP", ["egp", "e£", "ج.م", "جم", "جنيه", "le"]),
    ("SAR", ["sar", "ر.س", "ريال", "﷼"]),
    ("AED", ["aed", "د.إ", "درهم"]),
    ("KWD", ["kwd", "د.ك", "دينار كويتي"]),
    ("QAR", ["qar", "ر.ق"]),
    ("USD", ["usd", "$", "us$"]),
    ("EUR", ["eur", "€"]),
    ("GBP", ["gbp", "£"]),
    ("TRY", ["try", "₺", "tl"]),
    ("INR", ["inr", "₹", "rs."]),
    ("MYR", ["myr", "rm"]),
    ("IDR", ["idr", "rp"]),
    ("JPY", ["jpy", "¥", "円"]),
    ("CNY", ["cny", "rmb", "元"]),
]

_WS = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Fold digits, separators and Arabic letter variants into one form."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.translate(_DIGITS)
    # Arabic letter variants that OCR mixes up, and the tatweel
    text = (text.replace("\u0640", "")
                .replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه"))
    return _WS.sub(" ", text).strip()


def all_keywords() -> tuple[str, ...]:
    words = []
    for lang_words in TOTAL_KEYWORDS.values():
        for w in lang_words:
            words.append(normalize_text(w).lower())
    return tuple(sorted(set(words), key=len, reverse=True))


_KEYWORDS = all_keywords()


def has_total_keyword(text: str) -> bool:
    low = normalize_text(text).lower()
    return any(k in low for k in _KEYWORDS)


def detect_currency(text: str) -> str | None:
    """Guess the currency from a line of receipt text, or None."""
    low = normalize_text(text).lower()
    for code, hints in CURRENCY_HINTS:
        for hint in hints:
            if hint in low:
                return code
    return None


def detect_languages(text: str) -> list[str]:
    """Rough script detection, used to pick Tesseract language packs."""
    langs = []
    if re.search(r"[\u0600-\u06FF]", text):
        langs.append("ara")
    if re.search(r"[A-Za-z]", text):
        langs.append("eng")
    if re.search(r"[\u0400-\u04FF]", text):
        langs.append("rus")
    if re.search(r"[\u0900-\u097F]", text):
        langs.append("hin")
    return langs or ["eng"]


def parse_amount(text: str) -> float | None:
    """Read an amount written in any convention: 1.234,50 / 1,234.50 / ٩٠٠٫٠٠."""
    cleaned = normalize_text(text)
    cleaned = re.sub(r"[^\d,.]", "", cleaned)
    if not cleaned or not re.search(r"\d", cleaned):
        return None
    has_comma, has_dot = "," in cleaned, "." in cleaned
    if has_comma and has_dot:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif has_comma:
        head, _, tail = cleaned.rpartition(",")
        # a comma with one or two trailing digits is a decimal comma
        cleaned = f"{head}.{tail}" if len(tail) in (1, 2) else cleaned.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if 0 <= value < 10_000_000 else None
