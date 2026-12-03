# Data model

Generated from Unity Catalog `information_schema` (staging, 2 Dec 2026). Diagram: `images/data_model_gold_er.png`.

## Modelling choices

* **Star schema in Gold**: `fact_events` (one row per event) with `dim_date` and `dim_product`; customer and product marts and daily/hourly aggregates for fast BI queries.
* **SCD Type 2 for products**: category and brand change over time (299 products); `dim_product` keeps every version with a surrogate key `product_sk = sha2(product_id | __START_AT)` and validity `effective_from` / `effective_to` / `is_current`. Facts join on `product_id` with `event_ts` inside the validity window.
* **Keys**: declared PRIMARY KEY (+ NOT NULL) on `dim_date`, `dim_product`, `customer_metrics`, `product_performance`, `agg_daily_kpis`; declared FOREIGN KEY `agg_daily_kpis.date_key → dim_date.date_key`; fact relationships are logical and enforced by integration tests IT-14, IT-16, IT-24. Unity Catalog constraints are informational (no RELY).
* **Audit columns** are carried from Bronze to Gold so every Gold row can be traced to its source file and load times.
* **Security**: `customer_metrics.user_id` and `email` are masked; `product_performance` has a row filter on `category_level1`.

## Tables

### `bronze_layer.events_raw`

Grain: 1 row per source row as delivered (append-only)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_time` | string | yes |  |
| 2 | `event_type` | string | yes |  |
| 3 | `product_id` | bigint | yes |  |
| 4 | `category_id` | bigint | yes |  |
| 5 | `category_code` | string | yes |  |
| 6 | `brand` | string | yes |  |
| 7 | `price` | decimal(10,2) | yes |  |
| 8 | `user_id` | bigint | yes |  |
| 9 | `user_session` | string | yes |  |
| 10 | `promo_code` | string | yes |  |
| 11 | `_rescued_data` | string | yes |  |
| 12 | `source_file` | string | yes | audit |
| 13 | `source_file_size` | bigint | yes | audit |
| 14 | `created_at` | timestamp | yes | audit |
| 15 | `ingestion_timestamp` | timestamp | yes | audit |

### `silver_layer.events_cleaned`

Grain: 1 row per unique event (event_id)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_id` | string | yes | key (AUTO CDC SCD1) |
| 2 | `event_ts` | timestamp | yes |  |
| 3 | `event_date` | date | yes |  |
| 4 | `event_type` | string | yes |  |
| 5 | `product_id` | bigint | yes |  |
| 6 | `category_id` | bigint | yes |  |
| 7 | `category_code` | string | yes |  |
| 8 | `category_level1` | string | yes |  |
| 9 | `brand` | string | yes |  |
| 10 | `price` | decimal(10,2) | yes |  |
| 11 | `user_id` | bigint | yes |  |
| 12 | `user_session` | string | yes |  |
| 13 | `is_category_known` | boolean | yes |  |
| 14 | `is_brand_known` | boolean | yes |  |
| 15 | `is_zero_price` | boolean | yes |  |
| 16 | `is_revenue_eligible` | boolean | yes |  |
| 17 | `source_file` | string | yes | audit |
| 18 | `source_file_created_at` | timestamp | yes | audit |
| 19 | `bronze_ingestion_timestamp` | timestamp | yes | audit |
| 20 | `silver_processed_at` | timestamp | yes | audit |

### `silver_layer.events_quarantine`

