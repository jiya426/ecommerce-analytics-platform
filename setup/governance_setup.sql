-- =============================================================================
-- Governance setup for row-level security and column masking (Step 4.2)
-- Run once in: Databricks SQL Editor, as a workspace/metastore admin.
-- Idempotent: safe to re-run.
--
-- What this does
--   1. Creates the `governance` schema in each catalog. The security functions
--      (row filter, e-mail mask, user_id mask) and the pseudonym salt live there.
--      They are created by the job task apply_governance (code in
--      src/ecommerce_analytics/governance/security.py), not by hand.
--   2. Narrows analysts from "every Gold table" to the curated Gold tables.
--      Analysts lose the event-grain fact (raw user_id per event) and the
--      internal SCD2 history and freshness tables.
--   3. Removes the service principal's direct grants: it now gets every
--      privilege through its group ecom_automation (access managed by role).
--
-- Nobody but admins and automation gets privileges on the governance schema,
-- so analysts and viewers can never read the salt or change a policy.
-- =============================================================================

-- ----------------------------------------------------------------- 1. Governance schema
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_dev.governance
  COMMENT 'Row filter and column mask functions, pseudonym salt. Managed by the apply_governance job task.';
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_staging.governance
  COMMENT 'Row filter and column mask functions, pseudonym salt. Managed by the apply_governance job task.';
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_prod.governance
  COMMENT 'Row filter and column mask functions, pseudonym salt. Managed by the apply_governance job task.';

-- ----------------------------------------------------------------- 2. Analysts: curated Gold tables only
REVOKE SELECT ON SCHEMA ecommerce_analytics_staging.gold_layer FROM `ecom_analysts_electronics`;
REVOKE SELECT ON SCHEMA ecommerce_analytics_staging.gold_layer FROM `ecom_analysts_appliances`;
REVOKE SELECT ON SCHEMA ecommerce_analytics_prod.gold_layer    FROM `ecom_analysts_electronics`;
REVOKE SELECT ON SCHEMA ecommerce_analytics_prod.gold_layer    FROM `ecom_analysts_appliances`;
-- (USE SCHEMA on gold_layer stays.)

GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.product_performance TO `ecom_analysts_electronics`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.customer_metrics    TO `ecom_analysts_electronics`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.dim_product         TO `ecom_analysts_electronics`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.dim_date            TO `ecom_analysts_electronics`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_daily_kpis      TO `ecom_analysts_electronics`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_hourly_kpis     TO `ecom_analysts_electronics`;

GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.product_performance TO `ecom_analysts_appliances`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.customer_metrics    TO `ecom_analysts_appliances`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.dim_product         TO `ecom_analysts_appliances`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.dim_date            TO `ecom_analysts_appliances`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_daily_kpis      TO `ecom_analysts_appliances`;
GRANT SELECT ON TABLE ecommerce_analytics_staging.gold_layer.agg_hourly_kpis     TO `ecom_analysts_appliances`;

-- prod: run after the first prod release (v1.0.0) has created the tables
-- (same 12 statements with ecommerce_analytics_prod).

-- ----------------------------------------------------------------- 3. Service principal: through its group only
REVOKE ALL PRIVILEGES ON CATALOG ecommerce_analytics_staging FROM `44c20876-5ec2-4c7d-b71a-140723a4cca3`;
REVOKE ALL PRIVILEGES ON CATALOG ecommerce_analytics_prod    FROM `44c20876-5ec2-4c7d-b71a-140723a4cca3`;
REVOKE READ FILES ON EXTERNAL LOCATION el_ecommerce_landing  FROM `44c20876-5ec2-4c7d-b71a-140723a4cca3`;

-- ----------------------------------------------------------------- 4. Validation
SHOW SCHEMAS IN ecommerce_analytics_staging;
SHOW GRANTS `ecom_analysts_electronics` ON SCHEMA ecommerce_analytics_staging.gold_layer;
SHOW GRANTS ON TABLE ecommerce_analytics_staging.gold_layer.product_performance;
SHOW GRANTS `44c20876-5ec2-4c7d-b71a-140723a4cca3` ON CATALOG ecommerce_analytics_staging;
