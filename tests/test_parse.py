import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from ledger import journal  # noqa: E402
from parse import candidates, extract_date, extract_merchant, normalize_number  # noqa: E402


def tokens(rows):
    out = []
    for i, text in enumerate(rows):
        out.append({"text": text, "line": i, "left": 0, "top": i * 20,
                    "width": 40, "height": 12, "conf": 90.0})
    return out


def test_number_formats():
    assert normalize_number("9.00") == 9.0
    assert normalize_number("RM 1,234.50") == 1234.50
    assert normalize_number("9,00") == 9.0
    assert normalize_number("abc") is None


def test_total_candidate_is_the_biggest_after_the_keyword():
    toks = tokens(["SHOP NAME", "Item 3.00", "Item 4.00", "Total 7.00", "Cash 10.00"])
    cands = candidates(toks)
    assert cands
    assert any(abs(c["value"] - 7.0) < 1e-9 for c in cands)
    assert all(len(c["features"]) == 15 for c in cands)


def test_date_and_merchant():
    toks = tokens(["MY MARKET SDN BHD", "Date 25/12/2018", "Total 9.00"])
    assert extract_date(toks) == "2018-12-25"
    assert "MARKET" in extract_merchant(toks)


def test_journal_balances_and_classifies():
    entry = journal("SHELL PETROL STATION", 100.0, "2018-12-25", tax=5.0)
    debits = sum(l["debit"] for l in entry["lines"])
    credits = sum(l["credit"] for l in entry["lines"])
    assert abs(debits - credits) < 0.005
    assert entry["lines"][0]["account"] == "6200"
    assert any(l["account"] == "1400" for l in entry["lines"])
