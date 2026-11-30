"""Silver-layer cleaning, standardization, validation and deduplication.

Every rule below comes from the dataset profiling report (docs/dataset_profile.md):

* Missing ``category_code`` (32%) and ``brand`` (14%) are properties of the
  catalogue, not errors: they become ``'unknown'`` with an explicit flag (D4).
* Zero-price events are valid but are not revenue (D5).
* A missing ``user_session`` keeps the event (D6).
* Hard rules send a row to quarantine instead of Silver (D7).
* Duplicates are removed on the event key (D3) through a deterministic
  ``event_id`` hash, used as the upsert key.
"""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

UNKNOWN = "unknown"
VALID_EVENT_TYPES = ("view", "cart", "remove_from_cart", "purchase")
EVENT_KEY_COLUMNS = ("event_time", "event_type", "product_id", "user_id", "user_session")
NULL_KEY_MARKER = "<null>"
SOURCE_TIMESTAMP_FORMAT = "yyyy-MM-dd HH:mm:ss"

_EVENT_TYPE_LIST = ", ".join(f"'{event_type}'" for event_type in VALID_EVENT_TYPES)

# Rows failing any of these rules are quarantined. Every rule is null-safe:
# it evaluates to TRUE or FALSE, never NULL.
QUARANTINE_RULES = {
    "valid_event_time": "event_ts IS NOT NULL",
    "valid_event_type": f"event_type IS NOT NULL AND event_type IN ({_EVENT_TYPE_LIST})",
    "valid_product_id": "product_id IS NOT NULL",
    "valid_category_id": "category_id IS NOT NULL",
    "valid_user_id": "user_id IS NOT NULL",
    "valid_price": "price IS NOT NULL AND price >= 0",
    "no_rescued_data": "_rescued_data IS NULL",
}

# Monitored but not blocking: the row stays in Silver.
WARNING_RULES = {
    "has_user_session": "user_session IS NOT NULL",
    "positive_price": "price > 0",
}

SILVER_COLUMNS = (
    "event_id",
    "event_ts",
    "event_date",
    "event_type",
    "product_id",
    "category_id",
    "category_code",
    "category_level1",
    "brand",
    "price",
    "user_id",
    "user_session",
    "is_category_known",
    "is_brand_known",
    "is_zero_price",
    "is_revenue_eligible",
    "source_file",
    "source_file_created_at",
    "bronze_ingestion_timestamp",
    "silver_processed_at",
)


def parse_event_time(column: Column) -> Column:
    """Parse ``'2019-10-01 00:00:00 UTC'`` into a timestamp; NULL if unparseable."""
    without_zone = F.regexp_replace(column, r" UTC$", "")
    return F.try_to_timestamp(without_zone, F.lit(SOURCE_TIMESTAMP_FORMAT))


def event_id(*key_columns: str) -> Column:
    """Deterministic SHA-256 business key of one event.

    NULL key parts are replaced by a marker so that rows with a missing
    ``user_session`` still deduplicate correctly.
    """
    parts = [F.coalesce(F.col(c).cast("string"), F.lit(NULL_KEY_MARKER)) for c in key_columns]
    return F.sha2(F.concat_ws("||", *parts), 256)


def standardize_events(bronze: DataFrame) -> DataFrame:
    """Typed, standardized events with quality flags and lineage columns.

    Keeps the Bronze columns needed for validation (``_rescued_data``) so the
    quarantine rules can be evaluated on the result.
    """
    category_code = F.nullif(F.trim(F.col("category_code")), F.lit(""))
    brand = F.nullif(F.lower(F.trim(F.col("brand"))), F.lit(""))
    event_type = F.lower(F.trim(F.col("event_type")))
    event_ts = parse_event_time(F.col("event_time"))

    return bronze.withColumns(
        {
            "event_id": event_id(*EVENT_KEY_COLUMNS),
            "event_ts": event_ts,
            "event_date": F.to_date(event_ts),
            "event_type": event_type,
            "category_code": F.coalesce(category_code, F.lit(UNKNOWN)),
            "category_level1": F.coalesce(
                F.split(category_code, r"\.").getItem(0), F.lit(UNKNOWN)
            ),
            "is_category_known": category_code.isNotNull(),
            "brand": F.coalesce(brand, F.lit(UNKNOWN)),
            "is_brand_known": brand.isNotNull(),
            "is_zero_price": F.coalesce(F.col("price") == 0, F.lit(False)),
            "is_revenue_eligible": F.coalesce(
                (event_type == "purchase") & (F.col("price") > 0), F.lit(False)
            ),
            "source_file_created_at": F.col("created_at"),
            "bronze_ingestion_timestamp": F.col("ingestion_timestamp"),
            "silver_processed_at": F.current_timestamp(),
        }
    )


def failed_rules(rules: dict) -> Column:
    """Array with the names of the rules a row fails (empty if it passes all)."""
    checks = [
        F.when(~F.coalesce(F.expr(condition), F.lit(False)), F.lit(name))
        for name, condition in rules.items()
    ]
    return F.filter(F.array(*checks), lambda name: name.isNotNull())


def silver_sequence() -> Column:
    """Ordering used to pick one row per ``event_id``: the latest ingestion wins.

    Further fields make the choice deterministic for the few duplicate groups
    whose other attributes differ (profiling: 5 groups, 11 rows).
    """
    return F.struct(
        "bronze_ingestion_timestamp", "source_file", "price", "category_id", "brand"
    )
