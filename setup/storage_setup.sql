-- =============================================================================
-- Unity Catalog storage: storage credential + external locations
-- Step 1.2 (Parts B and C). Run in: Databricks SQL Editor.
--
-- Prerequisite (UI, not SQL): storage credential `cred_ecommerce_adls`,
--   type Azure Managed Identity, access connector `ac-ecommerce-analytics`.
--   Created via Catalog > + > Create a credential on 2026-11-29.
--
-- Decision: managed file events are NOT enabled. Auto Loader uses directory
-- listing. Enabling them would require granting the connector Storage Account
-- Contributor, which conflicts with least privilege for this workload.
-- Idempotent: safe to re-run.
-- =============================================================================

CREATE EXTERNAL LOCATION IF NOT EXISTS el_ecommerce_landing
  URL 'abfss://landing@sanvidatabricks.dfs.core.windows.net/'
  WITH (STORAGE CREDENTIAL cred_ecommerce_adls)
  COMMENT 'Raw source files (Kaggle CSVs) landing zone; read by Auto Loader';

CREATE EXTERNAL LOCATION IF NOT EXISTS el_ecommerce_lakehouse_dev
  URL 'abfss://lakehouse-dev@sanvidatabricks.dfs.core.windows.net/'
  WITH (STORAGE CREDENTIAL cred_ecommerce_adls)
  COMMENT 'Managed storage for catalog ecommerce_analytics_dev';

CREATE EXTERNAL LOCATION IF NOT EXISTS el_ecommerce_lakehouse_staging
  URL 'abfss://lakehouse-staging@sanvidatabricks.dfs.core.windows.net/'
  WITH (STORAGE CREDENTIAL cred_ecommerce_adls)
  COMMENT 'Managed storage for catalog ecommerce_analytics_staging';

CREATE EXTERNAL LOCATION IF NOT EXISTS el_ecommerce_lakehouse_prod
  URL 'abfss://lakehouse-prod@sanvidatabricks.dfs.core.windows.net/'
  WITH (STORAGE CREDENTIAL cred_ecommerce_adls)
  COMMENT 'Managed storage for catalog ecommerce_analytics_prod';

-- Validation
SHOW STORAGE CREDENTIALS;
SHOW EXTERNAL LOCATIONS;
LIST 'abfss://landing@sanvidatabricks.dfs.core.windows.net/source/kaggle_ecommerce_behavior/';
