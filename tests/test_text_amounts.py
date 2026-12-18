"""The amount column is refused for text, and only for text.

An object-dtype column is how pandas represents several things that are not text: a column of
`Decimal` amounts, and a column that is entirely empty. Both are read as numbers today, so the
check has to look at the values rather than at the dtype.
"""
from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pytest

from dataranger.patrol import Mapping


def _facts(amounts):
    return pd.DataFrame({
        "txn_id": range(1, len(amounts) + 1),
        "customer_id": [1] * len(amounts),
        "txn_date": pd.to_datetime(["2026-03-01"] * len(amounts)),
        "channel": ["web"] * len(amounts),
        "category": ["retail"] * len(amounts),
        "amount": amounts,
    })


def test_a_text_amount_is_refused():
    with pytest.raises(SystemExit, match=r"holds text, not numbers \(first value '10.00'\)"):
        Mapping().validate_facts(_facts(["10.00", "20.00"]))


def test_a_blank_text_amount_is_not_text():
    # Whitespace is what a spreadsheet writes for an empty cell that kept its type.
    Mapping().validate_facts(_facts(["  ", ""]))


def test_decimal_amounts_pass():
    facts = _facts([Decimal("10.00"), Decimal("20.00")])
    assert facts["amount"].dtype == object
    Mapping().validate_facts(facts)


def test_an_empty_amount_column_passes():
    facts = _facts([None, None])
    assert facts["amount"].dtype == object
    Mapping().validate_facts(facts)
