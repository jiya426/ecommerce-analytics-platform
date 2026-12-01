"""Gold-layer dimensional model and business KPIs.

Star schema
-----------
* ``fact_events``: one row per deduplicated event (grain: event_id).
* ``dim_product``: Slowly Changing Dimension Type 2 on category and brand.
  Justified by profiling: 299 products changed category or brand during the
  two months. Price is a fact measure (47% of products change price), so it is
  not tracked in the dimension.
* ``dim_date``: one row per calendar day in the data window.
* ``customer_metrics``: one row per user; doubles as the customer dimension.

KPIs are defined in docs/kpi_definitions.md. Revenue counts only purchase events
with a price above zero (``is_revenue_eligible``); one purchase event equals one
unit because the source has no quantity or order id.
"""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

SYNTHETIC_EMAIL_DOMAIN = "example.invalid"

FACT_COLUMNS = (
    "event_id",
    "event_ts",
    "event_date",
    "date_key",
    "event_hour",
    "event_type",
    "product_id",
    "category_id",
    "user_id",
    "user_session",
    "price",
    "is_revenue_eligible",
    "is_zero_price",
    "source_file",
    "source_file_created_at",
    "bronze_ingestion_timestamp",
    "gold_processed_at",
)

PRODUCT_HISTORY_COLUMNS = ("product_id", "category_id", "category_code", "category_level1", "brand")
PRODUCT_TRACKED_COLUMNS = PRODUCT_HISTORY_COLUMNS[1:]


def date_key(column: Column) -> Column:
    """Integer date key in yyyyMMdd form, e.g. 20191001."""
    return F.date_format(column, "yyyyMMdd").cast("int")


def synthetic_email(user_id: Column) -> Column:
    """Clearly synthetic e-mail derived from the user id, for masking demos only.

    The source has no personal data; ``example.invalid`` is a reserved domain
    that can never belong to a real person.
    """
    return F.concat(F.lit("user_"), user_id.cast("string"), F.lit(f"@{SYNTHETIC_EMAIL_DOMAIN}"))


def _ratio(numerator: Column, denominator: Column, scale: int = 4) -> Column:
    """Rounded numerator / denominator; NULL when the denominator is zero."""
    return F.round(F.try_divide(numerator.cast("double"), denominator.cast("double")), scale)


def _count_event(event_type: str) -> Column:
    return F.count_if(F.col("event_type") == event_type)


def _revenue() -> Column:
    return F.coalesce(
        F.sum(F.when(F.col("is_revenue_eligible"), F.col("price"))),
        F.lit(0).cast("decimal(20,2)"),
    )


def to_fact_events(silver_events: DataFrame) -> DataFrame:
    """Add the Gold keys and load timestamp to validated Silver events."""
    return silver_events.withColumns(
        {
            "date_key": date_key(F.col("event_date")),
            "event_hour": F.date_trunc("hour", F.col("event_ts")),
            "gold_processed_at": F.current_timestamp(),
        }
    )


def dim_product(history: DataFrame) -> DataFrame:
    """Product dimension from the SCD Type 2 history (``__START_AT``/``__END_AT``)."""
    product_sk = F.sha2(
        F.concat_ws("|", F.col("product_id").cast("string"), F.col("__START_AT").cast("string")),
        256,
    )
    return history.select(
        product_sk.alias("product_sk"),
        *PRODUCT_HISTORY_COLUMNS,
        F.col("__START_AT").alias("effective_from"),
        F.col("__END_AT").alias("effective_to"),
        F.col("__END_AT").isNull().alias("is_current"),
        F.current_timestamp().alias("gold_refreshed_at"),
    )


def dim_date(fact: DataFrame) -> DataFrame:
    """One row per calendar day between the first and last event date."""
    bounds = fact.agg(F.min("event_date").alias("first_day"), F.max("event_date").alias("last_day"))
    days = bounds.select(F.explode(F.sequence("first_day", "last_day")).alias("date"))
    return days.select(
        date_key(F.col("date")).alias("date_key"),
        "date",
        F.year("date").alias("year"),
        F.quarter("date").alias("quarter"),
        F.month("date").alias("month"),
        F.date_format("date", "MMMM").alias("month_name"),
        F.dayofmonth("date").alias("day_of_month"),
        F.date_format("date", "EEEE").alias("day_name"),
        F.dayofweek("date").isin(1, 7).alias("is_weekend"),
        F.weekofyear("date").alias("week_of_year"),
    )


def customer_metrics(fact: DataFrame) -> DataFrame:
    """Customer journey per user: first visit, first cart, first purchase, totals."""
    is_purchase = F.col("event_type") == "purchase"
    metrics = fact.groupBy("user_id").agg(
        F.min("event_ts").alias("first_seen_ts"),
        F.max("event_ts").alias("last_seen_ts"),
        F.countDistinct("user_session").alias("sessions"),
        _count_event("view").alias("views"),
        _count_event("cart").alias("carts"),
        _count_event("purchase").alias("purchases"),
        F.count_if(F.col("is_revenue_eligible")).alias("revenue_purchases"),
        _revenue().alias("revenue"),
        F.min(F.when(F.col("event_type") == "cart", F.col("event_ts"))).alias("first_cart_ts"),
        F.min(F.when(is_purchase, F.col("event_ts"))).alias("first_purchase_ts"),
    )
    journey_stage = (
        F.when(F.col("purchases") > 0, F.lit("purchaser"))
        .when(F.col("carts") > 0, F.lit("cart_abandoner"))
        .otherwise(F.lit("browser"))
    )
    seconds_to_purchase = F.unix_timestamp("first_purchase_ts") - F.unix_timestamp("first_seen_ts")
    return metrics.withColumns(
        {
            "email": synthetic_email(F.col("user_id")),
            "journey_stage": journey_stage,
            "minutes_to_first_purchase": F.round(seconds_to_purchase / 60, 1),
            "avg_purchase_value": _ratio(F.col("revenue"), F.col("revenue_purchases"), 2),
            "active_days": F.datediff("last_seen_ts", "first_seen_ts") + 1,
            "gold_refreshed_at": F.current_timestamp(),
        }
    )


