"""Unit tests for Bronze helpers and Silver standardization."""

from datetime import date, datetime
from decimal import Decimal

from ecommerce_analytics.ingestion.bronze import before_holdout, schema_hints
from ecommerce_analytics.transformations.silver import UNKNOWN, standardize_events


def test_schema_hints_pin_profiled_types():
    hints = schema_hints()
    assert "category_id bigint" in hints
    assert "price decimal(10,2)" in hints
    assert "event_time string" in hints


def test_event_time_parsed_as_utc(bronze_rows):
    row = standardize_events(bronze_rows()).first()
    assert row.event_ts == datetime(2019, 10, 1, 0, 0, 4)
    assert row.event_date == date(2019, 10, 1)


def test_unparseable_event_time_becomes_null(bronze_rows):
    row = standardize_events(bronze_rows({"event_time": "not a time"})).first()
    assert row.event_ts is None


def test_event_type_is_normalized(bronze_rows):
    row = standardize_events(bronze_rows({"event_type": "  PURCHASE "})).first()
    assert row.event_type == "purchase"


def test_missing_category_and_brand_become_unknown_with_flags(bronze_rows):
    row = standardize_events(bronze_rows({"category_code": None, "brand": "  "})).first()
    assert row.category_code == UNKNOWN
    assert row.category_level1 == UNKNOWN
    assert row.brand == UNKNOWN
    assert row.is_category_known is False
    assert row.is_brand_known is False


def test_known_category_keeps_value_and_level1(bronze_rows):
    row = standardize_events(bronze_rows()).first()
    assert row.category_code == "electronics.smartphone"
    assert row.category_level1 == "electronics"
    assert row.is_category_known is True


def test_revenue_eligibility(bronze_rows):
    rows = standardize_events(
        bronze_rows(
            {"event_type": "purchase", "price": Decimal("10.00")},
            {"event_type": "purchase", "price": Decimal("0.00")},
            {"event_type": "view", "price": Decimal("10.00")},
        )
    ).collect()
    assert [r.is_revenue_eligible for r in rows] == [True, False, False]
    assert [r.is_zero_price for r in rows] == [False, True, False]


def test_event_id_identical_for_duplicates_and_distinct_otherwise(bronze_rows):
    rows = standardize_events(
        bronze_rows({}, {}, {"user_id": 1}, {"user_session": None}, {"user_session": None})
    ).collect()
    ids = [r.event_id for r in rows]
    assert ids[0] == ids[1]
    assert ids[3] == ids[4]
    assert len({ids[0], ids[2], ids[3]}) == 3


def test_before_holdout_keeps_earlier_and_null_event_time(bronze_rows):
    df = bronze_rows(
        {"event_time": "2019-11-29 23:59:59 UTC"},
        {"event_time": "2019-11-30 00:00:00 UTC"},
        {"event_time": None},
    )
    kept = [r.event_time for r in before_holdout(df, "2019-11-30 00:00:00").collect()]
    assert kept == ["2019-11-29 23:59:59 UTC", None]
