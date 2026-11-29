# Dataset Profiling Report

**Dataset:** E-Commerce Behavior Data from Multi Category Store (Kaggle, mkechinov)
**Files profiled:** `2019-Oct.csv`, `2019-Nov.csv` in
`abfss://landing@sanvidatabricks.dfs.core.windows.net/source/kaggle_ecommerce_behavior/`
**Profiled on:** 2026-11-30, job `ecommerce-dataset-profiling-dev`
(notebook `src/notebooks/dataset_profiling.py`), Databricks serverless.
**Method:** full scan of both files, every column read as text (no silent type
coercion), aggregate statistics only.

## 1. Files

| File | Size (bytes) | Rows | Malformed rows | Starts with BOM | Event time range (UTC) |
|---|---:|---:|---:|---|---|
| 2019-Oct.csv | 5,668,612,855 | 42,448,764 | 0 | No | 2019-10-01 00:00:00 to 2019-10-31 23:59:59 |
| 2019-Nov.csv | 9,006,762,395 | 67,501,979 | 0 | No | 2019-11-01 00:00:00 to 2019-11-30 23:59:59 |
| **Total** | **14,675,375,250** | **109,950,743** | **0** | | 2019-10-01 to 2019-11-30 |

Both files have the identical 9-column header:
`event_time,event_type,product_id,category_id,category_code,brand,price,user_id,user_session`.
The "67M+ records" in the assessment corresponds to the November file.

## 2. Columns

| Column | Observed format | Nulls | % null | Proposed type |
|---|---|---:|---:|---|
| event_time | `yyyy-MM-dd HH:mm:ss UTC` (100% parseable, 100% UTC suffix) | 0 | 0% | TIMESTAMP (UTC) |
| event_type | `view`, `cart`, `purchase` | 0 | 0% | STRING |
| product_id | integer | 0 | 0% | BIGINT |
| category_id | 19-digit integer (exceeds INT range) | 0 | 0% | BIGINT |
| category_code | dotted path, e.g. `electronics.smartphone` | 35,413,780 | 32.209% | STRING (nullable) |
| brand | lowercase text | 15,331,243 | 13.944% | STRING (nullable) |
| price | decimal, max 2 places, range 0.00 to 2,574.07 | 0 | 0% | DECIMAL(10,2) |
| user_id | integer | 0 | 0% | BIGINT |
| user_session | UUID | 12 | <0.001% | STRING |

No non-numeric prices, no negative prices, no non-integer identifiers, no
unparseable timestamps.

## 3. Event types

| Event type | Rows | Share |
|---|---:|---:|
| view | 104,335,509 | 94.893% |
| cart | 3,955,446 | 3.597% |
| purchase | 1,659,788 | 1.510% |
| remove_from_cart | 0 | 0% |
| other | 0 | 0% |

`remove_from_cart` is described in the Kaggle documentation but does not occur in
these two months. The funnel available for analysis is **view → cart → purchase**.

## 4. Data quality findings

| Finding | Rows | Share | Interpretation |
|---|---:|---:|---|
| Exact duplicate rows (all 9 columns), extra copies | 130,739 | 0.119% | 75,652 groups, up to 78 copies of one row; duplicate logging |
| Duplicates on event key*, extra copies | 130,750 | 0.119% | 75,657 groups; **5 groups / 11 rows** share the key but differ in another column |
| Zero price | 256,761 | 0.234% | Valid events, but not revenue |
| Missing `user_session` | 12 | <0.001% | Event is otherwise valid |
| Missing `category_code` | 35,413,780 | 32.209% | Property of the category, not random (see §5) |
| Missing `brand` | 15,331,243 | 13.944% | Unbranded or unknown brand |

\* Event key = (`event_time`, `event_type`, `product_id`, `user_id`, `user_session`).

## 5. Entities and relationships

| Measure | Value |
|---|---:|
| Distinct users (approximate) | ~5.29 million |
| Distinct sessions | 23,016,650 |
| Sessions with more than one user | 939 (0.0041%), max 3 users |
| Events per session | average 4.78, maximum 4,128 |
| Distinct products | 206,876 |
| Products with more than one category | 22 (0.011%) |
| Products with more than one brand | 277 (0.134%) |
| Products with more than one price | 97,769 (47.26%), max 183 distinct prices |
| Distinct category_id | 691 |
| category_id with more than one category_code | 0 |
| category_id sometimes with, sometimes without a code | 0 |
| category_id never coded | 414 (59.9%) |

Approximate counts use HyperLogLog (`approx_count_distinct`) and are within a few
percent; all other figures are exact.

## 6. Requirements the data can and cannot support

| Requirement | Supported? | Evidence |
|---|---|---|
| Customer journey, first visit to purchase | Yes | `user_id`, `user_session`, `event_time`, `event_type` complete |
| Revenue | Yes, with an assumption | `price` on purchase events; no quantity or order id, so one purchase event = one unit |
| Conversion rates | Yes | view → cart → purchase counts per product, category, user |
| Inventory insights | **No stock data** | No stock or inventory column exists; only demand-side proxies are possible |
| PII protection | **No direct PII** | `user_id` and `user_session` are pseudonymous identifiers; no names, emails or addresses |

## 7. Design decisions derived from this profile

| # | Decision | Based on |
|---|---|---|
| D1 | Read CSVs as UTF-8 with header; no BOM handling | §1 |
| D2 | `category_id`, `product_id`, `user_id` as BIGINT; `price` as DECIMAL(10,2); `event_time` parsed to UTC TIMESTAMP in Silver | §2 |
| D3 | Silver deduplicates on the **event key**. Exact duplicates are removed; for the 5 key groups that disagree on another column, one row is kept deterministically and the group is counted in data-quality metrics | §4 |
| D4 | Missing `category_code` and `brand` are **not** quarantined (a third of valid events). Silver labels them `unknown` and keeps an `is_category_known` / `is_brand_known` flag | §4, §5 |
| D5 | Zero-price events are kept and flagged; excluded from revenue KPIs | §4 |
| D6 | Missing `user_session` is kept (event is valid); journey analysis is keyed on `user_id` | §4, §5 |
| D7 | Hard quarantine rules (null/unparseable event time, unknown event type, missing product or user id, negative or non-numeric price, malformed row) find **0 rows** in the current data. They remain in place for future files and are tested with injected bad records | §2 |
| D8 | `price` is a **fact measure** (price at the time of the event), not a product attribute: 47% of products change price | §5 |
| D9 | Product dimension: category and brand change for 299 products (0.145%). Slowly Changing Dimension **Type 2** on category/brand is justified so historical events keep the category valid at that time; price is excluded from history tracking | §5 |
| D10 | Customer journey grouped by `user_id`, sessions as (`user_id`, `user_session`); the 939 multi-user sessions remain valid | §5 |
| D11 | Expected Silver row count before quarantine: 109,950,743 − 130,750 = **109,819,993** (reconciliation target) | §1, §4 |
| D12 | Inventory insights delivered as clearly labelled demand proxies only (pending trainer confirmation) | §6 |
