"""OCR a receipt image into positioned tokens with Tesseract."""
from __future__ import annotations

import csv
import os
import subprocess
import tempfile


def tesseract_tokens(image_path: str, psm: int = 6, lang: str = "eng") -> list[dict]:
    """Return tokens: text, line index, left, top, width, height, confidence.

    ``lang`` is any Tesseract language string, e.g. "eng", "ara", "ara+eng",
    "deu+eng+fra". Install the packs first: apt-get install
    tesseract-ocr-ara tesseract-ocr-deu tesseract-ocr-fra ...
    """
    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.join(tmp, "out")
        subprocess.run(
            ["tesseract", image_path, base, "-l", lang, "--psm", str(psm), "tsv"],
            check=True, capture_output=True, timeout=120,
        )
        tokens, line_keys = [], {}
        with open(base + ".tsv", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if row["level"] != "5":
                    continue
                text = (row["text"] or "").strip()
                if not text:
                    continue
                key = (row["block_num"], row["par_num"], row["line_num"])
                if key not in line_keys:
                    line_keys[key] = len(line_keys)
                tokens.append({
                    "text": text,
                    "line": line_keys[key],
                    "left": int(row["left"]),
                    "top": int(row["top"]),
                    "width": int(row["width"]),
                    "height": int(row["height"]),
                    "conf": float(row["conf"]),
                })
    return tokens


def box_file_tokens(path: str) -> list[dict]:
    """Read an SROIE box file (x1,y1,x2,y2,...,text) into the same token shape."""
    tokens = []
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        for i, row in enumerate(csv.reader(fh)):
            if len(row) < 9:
                continue
            xs = [int(v) for v in row[:8]]
            tokens.append({
                "text": ",".join(row[8:]).strip(),
                "line": i,
                "left": xs[0], "top": xs[1],
                "width": max(xs[2] - xs[0], 1), "height": max(xs[5] - xs[1], 1),
                "conf": 100.0,
            })
    return tokens


def tokens_text(tokens: list[dict]) -> str:
    """Reconstruct reading order text, one line per OCR line."""
    lines: dict[int, list[dict]] = {}
    for t in tokens:
        lines.setdefault(t["line"], []).append(t)
    out = []
    for key in sorted(lines):
        row = sorted(lines[key], key=lambda t: t["left"])
        out.append(" ".join(t["text"] for t in row))
    return "\n".join(out)
