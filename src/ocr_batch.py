"""OCR every downloaded receipt into data/ocr/<id>.json (resumable, time-budgeted)."""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr import tesseract_tokens  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-seconds", type=float, default=100)
    args = ap.parse_args()
    out_dir = os.path.join(HERE, "data", "ocr")
    os.makedirs(out_dir, exist_ok=True)
    started = time.time()
    done = 0
    for img in sorted(glob.glob(os.path.join(HERE, "data", "img", "*.jpg"))):
        rid = os.path.splitext(os.path.basename(img))[0]
        out = os.path.join(out_dir, rid + ".json")
        if os.path.exists(out):
            continue
        if time.time() - started > args.max_seconds:
            break
        try:
            tokens = tesseract_tokens(img)
        except Exception as exc:
            print(f"{rid}: OCR failed: {exc}")
            continue
        with open(out, "w") as fh:
            json.dump(tokens, fh)
        done += 1
    total = len(glob.glob(os.path.join(out_dir, "*.json")))
    print(f"ocr'd {done} this run, {total} cached")


if __name__ == "__main__":
    main()
