"""Shared pytest fixtures: a local SparkSession and Bronze-shaped test rows."""

from datetime import datetime
from decimal import Decimal

import pytest
from pyspark.sql import SparkSession
from pyspark.sql import types as T

from ecommerce_analytics.ingestion.bronze import SOURCE_SCHEMA

BRONZE_TEST_SCHEMA = T.StructType(
    SOURCE_SCHEMA.fields
    + [
        T.StructField("_rescued_data", T.StringType(), True),
        T.StructField("source_file", T.StringType(), True),
        T.StructField("created_at", T.TimestampType(), True),
        T.StructField("ingestion_timestamp", T.TimestampType(), True),
    ]
)

VALID_ROW = {
    "event_time": "2019-10-01 00:00:04 UTC",
    "event_type": "purchase",
    "product_id": 1004237,
    "category_id": 2053013555631882655,
    "category_code": "electronics.smartphone",
    "brand": "apple",
    "price": Decimal("1081.98"),
    "user_id": 535871217,
    "user_session": "c6bd7419-2748-4c56-95b4-8cec9ff8b80d",
    "_rescued_data": None,
    "source_file": "abfss://landing@example/2019-Oct.csv",
    "created_at": datetime(2026, 11, 28, 22, 35, 10),
    "ingestion_timestamp": datetime(2026, 11, 30, 5, 14, 26),
}


@pytest.fixture(scope="session")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("ecommerce-analytics-unit-tests")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture
def bronze_rows(spark):
    """Build a Bronze-shaped DataFrame from overrides of VALID_ROW."""

    def _build(*overrides):
        rows = [{**VALID_ROW, **override} for override in (overrides or ({},))]
        return spark.createDataFrame(
            [tuple(row[f.name] for f in BRONZE_TEST_SCHEMA.fields) for row in rows],
            BRONZE_TEST_SCHEMA,
        )

    return _build
