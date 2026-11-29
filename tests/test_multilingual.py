"""The parsing layer must not care which language or digit system a receipt uses."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import normalize
import parse
from ledger import classify


def test_arabic_indic_digits():
    assert normalize.parse_amount("٥٣٨٫٠٠") == 538.0
    assert normalize.parse_amount("١٢٣") == 123.0
    assert normalize.parse_amount("۲۵۰") == 250.0  # Persian digits


def test_decimal_comma_and_thousand_separators():
    assert normalize.parse_amount("1.234,50") == 1234.5
    assert normalize.parse_amount("1,234.50") == 1234.5
    assert normalize.parse_amount("45,90") == 45.9
    assert normalize.parse_amount("12,50") == 12.5


def test_total_keywords_across_languages():
    for line in ["Grand Total 12.00", "المجموع 12.00", "Gesamtbetrag 12,00",
                 "Net à payer 12,00", "Toplam 12,00", "Итого 12,00"]:
        assert normalize.has_total_keyword(line), line
    assert not normalize.has_total_keyword("thank you for visiting")


def test_currency_detection():
    assert normalize.detect_currency("المجموع 100 جنيه") == "EGP"
    assert normalize.detect_currency("Total 45,90 €") == "EUR"
    assert normalize.detect_currency("jumlah RM 9.60") == "MYR"
    assert normalize.detect_currency("total 10") is None


def test_candidates_find_arabic_total():
    tokens = [
        {"text": "مطعم البركة", "line": 0, "left": 0, "top": 0, "width": 120, "height": 20},
        {"text": "المجموع", "line": 1, "left": 0, "top": 40, "width": 70, "height": 20},
        {"text": "٢٤٥٫٥٠", "line": 1, "left": 150, "top": 40, "width": 80, "height": 24},
    ]
    cands = parse.candidates(tokens)
    assert cands and cands[-1]["value"] == 245.5


def test_account_classification_in_arabic():
    code, name, _ = classify("صيدلية العزبي")
    assert code == "6300"
    code, name, _ = classify("مطعم البركة")
    assert code == "6400"
