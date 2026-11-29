# Model card: qayd receipt-total model v1.0

## Overview
A logistic model that scores every numeric token on a receipt and picks the one that is the receipt
total. It runs after OCR and before the ledger rules.

## Intended use
- Extracting the total from a photographed receipt as a first pass for bookkeeping.
- Demonstration of a document-understanding pipeline end to end.

## Not intended for
- Posting entries without human review.
- Receipts from a country or layout family not represented in training.

## Data
SROIE (ICDAR 2019): 160 real receipts, 143 with a usable ground-truth total. Split 100 train / 43
held-out test by receipt.

## Features (15)
Has cents, currency mark, value relative to the largest number on the receipt, is-largest, top-2 by
value, line position, vertical and horizontal position, font size relative to the page median,
keyword on the same line, keyword in the previous two lines, distance to the nearest keyword, appears
after the first keyword line, tokens on the line, text length.

## Performance
Total exact match 69.8% vs 34.9% for a keyword regex. Token AUC 0.914, token F1 0.196 (one positive
among roughly forty candidates per receipt, so per-receipt accuracy is the metric that matters).

## Limitations
Several printed totals (subtotal, rounding, change, balance) confuse it; a reconciliation pass is the
next step. Merchant and date extraction are rule-based and weaker than the total model.
