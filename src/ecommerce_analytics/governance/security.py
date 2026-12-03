"""Row-level security and column masking, defined as code.

Policy (who sees what in Gold)
------------------------------
* ``ecom_data_owners`` and ``ecom_automation`` (the CI/CD service principal):
  everything, unmasked. Pipelines and integration tests run as these identities,
  so reconciliation always works on real values.
* ``ecom_engineers``: all rows (needed for troubleshooting) but PII masked.
* Analyst groups: only the product category they are responsible for
  (``ANALYST_CATEGORY_ACCESS``); e-mail partially masked; user_id pseudonymised.
* Everyone else (for example business viewers): e-mail fully redacted,
  user_id pseudonymised. Business viewers have no grant on customer-level
  tables in the first place; the mask is defence in depth.

The functions live in ``<catalog>.governance`` and are attached to the Gold
tables in the pipeline definition (``row_filter=`` and ``MASK`` in ``schema=``),
so a pipeline refresh can never silently drop them.

The analyst-to-category mapping is kept in code on purpose: every change goes
through a pull request review and the deployment history, which is the audit
trail for who was given access to what.
"""

import re
from collections.abc import Mapping

from pyspark.sql import types as T

from ecommerce_analytics.ingestion.bronze import RESCUED_DATA_COLUMN, SOURCE_SCHEMA

GOVERNANCE_SCHEMA = "governance"

FULL_ACCESS_GROUPS = ("ecom_data_owners", "ecom_automation")
ALL_ROWS_GROUPS = (*FULL_ACCESS_GROUPS, "ecom_engineers")
ANALYST_CATEGORY_ACCESS = (
    ("ecom_analysts_electronics", "electronics"),
    ("ecom_analysts_appliances", "appliances"),
)
ANALYST_GROUPS = tuple(group for group, _ in ANALYST_CATEGORY_ACCESS)

ROW_FILTER_FUNCTION = "category_row_filter"
EMAIL_MASK_FUNCTION = "mask_email"
USER_ID_MASK_FUNCTION = "mask_user_id"
SALT_TABLE = "masking_config"

REDACTED = "***REDACTED***"
# Keeps the first two characters of the local part and the domain:
# user_535871217@example.invalid -> us***@example.invalid
EMAIL_PARTIAL_MASK_PATTERN = "^(.{2})[^@]*"
EMAIL_PARTIAL_MASK_REPLACEMENT = "$1***"

CATALOG_PATTERN = re.compile(r"ecommerce_analytics_(dev|staging|prod)")

# Shape of a Bronze row (source columns, rescued data, audit columns). Used to
# derive the exact Gold output schema without reading any data.
BRONZE_ROW_SCHEMA = T.StructType(
    SOURCE_SCHEMA.fields
    + [
        T.StructField(RESCUED_DATA_COLUMN, T.StringType(), True),
        T.StructField("source_file", T.StringType(), True),
        T.StructField("source_file_size", T.LongType(), True),
        T.StructField("created_at", T.TimestampType(), True),
        T.StructField("ingestion_timestamp", T.TimestampType(), True),
    ]
)


def validate_catalog(catalog: str) -> str:
    """Only the three platform catalogs are accepted (prevents SQL injection)."""
    if not CATALOG_PATTERN.fullmatch(catalog or ""):
        raise ValueError(f"Unexpected catalog: {catalog!r}")
    return catalog


def qualified(catalog: str, name: str) -> str:
    return f"{validate_catalog(catalog)}.{GOVERNANCE_SCHEMA}.{name}"


def _any_group(groups) -> str:
    return " OR ".join(f"is_account_group_member('{group}')" for group in groups)


def row_filter_clause(catalog: str, column: str = "category_level1") -> str:
    """Value for the pipeline ``row_filter=`` argument."""
    return f"ROW FILTER {qualified(catalog, ROW_FILTER_FUNCTION)} ON ({column})"


def customer_masks(catalog: str) -> dict:
    """Column -> mask function for customer-level Gold tables."""
    return {
        "user_id": qualified(catalog, USER_ID_MASK_FUNCTION),
        "email": qualified(catalog, EMAIL_MASK_FUNCTION),
    }


def schema_with_masks(schema: T.StructType, masks: Mapping[str, str]) -> str:
    """SQL DDL for a pipeline table schema with ``MASK`` clauses on the given columns.

    The schema is derived from the real transformation, so the declared types
    can never drift from what the pipeline produces.
    """
    unknown = set(masks) - set(schema.fieldNames())
    if unknown:
        raise ValueError(f"Mask columns not in schema: {sorted(unknown)}")
    columns = []
    for field in schema.fields:
        column = f"`{field.name}` {field.dataType.simpleString()}"
        if field.name in masks:
            column += f" MASK {masks[field.name]}"
        columns.append(column)
    return ", ".join(columns)


