-- =============================================================================
-- Access control: privilege separation per environment (Step 4.1)
-- Run in: Databricks SQL Editor, as a workspace/metastore admin.
-- Idempotent: GRANT and ALTER ... OWNER can be re-run safely.
--
-- Groups (account groups, created in Settings > Identity and access):
--   ecom_data_owners            catalog owners; see unmasked data
--   ecom_automation             service principal sp-ecommerce-analytics (CI/CD, jobs, pipelines)
--   ecom_engineers              build in dev; read-only in staging and prod
--   ecom_analysts_electronics   Gold read; row filter: electronics only; PII masked
--   ecom_analysts_appliances    Gold read; row filter: appliances only; PII masked
--   ecom_business_viewers       aggregate KPI tables only; no customer-level data
--
-- Principle: privileges go to groups, never to individual people.
-- Nobody except automation writes to staging or prod.
-- =============================================================================

-- ----------------------------------------------------------------- 1. Ownership
ALTER CATALOG ecommerce_analytics_dev     OWNER TO `ecom_data_owners`;
ALTER CATALOG ecommerce_analytics_staging OWNER TO `ecom_data_owners`;
ALTER CATALOG ecommerce_analytics_prod    OWNER TO `ecom_data_owners`;

-- ----------------------------------------------------------------- 2. Engineers
-- dev: full build rights
GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE MATERIALIZED VIEW,
      CREATE FUNCTION, CREATE VOLUME, READ VOLUME, WRITE VOLUME, EXECUTE
  ON CATALOG ecommerce_analytics_dev TO `ecom_engineers`;
-- staging and prod: read only (troubleshooting), no writes
GRANT USE CATALOG, USE SCHEMA, SELECT, READ VOLUME
  ON CATALOG ecommerce_analytics_staging TO `ecom_engineers`;
GRANT USE CATALOG, USE SCHEMA, SELECT, READ VOLUME
  ON CATALOG ecommerce_analytics_prod TO `ecom_engineers`;

-- ----------------------------------------------------------------- 3. Automation (service principal group)
-- The service principal's rights, granted to its group so access is managed by
-- role (its direct grants are revoked in setup/governance_setup.sql).
-- dev: none (dev is built by developers).
GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE MATERIALIZED VIEW,
      CREATE FUNCTION, READ VOLUME, WRITE VOLUME, EXECUTE
  ON CATALOG ecommerce_analytics_staging TO `ecom_automation`;
GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE MATERIALIZED VIEW,
      CREATE FUNCTION, READ VOLUME, WRITE VOLUME, EXECUTE
  ON CATALOG ecommerce_analytics_prod TO `ecom_automation`;
GRANT READ FILES ON EXTERNAL LOCATION el_ecommerce_landing TO `ecom_automation`;

-- ----------------------------------------------------------------- 4. Analysts
-- staging (user acceptance testing) and prod: Gold layer only. Bronze and Silver
-- stay invisible. SELECT is granted per curated Gold table in
-- setup/governance_setup.sql (Step 4.2), where rows and PII are further
-- restricted by the row filter and column masks.
GRANT USE CATALOG ON CATALOG ecommerce_analytics_staging TO `ecom_analysts_electronics`;
GRANT USE CATALOG ON CATALOG ecommerce_analytics_staging TO `ecom_analysts_appliances`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_staging.gold_layer TO `ecom_analysts_electronics`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_staging.gold_layer TO `ecom_analysts_appliances`;

GRANT USE CATALOG ON CATALOG ecommerce_analytics_prod TO `ecom_analysts_electronics`;
GRANT USE CATALOG ON CATALOG ecommerce_analytics_prod TO `ecom_analysts_appliances`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_prod.gold_layer TO `ecom_analysts_electronics`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_prod.gold_layer TO `ecom_analysts_appliances`;

-- ----------------------------------------------------------------- 5. Business viewers
-- Aggregate KPI tables only: no fact, customer or product-level detail.
GRANT USE CATALOG ON CATALOG ecommerce_analytics_staging TO `ecom_business_viewers`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_staging.gold_layer TO `ecom_business_viewers`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_daily_kpis  TO `ecom_business_viewers`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_hourly_kpis TO `ecom_business_viewers`;

GRANT USE CATALOG ON CATALOG ecommerce_analytics_prod TO `ecom_business_viewers`;
GRANT USE SCHEMA ON SCHEMA ecommerce_analytics_prod.gold_layer TO `ecom_business_viewers`;
-- Run these two after the first prod release (v1.0.0) has created the tables:
-- GRANT SELECT ON TABLE ecommerce_analytics_prod.gold_layer.agg_daily_kpis  TO `ecom_business_viewers`;
-- GRANT SELECT ON TABLE ecommerce_analytics_prod.gold_layer.agg_hourly_kpis TO `ecom_business_viewers`;

-- ----------------------------------------------------------------- 6. Validation
SHOW GRANTS ON CATALOG ecommerce_analytics_dev;
SHOW GRANTS ON CATALOG ecommerce_analytics_staging;
SHOW GRANTS ON CATALOG ecommerce_analytics_prod;
SHOW GRANTS ON SCHEMA ecommerce_analytics_staging.gold_layer;
SHOW GRANTS ON TABLE ecommerce_analytics_staging.gold_layer.agg_daily_kpis;
