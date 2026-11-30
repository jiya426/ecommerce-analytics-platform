-- =============================================================================
-- Landing volume per environment (Step 3.1). Run in: Databricks SQL Editor.
-- Idempotent: safe to re-run.
--
-- The managed volume bronze_layer.landing_zone receives the replayed files that
-- Auto Loader streams into Bronze. It lives in each environment's own catalog
-- (and therefore its own storage container), so environments stay isolated and
-- the original source files in el_ecommerce_landing remain read-only.
-- =============================================================================

CREATE VOLUME IF NOT EXISTS ecommerce_analytics_dev.bronze_layer.landing_zone
  COMMENT 'Landing zone for incremental files streamed into Bronze (replay test harness in dev)';
CREATE VOLUME IF NOT EXISTS ecommerce_analytics_staging.bronze_layer.landing_zone
  COMMENT 'Landing zone for incremental files streamed into Bronze';
CREATE VOLUME IF NOT EXISTS ecommerce_analytics_prod.bronze_layer.landing_zone
  COMMENT 'Landing zone for incremental files streamed into Bronze';

-- Service principal: read and write files in the staging and prod landing volumes only
GRANT READ VOLUME, WRITE VOLUME ON VOLUME ecommerce_analytics_staging.bronze_layer.landing_zone
  TO `44c20876-5ec2-4c7d-b71a-140723a4cca3`;
GRANT READ VOLUME, WRITE VOLUME ON VOLUME ecommerce_analytics_prod.bronze_layer.landing_zone
  TO `44c20876-5ec2-4c7d-b71a-140723a4cca3`;

SHOW VOLUMES IN ecommerce_analytics_dev.bronze_layer;
