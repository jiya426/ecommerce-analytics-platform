# Test report

Status legend: **Verified** = passed with evidence; **Implemented** = built, evidence pending.

## 1. Strategy

| Level | Where | Runs | What it proves |
|---|---|---|---|
| Unit tests | `tests/test_*.py` (pytest, local Spark) | CI on every pull request | transformation, quality, aggregation, security and monitoring logic is correct |
| Bundle validation | `databricks bundle validate` for dev, staging, prod | CI on every pull request | all resources, variables and targets resolve |
| Integration tests | `tests/integration/run_integration_tests.py` | task in every orchestration run (dev, staging, prod) | the deployed pipeline produced correct, secure data |
| Data quality probe | `src/notebooks/inject_quality_probe.py` | every run in dev and staging | bad rows are quarantined and a new column is absorbed without failure |
| Monitoring checks | `src/notebooks/pipeline_monitor.py` | every orchestration run | quarantine rate ≤ 1 %, freshness ≤ 5 min |
| Security tests | test users in separate browser sessions | manual, recorded with screenshots | analysts / viewers see only what their role allows |

## 2. Unit tests (46 test functions, more cases via parametrization)

| File | Tests | Covers |
|---|---|---|
| `test_transformations.py` | 9 | Bronze audit columns, reader options, Silver standardisation, event_id, time parsing |
| `test_data_quality.py` | 5 (+ parametrized) | each quarantine rule, warning rules, null handling |
| `test_aggregations.py` | 8 | fact, SCD2 dimension, customer and product metrics, KPIs, freshness |
| `test_security.py` | 11 (+ parametrized) | row filter rules, mask levels, masked schema = real output, catalog validation, grant list, dev skip |
| `test_star_schema.py` | 7 | PK / FK DDL, NOT NULL, masks combined with keys |
| `test_monitoring.py` | 6 | quarantine-rate and freshness thresholds |

Result: green on every pull request (CI runs #1–#13).

## 3. Integration tests (25 checks: dev 23, staging 25, prod 21)

Latest staging run (Deploy #9, 3 Dec 2026): **ALL 25 INTEGRATION CHECKS PASSED**. Dev runs 23
(IT-12 and IT-25 apply only to staging / prod). Prod (release `v1.0.0`, Deploy #10): **ALL 21
INTEGRATION CHECKS PASSED**; IT-08–IT-11 are skipped because the quality probe is disabled in prod
(no synthetic data in production).

| ID | Check | Latest staging result |
|---|---|---|
| IT-01 | Bronze audit columns populated on every row | PASS |
| IT-02 | Source → Bronze reconciliation (Bronze + pending replay = 109,950,743) | PASS |
| IT-03 | Bronze → Silver reconciliation (distinct events = Silver + quarantined) | PASS |
| IT-04 | Silver has no duplicate `event_id` | PASS (0) |
| IT-05 | Silver required columns never null | PASS |
| IT-06 | Every quarantined row lists a failed rule | PASS |
| IT-07 | 30-day time travel retention (Bronze, Silver, quarantine, Gold fact) | PASS |
| IT-08 | Schema evolution: probe column `promo_code` added to Bronze | PASS |
| IT-09 | Probe rows ingested into Bronze | PASS |
| IT-10 | Probe rows quarantined with the expected rules | PASS |
| IT-11 | No probe row in Silver | PASS |
| IT-12 | Service principal denied on the dev catalog (isolation) | PASS (PERMISSION_DENIED) |
| IT-13 | Gold fact = Silver events, no duplicates | PASS (108,543,595 = 108,543,595) |
| IT-14 | Every fact `date_key` in `dim_date` | PASS (0 missing) |
| IT-15 | One current version per product (SCD2) | PASS (206,181 products, 226,155 versions) |
| IT-16 | Every fact `product_id` in `dim_product` | PASS (0 orphans) |
| IT-17 | `customer_metrics` reconciles to the fact | PASS (5,273,597 users; revenue 499,454,155.31) |
| IT-18 | `product_performance` reconciles to the fact | PASS (1,640,149 purchases) |
| IT-19 | `agg_daily_kpis` reconciles to the fact | PASS (108,543,595 events) |
| IT-20 | Customer e-mail is synthetic only | PASS |
| IT-21 | Row filter attached to `product_performance` | PASS |
| IT-22 | Masks attached to `customer_metrics.user_id` and `email` | PASS |
| IT-23 | Exempt identity sees real user_ids | PASS |
| IT-24 | Gold PK/FK declared; keys unique, not null; FK values exist | PASS |
| IT-25 | Analyst / viewer table grants present | PASS (14 grants) |

## 4. Monitoring (latest staging run)

| Check | Result |
|---|---|
| Quarantine rate | PASS: 0 of 96,628 newly ingested rows |
| Freshness | PASS: 82 s (target 300 s) |

## 5. Security tests (manual, with screenshots)

| Scenario | Expected | Result |
|---|---|---|
| Business viewer reads `agg_daily_kpis` | allowed | Verified (4.1-06) |
| Business viewer reads `customer_metrics` / Silver | denied | Verified (4.1-07) |
| Electronics analyst reads `product_performance` | electronics only | Verified (4.2-04) |
| Electronics analyst reads `customer_metrics` | pseudonymised user_id, `us***@` e-mail | Verified (4.2-05) |
| Electronics analyst reads `fact_events` | denied | Verified (4.2-06) |
| Denied access appears in the audit log | 403 with identity, time, object | Verified (4.3-02) |
| Denied access raises an alert | alert fired, action group triggered | Verified (4.3-04, 4.3-04b); e-mail delivery open (A-SEC-02) |
| Dashboard as owner vs analyst | owner: all categories; analyst: electronics only, masked | Verified (6.4-02, 6.4-03) |

## 6. Defects found and fixed during testing

| Defect | Found by | Fix |
|---|---|---|
| `apply_governance` failed on `SHOW USER FUNCTIONS IN catalog.schema` | dev orchestration run | list from `information_schema.routines` |
| Freshness 459 s > 300 s | `pipeline_monitor` (WARN) | performance-optimized orchestration in staging/prod → 82 s |
| Benchmark attempt 1 only −16.2 % | benchmark job | representative small-file baseline; extra metrics |
| Analyst access lost after a table rebuild (risk) | review after Step 5.1 | `apply_access_grants` + IT-25 |
