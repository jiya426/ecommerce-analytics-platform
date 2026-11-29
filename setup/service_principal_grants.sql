-- =============================================================================
-- Service principal: least-privilege Unity Catalog grants
-- Step 1.5a. Run in: Databricks SQL Editor. Idempotent: GRANT can be re-run.
--
-- Principal: Entra ID app "sp-ecommerce-analytics"
--   Application (client) ID: 44c20876-5ec2-4c7d-b71a-140723a4cca3
--   (an identifier, not a secret; the client secret lives only in Azure Key Vault)
--
-- Design:
--   dev      -> no access (developers run dev; also used as the negative test)
--   staging  -> run pipelines/jobs (read/write tables, create tables/views/functions)
--   prod     -> same as staging, nothing more
--   landing  -> READ FILES only (source files are never modified)
-- Deliberately NOT granted: ALL PRIVILEGES, MANAGE, ownership, any dev access,
-- WRITE FILES on landing.
-- =============================================================================

GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE MATERIALIZED VIEW, CREATE FUNCTION
  ON CATALOG ecommerce_analytics_staging TO `44c20876-5ec2-4c7d-b71a-140723a4cca3`;

GRANT USE CATALOG, USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE MATERIALIZED VIEW, CREATE FUNCTION
  ON CATALOG ecommerce_analytics_prod TO `44c20876-5ec2-4c7d-b71a-140723a4cca3`;

GRANT READ FILES ON EXTERNAL LOCATION el_ecommerce_landing TO `44c20876-5ec2-4c7d-b71a-140723a4cca3`;

-- Validation (expected: staging and prod list the privileges; dev returns no rows)
SHOW GRANTS `44c20876-5ec2-4c7d-b71a-140723a4cca3` ON CATALOG ecommerce_analytics_staging;
SHOW GRANTS `44c20876-5ec2-4c7d-b71a-140723a4cca3` ON CATALOG ecommerce_analytics_prod;
SHOW GRANTS `44c20876-5ec2-4c7d-b71a-140723a4cca3` ON CATALOG ecommerce_analytics_dev;
SHOW GRANTS `44c20876-5ec2-4c7d-b71a-140723a4cca3` ON EXTERNAL LOCATION el_ecommerce_landing;
