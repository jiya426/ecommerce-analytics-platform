# KPI Definitions (Gold layer)

Every Gold metric with its business definition, formula, source columns, grain
and the test that validates it. Source: `gold_layer.fact_events` (one row per
deduplicated event, built from `silver_layer.events_cleaned`).

## Conventions

| Term | Definition |
|---|---|
| Revenue | Sum of `price` over purchase events with `price > 0` (`is_revenue_eligible`). The source has no quantity or order id, so **one purchase event = one unit**. |
| Zero-price purchase | Counted as a purchase, **not** as revenue (256,761 zero-price events in the source). |
| Session | `user_session` value. 12 events have no session; they count for users but not for sessions. |
| Rates | Rounded to 4 decimals; `NULL` when the denominator is 0 (never a division error). |
| Inventory proxy | Demand-based indicator. **The source has no stock levels**; proxies describe demand, not stock on hand. |
| Synthetic email | `user_<user_id>@example.invalid`, generated only to demonstrate column masking. `example.invalid` is a reserved domain; it is not personal data. |

## Customer journey: `gold_layer.customer_metrics` (grain: one row per `user_id`)

| KPI | Definition | Formula | Unit test | Integration test |
|---|---|---|---|---|
| first_seen_ts / last_seen_ts | First and last activity | `min/max(event_ts)` | journey test | IT-17 |
| sessions | Distinct sessions | `count(distinct user_session)` | n/a | |
| views, carts, purchases | Funnel counts | `count_if(event_type = …)` | journey test | IT-17 |
| first_cart_ts, first_purchase_ts | First time the user carted / bought | `min(event_ts) where event_type = …` | journey test | |
| minutes_to_first_purchase | Time from first visit to first purchase | `(first_purchase_ts − first_seen_ts) / 60` | journey test (30.0) | |
| journey_stage | Furthest funnel stage reached | purchaser if purchases > 0, else cart_abandoner if carts > 0, else browser | journey test | |
| revenue | Customer revenue | `sum(price) where is_revenue_eligible` | zero-price test | IT-17 (reconciles to fact) |
| avg_purchase_value | Average value of a paid purchase | `revenue / revenue_purchases` | journey test | |
| active_days | Days between first and last activity, inclusive | `datediff(last, first) + 1` | | |
| email | Synthetic address for masking demos | see conventions | journey test | IT-20 |

## Product performance: `gold_layer.product_performance` (grain: one row per `product_id`)

| KPI | Definition | Formula | Unit test | Integration test |
|---|---|---|---|---|
| views, carts, purchases | Funnel counts | `count_if(event_type = …)` | rates test | IT-18 |
| revenue | Product revenue | `sum(price) where is_revenue_eligible` | rates test | IT-18 |
| unique_buyers | Distinct purchasing users | `count(distinct user_id) where purchase` | | |
| view_to_cart_rate | Share of views that led to a cart add | `carts / views` | 0.5 | |
| cart_to_purchase_rate | Purchases per cart add | `purchases / carts` | 0.5 | |
| view_to_purchase_rate | Purchases per view (conversion) | `purchases / views` | | |
| cart_abandonment_rate_proxy | Inventory proxy: cart adds not followed by a purchase | `max(carts − purchases, 0) / carts` | 0.5 | |
| sales_velocity_per_day | Inventory proxy: purchases per observed day (restocking priority) | `purchases / observed_days` | 0.5 | |
| avg_selling_price | Average paid price | `revenue / revenue_purchases` | | |
| active_days, first/last_event_date | Days with activity, first/last activity date | `count(distinct event_date)`, `min/max` | | |
| category_code, category_level1, brand | Current product attributes | from `dim_product` where `is_current` | | IT-16 |

## Daily KPIs: `gold_layer.agg_daily_kpis` (grain: one row per `event_date`)

| KPI | Definition | Formula | Unit test | Integration test |
|---|---|---|---|---|
| events, views, carts, purchases | Daily activity | counts | daily test | IT-19 |
| active_users, buyers | Distinct users / purchasing users | `count(distinct user_id)` | daily test | |
| sessions, sessions_with_cart, sessions_with_purchase | Session funnel | `count(distinct user_session)` | daily test | |
| session_conversion_rate | Share of sessions with a purchase | `sessions_with_purchase / sessions` | 0.5 | |
| cart_session_conversion_rate | Share of carting sessions that bought | `sessions_with_purchase / sessions_with_cart` | | |
| revenue, avg_purchase_value | Daily revenue and average paid purchase | as above | daily test | |

## Monitoring: `gold_layer.agg_hourly_kpis` and `gold_layer.data_freshness`

| KPI | Definition | Formula |
|---|---|---|
| hourly events, carts, purchases, revenue, active_users | Near-real-time activity per event hour | counts and sums per `event_hour` |
| latest_ingestion_timestamp, latest_gold_load_timestamp | When data last arrived / reached Gold | `max(...)` |
| latency_to_bronze_seconds | File arrival to Bronze ingestion | `bronze_ingested_at − file_created_at` |
| latency_to_gold_seconds | File arrival to availability in Gold | `gold_loaded_at − file_created_at` (unit test: 210 s) |
| within_freshness_target | Assessment target: data fresh within 5 minutes | `latency_to_gold_seconds <= 300` |

`is_streaming_arrival` marks files that arrived through the incremental landing
path (`/incoming/`); the two historical backfill files were uploaded once, so
their latency is not a freshness measure.

## Dimensions

| Table | Grain | Keys | Notes |
|---|---|---|---|
| `dim_product` | one row per product **version** | `product_sk` (surrogate), `product_id` (business key) | SCD Type 2 on category and brand; `effective_from`, `effective_to`, `is_current`. Justified by profiling: 299 products changed category or brand. Test IT-15: exactly one current version per product. |
| `dim_date` | one row per day | `date_key` (yyyyMMdd) | continuous calendar between first and last event date. Test IT-14. |
| `customer_metrics` | one row per user | `user_id` | acts as the customer dimension. |
