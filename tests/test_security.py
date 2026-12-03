"""Unit tests for the row filter and column mask definitions (governance as code)."""

import re

import pytest

from ecommerce_analytics.aggregations import gold
from ecommerce_analytics.governance import security
from ecommerce_analytics.transformations.silver import standardize_events

CATALOG = "ecommerce_analytics_staging"


@pytest.mark.parametrize(
    "bad", ["", "main", "ecommerce_analytics_dev; DROP TABLE x", "ecommerce_analytics_test"]
)
def test_validate_catalog_rejects_unknown_names(bad):
    with pytest.raises(ValueError):
        security.validate_catalog(bad)


def test_row_filter_clause_targets_category():
    assert security.row_filter_clause(CATALOG) == (
        "ROW FILTER ecommerce_analytics_staging.governance.category_row_filter ON (category_level1)"
    )


def test_row_filter_gives_each_analyst_group_only_its_category():
    sql = security.row_filter_function_sql(CATALOG)
    for group, category in security.ANALYST_CATEGORY_ACCESS:
        assert f"(is_account_group_member('{group}') AND category_value = '{category}')" in sql
    for group in security.ALL_ROWS_GROUPS:
        assert f"is_account_group_member('{group}')" in sql
    assert "ecom_business_viewers" not in sql


def test_email_mask_levels():
    sql = security.email_mask_function_sql(CATALOG)
    full, partial = sql.index("THEN email"), sql.index("regexp_replace")
    assert full < partial < sql.index(security.REDACTED)
    for group in security.FULL_ACCESS_GROUPS:
        assert f"is_account_group_member('{group}')" in sql


def test_user_id_mask_is_salted_and_keeps_type():
    sql = security.user_id_mask_function_sql(CATALOG)
    assert "RETURNS BIGINT" in sql
    assert "xxhash64(concat((SELECT max(pseudonym_salt)" in sql
    assert f"{CATALOG}.governance.masking_config" in sql


def test_email_partial_mask_expression(spark):
    masked = spark.sql(
        "SELECT regexp_replace('user_535871217@example.invalid', "
        f"'{security.EMAIL_PARTIAL_MASK_PATTERN}', '{security.EMAIL_PARTIAL_MASK_REPLACEMENT}')"
    ).first()[0]
    assert masked == "us***@example.invalid"


def test_customer_metrics_schema_with_masks_matches_transformation(spark, bronze_rows):
    empty_bronze = spark.createDataFrame([], security.BRONZE_ROW_SCHEMA)
    empty = gold.customer_metrics(gold.to_fact_events(standardize_events(empty_bronze)))
    real = gold.customer_metrics(gold.to_fact_events(standardize_events(bronze_rows())))
    assert empty.schema.simpleString() == real.schema.simpleString()

    ddl = security.schema_with_masks(empty.schema, security.customer_masks(CATALOG))
    columns = re.findall(r"`([^`]+)`", ddl)
    assert columns == empty.columns
    assert "`user_id` bigint MASK ecommerce_analytics_staging.governance.mask_user_id" in ddl
    assert "`email` string MASK ecommerce_analytics_staging.governance.mask_email" in ddl
    assert ddl.count(" MASK ") == 2


def test_schema_with_masks_rejects_unknown_column(spark):
    schema = spark.createDataFrame([(1,)], "user_id bigint").schema
    with pytest.raises(ValueError):
        security.schema_with_masks(schema, {"email": "x.y.z"})


def test_governance_statements_are_idempotent():
    statements = security.governance_statements(CATALOG)
    assert statements[0].startswith("CREATE TABLE IF NOT EXISTS")
    assert "WHERE NOT EXISTS" in statements[1]
    assert all(s.startswith("CREATE OR REPLACE FUNCTION") for s in statements[2:])


def test_table_grants_cover_analysts_and_viewers():
    grants = security.table_grants()
    for group in security.ANALYST_GROUPS:
        assert {t for t, g in grants if g == group} == set(security.ANALYST_TABLES)
    assert {t for t, g in grants if g == security.VIEWER_GROUP} == {
        "agg_daily_kpis",
        "agg_hourly_kpis",
    }
    assert ("fact_events", "ecom_analysts_electronics") not in grants


def test_grant_statements_are_select_only_and_skip_dev():
    statements = security.grant_statements("ecommerce_analytics_prod")
    assert all(
        s.startswith("GRANT SELECT ON TABLE ecommerce_analytics_prod.gold_layer.")
        for s in statements
    )
    assert len(statements) == len(security.table_grants())
    assert not security.grants_apply_to("ecommerce_analytics_dev")
    assert security.grants_apply_to("ecommerce_analytics_staging")