def product_performance(fact: DataFrame, products: DataFrame) -> DataFrame:
    """Revenue, conversion and demand-based inventory proxies per product."""
    is_purchase = F.col("event_type") == "purchase"
    observed = fact.agg(
        (F.datediff(F.max("event_date"), F.min("event_date")) + 1).alias("observed_days")
    )
    performance = fact.groupBy("product_id").agg(
        _count_event("view").alias("views"),
        _count_event("cart").alias("carts"),
        _count_event("purchase").alias("purchases"),
        F.count_if(F.col("is_revenue_eligible")).alias("revenue_purchases"),
        _revenue().alias("revenue"),
        F.countDistinct(F.when(is_purchase, F.col("user_id"))).alias("unique_buyers"),
        F.countDistinct("event_date").alias("active_days"),
        F.min("event_date").alias("first_event_date"),
        F.max("event_date").alias("last_event_date"),
    )
    current = products.where(F.col("is_current")).select(
        "product_id", "product_sk", "category_code", "category_level1", "brand"
    )
    views, carts, purchases = F.col("views"), F.col("carts"), F.col("purchases")
    abandoned_carts = F.greatest(carts - purchases, F.lit(0))
    return (
        performance.join(current, "product_id", "left")
        .crossJoin(observed)
        .withColumns(
            {
                "view_to_cart_rate": _ratio(carts, views),
                "cart_to_purchase_rate": _ratio(purchases, carts),
                "view_to_purchase_rate": _ratio(purchases, views),
                "cart_abandonment_rate_proxy": _ratio(abandoned_carts, carts),
                "sales_velocity_per_day": _ratio(purchases, F.col("observed_days")),
                "avg_selling_price": _ratio(F.col("revenue"), F.col("revenue_purchases"), 2),
                "gold_refreshed_at": F.current_timestamp(),
            }
        )
    )


def daily_kpis(fact: DataFrame) -> DataFrame:
    """Daily funnel, conversion and revenue KPIs."""
    is_purchase = F.col("event_type") == "purchase"
    session = F.col("user_session")
    daily = fact.groupBy("event_date", "date_key").agg(
        F.count(F.lit(1)).alias("events"),
        _count_event("view").alias("views"),
        _count_event("cart").alias("carts"),
        _count_event("purchase").alias("purchases"),
        F.count_if(F.col("is_revenue_eligible")).alias("revenue_purchases"),
        _revenue().alias("revenue"),
        F.countDistinct("user_id").alias("active_users"),
        F.countDistinct(F.when(is_purchase, F.col("user_id"))).alias("buyers"),
        F.countDistinct(session).alias("sessions"),
        F.countDistinct(F.when(F.col("event_type") == "cart", session)).alias("sessions_with_cart"),
        F.countDistinct(F.when(is_purchase, session)).alias("sessions_with_purchase"),
    )
    return daily.withColumns(
        {
            "session_conversion_rate": _ratio(F.col("sessions_with_purchase"), F.col("sessions")),
            "cart_session_conversion_rate": _ratio(
                F.col("sessions_with_purchase"), F.col("sessions_with_cart")
            ),
            "avg_purchase_value": _ratio(F.col("revenue"), F.col("revenue_purchases"), 2),
            "gold_refreshed_at": F.current_timestamp(),
        }
    )


def hourly_kpis(fact: DataFrame) -> DataFrame:
    """Hourly activity for near-real-time monitoring dashboards."""
    return fact.groupBy("event_hour").agg(
        F.count(F.lit(1)).alias("events"),
        _count_event("cart").alias("carts"),
        _count_event("purchase").alias("purchases"),
        _revenue().alias("revenue"),
        F.countDistinct("user_id").alias("active_users"),
        F.max("bronze_ingestion_timestamp").alias("latest_ingestion_timestamp"),
        F.max("gold_processed_at").alias("latest_gold_load_timestamp"),
    )


def data_freshness(fact: DataFrame, target_seconds: int = 300) -> DataFrame:
    """Latency from file arrival in the landing zone to availability in Gold.

    Only files that arrived through the incremental landing path
    (``/incoming/``) represent streaming arrivals; the historical backfill
    files were uploaded once and are reported for completeness.
    """
    per_file = fact.groupBy("source_file").agg(
        F.count(F.lit(1)).alias("rows"),
        F.min("source_file_created_at").alias("file_created_at"),
        F.max("bronze_ingestion_timestamp").alias("bronze_ingested_at"),
        F.max("gold_processed_at").alias("gold_loaded_at"),
    )
    to_bronze = F.unix_timestamp("bronze_ingested_at") - F.unix_timestamp("file_created_at")
    to_gold = F.unix_timestamp("gold_loaded_at") - F.unix_timestamp("file_created_at")
    return per_file.withColumns(
        {
            "is_streaming_arrival": F.col("source_file").contains("/incoming/"),
            "latency_to_bronze_seconds": to_bronze,
            "latency_to_gold_seconds": to_gold,
            "within_freshness_target": to_gold <= target_seconds,
        }
    )
