"""Unit tests for the declared Gold schemas (primary keys, NOT NULL, masks)."""

import pytest

from ecommerce_analytics.aggregations import gold, star_schema
from ecommerce_analytics.governance import security
from ecommerce_analytics.transformations.silver import standardize_events


@pytest.fixture
def empty_fact(spark):
    empty_bronze = spark.createDataFrame([], security.BRONZE_ROW_SCHEMA)
    return gold.to_fact_events(standardize_events(empty_bronze))


def test_every_primary_key_table_is_known():
    assert set(star_schema.PRIMARY_KEYS) == {
        "dim_date",
        "dim_product",
        "customer_metrics",
        "product_performance",
        "agg_daily_kpis",
    }


def test_dim_date_ddl_has_not_null_key_and_primary_key(empty_fact):
    ddl = star_schema.table_ddl(gold.dim_date(empty_fact).schema, "dim_date")
    assert "`date_key` int NOT NULL" in ddl
    assert ddl.endswith("CONSTRAINT dim_date_pk PRIMARY KEY (`date_key`)")


def test_customer_metrics_ddl_combines_key_and_masks(empty_fact):
    masks = security.customer_masks("ecommerce_analytics_dev")
    ddl = star_schema.table_ddl(
        gold.customer_metrics(empty_fact).schema, "customer_metrics", masks=masks
    )
    assert "`user_id` bigint NOT NULL MASK ecommerce_analytics_dev.governance.mask_user_id" in ddl
    assert "`email` string MASK ecommerce_analytics_dev.governance.mask_email" in ddl
    assert "CONSTRAINT customer_metrics_pk PRIMARY KEY (`user_id`)" in ddl


def test_daily_kpis_declares_foreign_key_to_dim_date(empty_fact):
    ddl = star_schema.table_ddl(
        gold.daily_kpis(empty_fact).schema, "agg_daily_kpis", catalog="ecommerce_analytics_dev"
    )
    assert (
        "CONSTRAINT agg_daily_kpis_date_key_fk FOREIGN KEY (`date_key`) "
        "REFERENCES ecommerce_analytics_dev.gold_layer.dim_date (`date_key`)"
    ) in ddl
    assert ddl.index("PRIMARY KEY") < ddl.index("FOREIGN KEY")


def test_foreign_keys_require_catalog(empty_fact):
    with pytest.raises(ValueError):
        star_schema.table_ddl(gold.daily_kpis(empty_fact).schema, "agg_daily_kpis")


def test_ddl_keeps_every_column_of_the_transformation(empty_fact):
    schema = gold.daily_kpis(empty_fact).schema
    ddl = star_schema.table_ddl(schema, "agg_daily_kpis", catalog="ecommerce_analytics_dev")
    for name in schema.fieldNames():
        assert f"`{name}` " in ddl


def test_ddl_rejects_unknown_key_or_mask(spark):
    schema = spark.createDataFrame([(1,)], "other bigint").schema
    with pytest.raises(ValueError):
        star_schema.table_ddl(schema, "dim_date")