Grain: 1 row per rejected source row

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_time` | string | yes |  |
| 2 | `event_type` | string | yes |  |
| 3 | `product_id` | bigint | yes |  |
| 4 | `category_id` | bigint | yes |  |
| 5 | `category_code` | string | yes |  |
| 6 | `brand` | string | yes |  |
| 7 | `price` | decimal(10,2) | yes |  |
| 8 | `user_id` | bigint | yes |  |
| 9 | `user_session` | string | yes |  |
| 10 | `_rescued_data` | string | yes |  |
| 11 | `source_file` | string | yes | audit |
| 12 | `source_file_size` | bigint | yes | audit |
| 13 | `created_at` | timestamp | yes | audit |
| 14 | `ingestion_timestamp` | timestamp | yes | audit |
| 15 | `promo_code` | string | yes |  |
| 16 | `event_id` | string | yes |  |
| 17 | `event_ts` | timestamp | yes |  |
| 18 | `event_date` | date | yes |  |
| 19 | `category_level1` | string | yes |  |
| 20 | `is_category_known` | boolean | yes |  |
| 21 | `is_brand_known` | boolean | yes |  |
| 22 | `is_zero_price` | boolean | yes |  |
| 23 | `is_revenue_eligible` | boolean | yes |  |
| 24 | `source_file_created_at` | timestamp | yes | audit |
| 25 | `bronze_ingestion_timestamp` | timestamp | yes | audit |
| 26 | `silver_processed_at` | timestamp | yes | audit |
| 27 | `dq_failed_rules` | array<string> | yes | failed rule names |
| 28 | `quarantined_at` | timestamp | yes | audit |

### `gold_layer.agg_daily_kpis`

Grain: 1 row per day

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_date` | date | yes |  |
| 2 | `date_key` | int | no | PK, FK → dim_date (declared) |
| 3 | `events` | bigint | yes |  |
| 4 | `views` | bigint | yes |  |
| 5 | `carts` | bigint | yes |  |
| 6 | `purchases` | bigint | yes |  |
| 7 | `revenue_purchases` | bigint | yes |  |
| 8 | `revenue` | decimal(20,2) | yes |  |
| 9 | `active_users` | bigint | yes |  |
| 10 | `buyers` | bigint | yes |  |
| 11 | `sessions` | bigint | yes |  |
| 12 | `sessions_with_cart` | bigint | yes |  |
| 13 | `sessions_with_purchase` | bigint | yes |  |
| 14 | `session_conversion_rate` | double | yes |  |
| 15 | `cart_session_conversion_rate` | double | yes |  |
| 16 | `avg_purchase_value` | double | yes |  |
| 17 | `gold_refreshed_at` | timestamp | yes | audit |

### `gold_layer.agg_hourly_kpis`

