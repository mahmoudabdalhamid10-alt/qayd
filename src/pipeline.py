"""End to end: receipt image(s) -> journal CSV."""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger import extract_tax, journal  # noqa: E402
from ocr import tesseract_tokens  # noqa: E402
from parse import candidates, extract_date, extract_merchant, text_of  # noqa: E402
import normalize  # noqa: E402
from train import pick  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def process(image: str, model: dict, lang: str = "eng") -> dict:
    tokens = tesseract_tokens(image, lang=lang)
    text = text_of(tokens)
    cands = candidates(tokens)
    chosen, prob = pick(cands, model["weights"], model["intercept"])
    total = chosen["value"] if chosen else 0.0
    merchant, date = extract_merchant(tokens), extract_date(tokens)
    currency = normalize.detect_currency(text)
    return {
        "image": image, "merchant": merchant, "date": date, "total": round(total, 2),
        "confidence": round(prob, 3), "currency": currency,
        "languages": normalize.detect_languages(text),
        "journal": journal(merchant, total, date, extract_tax(text, total), currency),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--output", default="journal.csv")
    ap.add_argument("--lang", default="eng",
                    help='Tesseract language packs, e.g. "ara+eng" or "deu+fra+eng"')
    args = ap.parse_args()
    with open(os.path.join(HERE, "models", "model.json")) as fh:
        model = json.load(fh)
    rows = [process(p, model, args.lang) for p in args.input]
    with open(args.output, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "memo", "account", "account_name", "debit", "credit"])
        for r in rows:
            for line in r["journal"]["lines"]:
                w.writerow([r["date"] or "", r["merchant"], line["account"], line["name"],
                            line["debit"] or "", line["credit"] or ""])
    print(json.dumps([{k: r[k] for k in ("image", "merchant", "date", "total", "currency",
                                         "languages", "confidence")}
                      for r in rows], indent=1, ensure_ascii=False))
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
