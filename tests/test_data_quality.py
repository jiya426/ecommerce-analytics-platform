"""Unit tests for Silver data quality (quarantine) rules."""

from decimal import Decimal

import pytest
from pyspark.sql import functions as F

from ecommerce_analytics.transformations.silver import (
    QUARANTINE_RULES,
    failed_rules,
    standardize_events,
)


def _failed(df):
    return [
        sorted(r.failed)
        for r in standardize_events(df)
        .select(failed_rules(QUARANTINE_RULES).alias("failed"))
        .collect()
    ]


def test_valid_row_passes_all_rules(bronze_rows):
    assert _failed(bronze_rows()) == [[]]


@pytest.mark.parametrize(
    ("override", "expected_rule"),
    [
        ({"event_time": "2019-13-45 99:00:00 UTC"}, "valid_event_time"),
        ({"event_type": "refund"}, "valid_event_type"),
        ({"event_type": None}, "valid_event_type"),
        ({"product_id": None}, "valid_product_id"),
        ({"category_id": None}, "valid_category_id"),
        ({"user_id": None}, "valid_user_id"),
        ({"price": Decimal("-1.00")}, "valid_price"),
        ({"price": None}, "valid_price"),
        ({"_rescued_data": '{"price":"abc"}'}, "no_rescued_data"),
    ],
)
def test_each_rule_catches_its_defect(bronze_rows, override, expected_rule):
    assert _failed(bronze_rows(override)) == [[expected_rule]]


def test_zero_price_and_missing_session_are_not_quarantined(bronze_rows):
    df = bronze_rows({"price": Decimal("0.00")}, {"user_session": None})
    assert _failed(df) == [[], []]


def test_rules_are_null_safe_on_an_empty_row(bronze_rows):
    empty = {
        k: None
        for k in ("event_time", "event_type", "product_id", "category_id", "price", "user_id")
    }
    failed = _failed(bronze_rows(empty))[0]
    assert set(failed) == set(QUARANTINE_RULES) - {"no_rescued_data"}


def test_failed_rules_never_contains_nulls(bronze_rows):
    df = standardize_events(bronze_rows({"event_type": None, "price": None}))
    nulls = df.select(F.exists(failed_rules(QUARANTINE_RULES), lambda x: x.isNull())).first()[0]
    assert nulls is False
