# qayd

**A photographed receipt becomes a balanced accounting entry.** qayd reads a receipt with OCR, picks
the real total out of every number on the page with a trained model, and writes a double-entry journal
you can export to CSV.

Live demo: **https://mahmoudabdalhamid10-alt.github.io/qayd/**

![qayd demo](docs/preview.png)

## Results (43 held-out real receipts, never used for training)

| Field | qayd | Baseline |
| --- | --- | --- |
| Total, exact to the cent | **69.8%** | 34.9% (keyword regex) |
| Date, exact | **83.7%** | - |
| Merchant, fuzzy match | 41.9% | - |
| Token-level AUC (is this number the total?) | **0.914** | - |

The baseline is what most receipt scripts do: take the last number on a line containing "total", or
the largest number on the receipt. It gets a third of them. The model gets seven in ten.

## How it works

```
receipt photo
  → Tesseract (psm 6): every word with a position
  → candidates: every number on the receipt
  → 15 features per candidate: value rank, line position, font size,
    distance to a "total" keyword, currency marks, digits after the point
  → logistic model scores each candidate, the highest wins
  → ledger rules: merchant → expense account, GST/SST line → input tax,
    expense debited, cash credited
```

The model is a logistic regression, so the demo can run it in the browser with no server and the
weights are readable in `models/model.json`.

## Where it fails

Honest failure list from the held-out set (receipt id, dataset total, what qayd picked):

| Receipt | Expected | qayd | Regex baseline |
| --- | --- | --- | --- |
| 134 | 21.40 | 0.20 | 21.40 |
| 083 | 18.80 | 17.75 | 18.80 |
| 042 | 64.15 | 6.00 | 0.00 |
| 133 | 248.05 | 234.00 | 248.05 |
| 130 | 63.60 | 60.00 | 360.00 |

The misses are receipts that print several totals (subtotal, rounding, change, a loyalty balance).
A production build would add a second pass: cross-check the model's pick against the printed
subtotal, tax and change lines, and send anything that does not reconcile to a human.

## What is in the box

| Path | What it is |
| --- | --- |
| `src/ocr.py` | Tesseract wrapper, positioned tokens |
| `src/parse.py` | number parsing, candidate features, date and merchant extraction |
| `src/train.py` | training, held-out evaluation, model export |
| `src/ledger.py` | account mapping, tax split, double-entry journal |
| `src/pipeline.py` | CLI: images in, journal CSV out |
| `models/model.json` | the exported weights and metrics |
| `docs/` | the static demo (GitHub Pages) |
| `tests/` | parsing, model and ledger tests |

## Reproduce

```bash
pip install -r requirements.txt          # needs tesseract installed
python data/fetch_data.py                # 160 receipts from SROIE
python src/ocr_batch.py --max-seconds 600
python src/train.py                      # trains and writes models/model.json
python src/pipeline.py --input data/img/087.jpg --output journal.csv
python -m pytest -q
```

## Data

SROIE, the ICDAR 2019 Robust Reading Challenge on Scanned Receipts: 160 receipts with ground-truth
merchant, date and total. Real photographed receipts, Malaysian retail.

## Honest limitations

- One country's receipts. Malaysian receipts print GST and Malay keywords; Egyptian receipts print
  different VAT lines and Arabic, so the account rules and the model would need retraining.
- Line items are not extracted. The journal is one expense line plus tax, not a per-item breakdown.
- Merchant extraction is the weakest field (42% fuzzy match); it feeds the account choice, so a wrong
  merchant can mean a wrong account. The demo shows the account and the reason for it so a human can
  correct it in one glance.
- Not a posting system. No approval step, no reconciliation, no audit trail.
