-- =============================================================================
-- Security policies: E-Commerce Analytics Platform (PDF Domain 5)
--
-- Part A  Access control per environment (groups, ownership, grants)  - Step 4.1
-- Part B  Governance schema, curated analyst grants, SP via group only - Step 4.2
-- Part C  Row filter and column mask functions (REFERENCE ONLY)        - Step 4.2
--
-- Parts A and B: run once in the Databricks SQL Editor as an admin (idempotent).
-- Part C is generated from src/ecommerce_analytics/governance/security.py and
-- applied by the apply_governance job task before every pipeline refresh; it is
-- shown here (for staging) so reviewers can read the policies in one place.
-- The pipeline attaches them: product_performance ROW FILTER on category_level1;
-- customer_metrics MASK on user_id and email.
-- Audit logging: docs/audit_logging.md (Azure diagnostic settings -> Log Analytics).
-- =============================================================================

-- ############################################################ PART A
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
-- role (its direct grants are revoked in Part B of this file).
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
-- Part B of this file (Step 4.2), where rows and PII are further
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


-- ############################################################ PART B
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


-- ############################################################ PART C (reference, do not run by hand)
-- CREATE TABLE IF NOT EXISTS ecommerce_analytics_staging.governance.masking_config (pseudonym_salt STRING NOT NULL)
-- COMMENT 'Secret salt for user_id pseudonymisation. Never granted to analysts or viewers.';
--
-- INSERT INTO ecommerce_analytics_staging.governance.masking_config
-- SELECT uuid() WHERE NOT EXISTS (SELECT 1 FROM ecommerce_analytics_staging.governance.masking_config);
--
-- CREATE OR REPLACE FUNCTION ecommerce_analytics_staging.governance.category_row_filter(category_value STRING)
-- RETURNS BOOLEAN
-- COMMENT 'Row filter: each analyst group sees only its category; owners/engineers see all.'
-- RETURN is_account_group_member('ecom_data_owners') OR is_account_group_member('ecom_automation') OR is_account_group_member('ecom_engineers') OR (is_account_group_member('ecom_analysts_electronics') AND category_value = 'electronics') OR (is_account_group_member('ecom_analysts_appliances') AND category_value = 'appliances');
--
-- CREATE OR REPLACE FUNCTION ecommerce_analytics_staging.governance.mask_email(email STRING)
-- RETURNS STRING
-- COMMENT 'Column mask: full for owners/automation, partial for analysts, else redacted.'
-- RETURN CASE
--   WHEN is_account_group_member('ecom_data_owners') OR is_account_group_member('ecom_automation') THEN email
--   WHEN is_account_group_member('ecom_analysts_electronics') OR is_account_group_member('ecom_analysts_appliances')
--     THEN regexp_replace(email, '^(.{2})[^@]*', '$1***')
--   ELSE '***REDACTED***'
-- END;
--
-- CREATE OR REPLACE FUNCTION ecommerce_analytics_staging.governance.mask_user_id(user_id BIGINT)
-- RETURNS BIGINT
-- COMMENT 'Column mask: real id for owners/automation, else a stable salted pseudonym.'
-- RETURN CASE
--   WHEN is_account_group_member('ecom_data_owners') OR is_account_group_member('ecom_automation') THEN user_id
--   ELSE xxhash64(concat((SELECT max(pseudonym_salt) FROM ecommerce_analytics_staging.governance.masking_config), CAST(user_id AS STRING)))
-- END;
