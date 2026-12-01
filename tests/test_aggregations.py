"""Unit tests for the Gold dimensional model and KPIs."""

from datetime import date, datetime
from decimal import Decimal

import pytest
from pyspark.sql import functions as F

from ecommerce_analytics.aggregations import gold
from ecommerce_analytics.transformations.silver import standardize_events


@pytest.fixture
def fact(bronze_rows):
    """Gold fact rows built through the real Silver standardization."""

    def _build(*events):
        return gold.to_fact_events(standardize_events(bronze_rows(*events)))

    return _build


def _event(ts, event_type, user_id=1, session="s1", product_id=100, price="10.00"):
    return {
        "event_time": f"{ts} UTC",
        "event_type": event_type,
        "user_id": user_id,
        "user_session": session,
        "product_id": product_id,
        "price": Decimal(price),
    }


def test_fact_keys(fact):
    row = fact(_event("2019-10-01 13:45:10", "view")).first()
    assert row.date_key == 20191001
    assert row.event_hour == datetime(2019, 10, 1, 13, 0, 0)
    assert set(gold.FACT_COLUMNS) <= set(fact(_event("2019-10-01 13:45:10", "view")).columns)


def test_customer_journey_stages_and_revenue(fact):
    events = fact(
        _event("2019-10-01 10:00:00", "view", user_id=1),
        _event("2019-10-01 10:10:00", "cart", user_id=1),
        _event("2019-10-01 10:30:00", "purchase", user_id=1, price="10.00"),
        _event("2019-10-01 11:00:00", "view", user_id=2, session="s2"),
        _event("2019-10-01 12:00:00", "cart", user_id=3, session="s3"),
    )
    rows = {r.user_id: r for r in gold.customer_metrics(events).collect()}

    assert rows[1].journey_stage == "purchaser"
    assert rows[1].revenue == Decimal("10.00")
    assert rows[1].minutes_to_first_purchase == 30.0
    assert rows[1].avg_purchase_value == 10.0
    assert rows[1].first_cart_ts == datetime(2019, 10, 1, 10, 10, 0)
    assert rows[1].email == "user_1@example.invalid"
    assert rows[2].journey_stage == "browser"
    assert rows[2].minutes_to_first_purchase is None
    assert rows[3].journey_stage == "cart_abandoner"


def test_zero_price_purchase_is_not_revenue(fact):
    events = fact(_event("2019-10-01 10:00:00", "purchase", price="0.00"))
    row = gold.customer_metrics(events).first()
    assert row.purchases == 1
    assert row.revenue_purchases == 0
    assert row.revenue == Decimal("0.00")
    assert row.avg_purchase_value is None


def _products(spark):
    history = spark.createDataFrame(
        [
            (100, 1, "electronics.smartphone", "electronics", "apple", datetime(2019, 10, 1), None),
            (200, 2, "unknown", "unknown", "acme", datetime(2019, 10, 1), datetime(2019, 10, 15)),
            (200, 3, "kids.toys", "kids", "acme", datetime(2019, 10, 15), None),
        ],
        "product_id long, category_id long, category_code string, category_level1 string, "
        "brand string, __START_AT timestamp, __END_AT timestamp",
    )
    return gold.dim_product(history)


def test_dim_product_current_flag_and_surrogate_key(spark):
    rows = _products(spark).orderBy("product_id", "effective_from").collect()
    assert [r.is_current for r in rows] == [True, False, True]
    assert len({r.product_sk for r in rows}) == 3
    again = _products(spark).orderBy("product_id", "effective_from").collect()
    assert [r.product_sk for r in rows] == [r.product_sk for r in again]


def test_product_performance_rates_and_inventory_proxies(spark, fact):
    events = fact(
        _event("2019-10-01 10:00:00", "view"),
        _event("2019-10-01 10:01:00", "view"),
        _event("2019-10-01 10:02:00", "view"),
        _event("2019-10-02 10:03:00", "view"),
        _event("2019-10-02 10:04:00", "cart"),
        _event("2019-10-02 10:05:00", "cart"),
        _event("2019-10-02 10:06:00", "purchase", price="10.00"),
    )
    row = gold.product_performance(events, _products(spark)).first()
    assert (row.views, row.carts, row.purchases) == (4, 2, 1)
    assert row.revenue == Decimal("10.00")
    assert row.view_to_cart_rate == 0.5
    assert row.cart_to_purchase_rate == 0.5
    assert row.cart_abandonment_rate_proxy == 0.5
    assert row.observed_days == 2
    assert row.sales_velocity_per_day == 0.5
    assert row.category_level1 == "electronics"


def test_daily_kpis_session_conversion(fact):
    events = fact(
        _event("2019-10-01 10:00:00", "view", session="a"),
        _event("2019-10-01 10:05:00", "purchase", session="a", price="20.00"),
        _event("2019-10-01 11:00:00", "view", user_id=2, session="b"),
    )
    row = gold.daily_kpis(events).first()
    assert row.sessions == 2
    assert row.sessions_with_purchase == 1
    assert row.session_conversion_rate == 0.5
    assert row.active_users == 2
    assert row.buyers == 1
    assert row.revenue == Decimal("20.00")


def test_dim_date_is_continuous(fact):
    events = fact(_event("2019-10-01 10:00:00", "view"), _event("2019-10-03 10:00:00", "view"))
    rows = gold.dim_date(events).orderBy("date").collect()
    assert [r.date for r in rows] == [date(2019, 10, 1), date(2019, 10, 2), date(2019, 10, 3)]
    assert rows[0].date_key == 20191001
    assert rows[0].day_name == "Tuesday"
    assert rows[0].is_weekend is False


def test_data_freshness_latency(fact):
    events = fact(_event("2019-11-30 01:00:00", "view")).withColumns(
        {
            "source_file": F.lit("/Volumes/c/s/landing_zone/incoming/events_hour01_000.csv"),
            "source_file_created_at": F.lit(datetime(2026, 12, 1, 10, 0, 0)),
            "bronze_ingestion_timestamp": F.lit(datetime(2026, 12, 1, 10, 1, 0)),
            "gold_processed_at": F.lit(datetime(2026, 12, 1, 10, 3, 30)),
        }
    )
    row = gold.data_freshness(events).first()
    assert row.is_streaming_arrival is True
    assert row.latency_to_bronze_seconds == 60
    assert row.latency_to_gold_seconds == 210
    assert row.within_freshness_target is True
