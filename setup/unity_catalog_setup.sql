-- =============================================================================
-- Unity Catalog namespace: catalogs and schemas (3-tier: catalog > schema > table)
-- Step 1.4. Run in: Databricks SQL Editor. Idempotent: safe to re-run.
--
-- Environment isolation: one catalog per environment, each with its own
-- managed storage container (lakehouse-<env>) in ADLS Gen2 account sanvidatabricks.
-- Tables and views inside the schemas are created by the pipelines, not here.
-- Grants are added in later steps (service principal, security).
-- =============================================================================

-- ---------------------------------------------------------------- DEV
CREATE CATALOG IF NOT EXISTS ecommerce_analytics_dev
  MANAGED LOCATION 'abfss://lakehouse-dev@sanvidatabricks.dfs.core.windows.net/'
  COMMENT 'E-Commerce Analytics Platform: DEVELOPMENT environment. Medallion schemas: bronze_layer, silver_layer, gold_layer.';
ALTER CATALOG ecommerce_analytics_dev SET TAGS ('project' = 'ecommerce-analytics', 'environment' = 'dev');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_dev.bronze_layer
  COMMENT 'Bronze: raw e-commerce events ingested from CSV as-is, plus audit columns (created_at, source_file, ingestion_timestamp).';
ALTER SCHEMA ecommerce_analytics_dev.bronze_layer SET TAGS ('medallion_layer' = 'bronze', 'environment' = 'dev');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_dev.silver_layer
  COMMENT 'Silver: cleaned, typed, deduplicated events with business rules applied; invalid rows quarantined.';
ALTER SCHEMA ecommerce_analytics_dev.silver_layer SET TAGS ('medallion_layer' = 'silver', 'environment' = 'dev');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_dev.gold_layer
  COMMENT 'Gold: business-ready dimensional model and KPIs (customer journey, product performance, revenue and conversion).';
ALTER SCHEMA ecommerce_analytics_dev.gold_layer SET TAGS ('medallion_layer' = 'gold', 'environment' = 'dev');
-- Remove the auto-created empty 'default' schema so only the medallion schemas exist
DROP SCHEMA IF EXISTS ecommerce_analytics_dev.default;

-- ---------------------------------------------------------------- STAGING
CREATE CATALOG IF NOT EXISTS ecommerce_analytics_staging
  MANAGED LOCATION 'abfss://lakehouse-staging@sanvidatabricks.dfs.core.windows.net/'
  COMMENT 'E-Commerce Analytics Platform: STAGING (pre-production validation) environment. Medallion schemas: bronze_layer, silver_layer, gold_layer.';
ALTER CATALOG ecommerce_analytics_staging SET TAGS ('project' = 'ecommerce-analytics', 'environment' = 'staging');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_staging.bronze_layer
  COMMENT 'Bronze: raw e-commerce events ingested from CSV as-is, plus audit columns (created_at, source_file, ingestion_timestamp).';
ALTER SCHEMA ecommerce_analytics_staging.bronze_layer SET TAGS ('medallion_layer' = 'bronze', 'environment' = 'staging');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_staging.silver_layer
  COMMENT 'Silver: cleaned, typed, deduplicated events with business rules applied; invalid rows quarantined.';
ALTER SCHEMA ecommerce_analytics_staging.silver_layer SET TAGS ('medallion_layer' = 'silver', 'environment' = 'staging');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_staging.gold_layer
  COMMENT 'Gold: business-ready dimensional model and KPIs (customer journey, product performance, revenue and conversion).';
ALTER SCHEMA ecommerce_analytics_staging.gold_layer SET TAGS ('medallion_layer' = 'gold', 'environment' = 'staging');
-- Remove the auto-created empty 'default' schema so only the medallion schemas exist
DROP SCHEMA IF EXISTS ecommerce_analytics_staging.default;

-- ---------------------------------------------------------------- PROD
CREATE CATALOG IF NOT EXISTS ecommerce_analytics_prod
  MANAGED LOCATION 'abfss://lakehouse-prod@sanvidatabricks.dfs.core.windows.net/'
  COMMENT 'E-Commerce Analytics Platform: PRODUCTION environment. Medallion schemas: bronze_layer, silver_layer, gold_layer.';
ALTER CATALOG ecommerce_analytics_prod SET TAGS ('project' = 'ecommerce-analytics', 'environment' = 'prod');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_prod.bronze_layer
  COMMENT 'Bronze: raw e-commerce events ingested from CSV as-is, plus audit columns (created_at, source_file, ingestion_timestamp).';
ALTER SCHEMA ecommerce_analytics_prod.bronze_layer SET TAGS ('medallion_layer' = 'bronze', 'environment' = 'prod');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_prod.silver_layer
  COMMENT 'Silver: cleaned, typed, deduplicated events with business rules applied; invalid rows quarantined.';
ALTER SCHEMA ecommerce_analytics_prod.silver_layer SET TAGS ('medallion_layer' = 'silver', 'environment' = 'prod');
CREATE SCHEMA IF NOT EXISTS ecommerce_analytics_prod.gold_layer
  COMMENT 'Gold: business-ready dimensional model and KPIs (customer journey, product performance, revenue and conversion).';
ALTER SCHEMA ecommerce_analytics_prod.gold_layer SET TAGS ('medallion_layer' = 'gold', 'environment' = 'prod');
-- Remove the auto-created empty 'default' schema so only the medallion schemas exist
DROP SCHEMA IF EXISTS ecommerce_analytics_prod.default;

-- ---------------------------------------------------------------- VALIDATION
SHOW CATALOGS LIKE 'ecommerce_analytics*';

SELECT catalog_name, schema_name, comment
FROM system.information_schema.schemata
WHERE catalog_name LIKE 'ecommerce_analytics_%'
  AND schema_name IN ('bronze_layer', 'silver_layer', 'gold_layer')
ORDER BY catalog_name, schema_name;

DESCRIBE CATALOG EXTENDED ecommerce_analytics_dev;
