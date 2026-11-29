"""Train the token model that picks the receipt total, and score the whole pipeline."""
from __future__ import annotations

import glob
import json
import os
import random
import re
import sys
from difflib import SequenceMatcher

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger import extract_tax, journal  # noqa: E402
from parse import (FEATURE_NAMES, candidates, extract_date, extract_merchant,  # noqa: E402
                   text_of)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOL = 0.011


def normalize_key_date(value: str) -> str:
    m = re.match(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", str(value).strip())
    if not m:
        return ""
    d, mo, y = (int(g) for g in m.groups())
    y = y + 2000 if y < 100 else y
    return f"{y:04d}-{mo:02d}-{d:02d}"


def load_dataset():
    rows = []
    for ocr_path in sorted(glob.glob(os.path.join(HERE, "data", "ocr", "*.json"))):
        rid = os.path.splitext(os.path.basename(ocr_path))[0]
        key_path = os.path.join(HERE, "data", "key", rid + ".json")
        if not os.path.exists(key_path):
            continue
        tokens = json.load(open(ocr_path))
        key = json.load(open(key_path))
        try:
            total = float(str(key["total"]).replace(",", ""))
        except (KeyError, ValueError):
            continue
        cands = candidates(tokens)
        if not cands:
            continue
        best = min(range(len(cands)), key=lambda i: abs(cands[i]["value"] - total))
        label_ok = abs(cands[best]["value"] - total) <= TOL
        for i, c in enumerate(cands):
            c["label"] = 1 if (label_ok and i == best) else 0
        rows.append({"id": rid, "tokens": tokens, "key": key, "total": total,
                     "cands": cands})
    return rows


def regex_total(text: str):
    lines = text.splitlines()
    kw = [l for l in lines if re.search(r"total|jumlah|grand|amount", l, re.I)]
    for line in reversed(kw):
        vals = []
        for n in re.findall(r"\d[\d,.]*\d|\d", line):
            try:
                vals.append(float(n.replace(",", "")))
            except ValueError:
                pass
        if vals:
            return max(vals)
    nums = []
    for n in re.findall(r"\d+[.,]\d{2}", text):
        try:
            nums.append(float(n.replace(",", ".")))
        except ValueError:
            pass
    return max(nums) if nums else None


def pick(cands, weights, intercept):
    best, best_p = None, -1.0
    for c in cands:
        z = intercept + sum(w * f for w, f in zip(weights, c["features"]))
        p = 1 / (1 + np.exp(-z))
        if p > best_p:
            best, best_p = c, p
    return best, best_p


def main() -> None:
    rows = load_dataset()
    random.Random(7).shuffle(rows)
    split = int(len(rows) * 0.7)
    train, test = rows[:split], rows[split:]
    X = np.array([c["features"] for r in train for c in r["cands"]], dtype=float)
    y = np.array([c["label"] for r in train for c in r["cands"]], dtype=float)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced")
    clf.fit(X, y)
    weights, intercept = clf.coef_[0].tolist(), float(clf.intercept_[0])

    Xt = np.array([c["features"] for r in test for c in r["cands"]], dtype=float)
    yt = np.array([c["label"] for r in test for c in r["cands"]], dtype=float)
    auc = roc_auc_score(yt, clf.predict_proba(Xt)[:, 1])
    f1 = f1_score(yt, clf.predict(Xt), zero_division=0)

    ml_hits = reg_hits = date_hits = merch_hits = 0
    ml_err = []
    for r in test:
        text = text_of(r["tokens"])
        chosen, _ = pick(r["cands"], weights, intercept)
        if chosen and abs(chosen["value"] - r["total"]) <= TOL:
            ml_hits += 1
        if chosen:
            ml_err.append(abs(chosen["value"] - r["total"]))
        rt = regex_total(text)
        if rt is not None and abs(rt - r["total"]) <= TOL:
            reg_hits += 1
        if extract_date(r["tokens"]) == normalize_key_date(r["key"].get("date", "")):
            date_hits += 1
        if SequenceMatcher(None, extract_merchant(r["tokens"]).lower(),
                           str(r["key"].get("company", "")).lower()).ratio() >= 0.6:
            merch_hits += 1

    n = len(test)
    results = {
        "n_receipts": len(rows), "n_train": len(train), "n_test": n,
        "token_auc": round(float(auc), 4), "token_f1": round(float(f1), 4),
        "total_exact_ml": round(ml_hits / n, 4),
        "total_exact_regex": round(reg_hits / n, 4),
        "total_mae": round(float(np.mean(ml_err)), 4) if ml_err else None,
        "date_exact": round(date_hits / n, 4),
        "merchant_fuzzy": round(merch_hits / n, 4),
    }
    print(json.dumps(results, indent=1))

    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    model = {"feature_names": FEATURE_NAMES, "weights": weights, "intercept": intercept,
             "tolerance": TOL, "metrics": results}
    with open(os.path.join(HERE, "models", "model.json"), "w") as fh:
        json.dump(model, fh, indent=1)

    samples = []
    for r in test[:6]:
        chosen, p = pick(r["cands"], weights, intercept)
        text = text_of(r["tokens"])
        total = chosen["value"] if chosen else 0.0
        merchant = extract_merchant(r["tokens"])
        date = extract_date(r["tokens"])
        samples.append({
            "id": r["id"], "tokens": r["tokens"], "text": text,
            "expected_total": r["total"], "merchant": merchant, "date": date,
            "total": round(total, 2), "confidence": round(p, 3),
            "journal": journal(merchant, total, date, extract_tax(text, total)),
        })
    with open(os.path.join(HERE, "models", "samples.json"), "w") as fh:
        json.dump(samples, fh, indent=1)
    print(f"wrote models/model.json and {len(samples)} demo samples")


if __name__ == "__main__":
    main()