Grain: 1 row per hour

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_hour` | timestamp | yes |  |
| 2 | `events` | bigint | yes |  |
| 3 | `carts` | bigint | yes |  |
| 4 | `purchases` | bigint | yes |  |
| 5 | `revenue` | decimal(20,2) | yes |  |
| 6 | `active_users` | bigint | yes |  |
| 7 | `latest_ingestion_timestamp` | timestamp | yes | audit |
| 8 | `latest_gold_load_timestamp` | timestamp | yes | audit |

### `gold_layer.customer_metrics`

Grain: 1 row per customer (user_id)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `user_id` | bigint | no | PK, masked |
| 2 | `first_seen_ts` | timestamp | yes |  |
| 3 | `last_seen_ts` | timestamp | yes |  |
| 4 | `sessions` | bigint | yes |  |
| 5 | `views` | bigint | yes |  |
| 6 | `carts` | bigint | yes |  |
| 7 | `purchases` | bigint | yes |  |
| 8 | `revenue_purchases` | bigint | yes |  |
| 9 | `revenue` | decimal(20,2) | yes |  |
| 10 | `first_cart_ts` | timestamp | yes |  |
| 11 | `first_purchase_ts` | timestamp | yes |  |
| 12 | `email` | string | yes | masked (synthetic) |
| 13 | `journey_stage` | string | yes |  |
| 14 | `minutes_to_first_purchase` | double | yes |  |
| 15 | `avg_purchase_value` | double | yes |  |
| 16 | `active_days` | int | yes |  |
| 17 | `gold_refreshed_at` | timestamp | yes | audit |

### `gold_layer.data_freshness`

Grain: 1 row per source file

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `source_file` | string | yes | audit |
| 2 | `rows` | bigint | yes |  |
| 3 | `file_created_at` | timestamp | yes | audit |
| 4 | `bronze_ingested_at` | timestamp | yes | audit |
| 5 | `gold_loaded_at` | timestamp | yes | audit |
| 6 | `is_streaming_arrival` | boolean | yes |  |
| 7 | `latency_to_bronze_seconds` | bigint | yes |  |
| 8 | `latency_to_gold_seconds` | bigint | yes |  |
| 9 | `within_freshness_target` | boolean | yes |  |

### `gold_layer.dim_date`

Grain: 1 row per day

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `date_key` | int | no | PK |
| 2 | `date` | date | yes |  |
| 3 | `year` | int | yes |  |
| 4 | `quarter` | int | yes |  |
| 5 | `month` | int | yes |  |
| 6 | `month_name` | string | yes |  |
| 7 | `day_of_month` | int | yes |  |
| 8 | `day_name` | string | yes |  |
| 9 | `is_weekend` | boolean | yes |  |
| 10 | `week_of_year` | int | yes |  |

### `gold_layer.dim_product`

Grain: 1 row per product version (SCD2)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `product_sk` | string | no | PK, surrogate key |
| 2 | `product_id` | bigint | yes | business key |
| 3 | `category_id` | bigint | yes |  |
| 4 | `category_code` | string | yes |  |
| 5 | `category_level1` | string | yes |  |
| 6 | `brand` | string | yes |  |
| 7 | `effective_from` | timestamp | yes | SCD2 validity |
| 8 | `effective_to` | timestamp | yes | SCD2 validity |
| 9 | `is_current` | boolean | yes | SCD2 validity |
| 10 | `gold_refreshed_at` | timestamp | yes | audit |

### `gold_layer.dim_product_scd2`

Grain: 1 row per product version (AUTO CDC history)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `product_id` | bigint | yes |  |
| 2 | `category_id` | bigint | yes |  |
| 3 | `category_code` | string | yes |  |
| 4 | `category_level1` | string | yes |  |
| 5 | `brand` | string | yes |  |
| 6 | `__START_AT` | timestamp | yes | SCD2 validity |
| 7 | `__END_AT` | timestamp | yes | SCD2 validity |

### `gold_layer.fact_events`

Grain: 1 row per unique event

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `event_id` | string | yes | PK (AUTO CDC) |
| 2 | `event_ts` | timestamp | yes |  |
| 3 | `event_date` | date | yes |  |
| 4 | `date_key` | int | yes | FK → dim_date (logical) |
| 5 | `event_hour` | timestamp | yes |  |
| 6 | `event_type` | string | yes |  |
| 7 | `product_id` | bigint | yes | FK → dim_product (logical, SCD2 lookup) |
| 8 | `category_id` | bigint | yes |  |
| 9 | `user_id` | bigint | yes | FK → customer_metrics (logical) |
| 10 | `user_session` | string | yes | degenerate dimension |
| 11 | `price` | decimal(10,2) | yes |  |
| 12 | `is_revenue_eligible` | boolean | yes |  |
| 13 | `is_zero_price` | boolean | yes |  |
| 14 | `source_file` | string | yes | audit |
| 15 | `source_file_created_at` | timestamp | yes | audit |
| 16 | `bronze_ingestion_timestamp` | timestamp | yes | audit |
| 17 | `gold_processed_at` | timestamp | yes | audit |

### `gold_layer.product_performance`

Grain: 1 row per product (product_id)

| # | Column | Type | Null | Role |
|---|---|---|---|---|
| 1 | `product_id` | bigint | no | PK |
| 2 | `views` | bigint | yes |  |
| 3 | `carts` | bigint | yes |  |
| 4 | `purchases` | bigint | yes |  |
| 5 | `revenue_purchases` | bigint | yes |  |
| 6 | `revenue` | decimal(20,2) | yes |  |
| 7 | `unique_buyers` | bigint | yes |  |
| 8 | `active_days` | bigint | yes |  |
| 9 | `first_event_date` | date | yes |  |
| 10 | `last_event_date` | date | yes |  |
| 11 | `product_sk` | string | yes | FK → dim_product (current version, logical) |
| 12 | `category_code` | string | yes |  |
| 13 | `category_level1` | string | yes | row filter column |
| 14 | `brand` | string | yes |  |
| 15 | `observed_days` | int | yes |  |
| 16 | `view_to_cart_rate` | double | yes |  |
| 17 | `cart_to_purchase_rate` | double | yes |  |
| 18 | `view_to_purchase_rate` | double | yes |  |
| 19 | `cart_abandonment_rate_proxy` | double | yes |  |
| 20 | `sales_velocity_per_day` | double | yes |  |
| 21 | `avg_selling_price` | double | yes |  |
| 22 | `gold_refreshed_at` | timestamp | yes | audit |