def row_filter_function_sql(catalog: str) -> str:
    analyst_rules = " OR ".join(
        f"(is_account_group_member('{group}') AND category_value = '{category}')"
        for group, category in ANALYST_CATEGORY_ACCESS
    )
    return f"""
CREATE OR REPLACE FUNCTION {qualified(catalog, ROW_FILTER_FUNCTION)}(category_value STRING)
RETURNS BOOLEAN
COMMENT 'Row filter: each analyst group sees only its category; owners/engineers see all.'
RETURN {_any_group(ALL_ROWS_GROUPS)} OR {analyst_rules}
""".strip()


def email_mask_function_sql(catalog: str) -> str:
    return f"""
CREATE OR REPLACE FUNCTION {qualified(catalog, EMAIL_MASK_FUNCTION)}(email STRING)
RETURNS STRING
COMMENT 'Column mask: full for owners/automation, partial for analysts, else redacted.'
RETURN CASE
  WHEN {_any_group(FULL_ACCESS_GROUPS)} THEN email
  WHEN {_any_group(ANALYST_GROUPS)}
    THEN regexp_replace(email, '{EMAIL_PARTIAL_MASK_PATTERN}', '{EMAIL_PARTIAL_MASK_REPLACEMENT}')
  ELSE '{REDACTED}'
END
""".strip()


def user_id_mask_function_sql(catalog: str) -> str:
    salt = f"(SELECT max(pseudonym_salt) FROM {qualified(catalog, SALT_TABLE)})"
    return f"""
CREATE OR REPLACE FUNCTION {qualified(catalog, USER_ID_MASK_FUNCTION)}(user_id BIGINT)
RETURNS BIGINT
COMMENT 'Column mask: real id for owners/automation, else a stable salted pseudonym.'
RETURN CASE
  WHEN {_any_group(FULL_ACCESS_GROUPS)} THEN user_id
  ELSE xxhash64(concat({salt}, CAST(user_id AS STRING)))
END
""".strip()


def governance_statements(catalog: str) -> list:
    """Idempotent SQL that creates the salt table and the security functions."""
    salt_table = qualified(catalog, SALT_TABLE)
    return [
        f"""
CREATE TABLE IF NOT EXISTS {salt_table} (pseudonym_salt STRING NOT NULL)
COMMENT 'Secret salt for user_id pseudonymisation. Never granted to analysts or viewers.'
""".strip(),
        f"""
INSERT INTO {salt_table}
SELECT uuid() WHERE NOT EXISTS (SELECT 1 FROM {salt_table})
""".strip(),
        row_filter_function_sql(catalog),
        email_mask_function_sql(catalog),
        user_id_mask_function_sql(catalog),
    ]


# ---------------------------------------------------------------- table grants (access as code)
# Grants on pipeline-managed tables are lost when the pipeline rebuilds a table (for example
# after a schema change), and in a brand-new environment the tables do not exist until the
# first pipeline run. The orchestration job therefore re-applies them after every refresh
# (task apply_access_grants) in staging and prod. Catalog and schema privileges (USE CATALOG,
# USE SCHEMA) are granted once in setup/security_policies.sql and are not affected.
GOLD_SCHEMA = "gold_layer"
ANALYST_TABLES = (
    "product_performance",
    "customer_metrics",
    "dim_product",
    "dim_date",
    "agg_daily_kpis",
    "agg_hourly_kpis",
)
VIEWER_GROUP = "ecom_business_viewers"
VIEWER_TABLES = ("agg_daily_kpis", "agg_hourly_kpis")


def table_grants() -> list:
    """(table, group) pairs that must hold SELECT in staging and prod."""
    grants = [(table, group) for group in ANALYST_GROUPS for table in ANALYST_TABLES]
    grants += [(table, VIEWER_GROUP) for table in VIEWER_TABLES]
    return grants


def grant_statements(catalog: str) -> list:
    catalog = validate_catalog(catalog)
    return [
        f"GRANT SELECT ON TABLE {catalog}.{GOLD_SCHEMA}.{table} TO `{group}`"
        for table, group in table_grants()
    ]


def grants_apply_to(catalog: str) -> bool:
    """Analysts and viewers have no access to dev, so grants are only applied elsewhere."""
    return not validate_catalog(catalog).endswith("_dev")
