# Databricks notebook source
# MAGIC %md
# MAGIC # Apply access grants on Gold tables (access as code)
# MAGIC Re-applies `SELECT` on the curated Gold tables for the analyst and business-viewer groups
# MAGIC after every pipeline refresh:
# MAGIC
# MAGIC * a pipeline schema change can rebuild a table, and table-level grants do not survive that;
# MAGIC * in a new environment (first prod release) the tables only exist after the first refresh.
# MAGIC
# MAGIC Runs as the service principal, which owns the pipeline tables. `GRANT` is idempotent.
# MAGIC Skipped in dev: analysts and viewers have no access to the dev catalog by design.
# MAGIC The grant list comes from `ecommerce_analytics.governance.security.table_grants()` and is
# MAGIC verified by integration test IT-25.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..")))

from ecommerce_analytics.governance import security  # noqa: E402

dbutils.widgets.text("catalog", "")
catalog = security.validate_catalog(dbutils.widgets.get("catalog").strip())

if not security.grants_apply_to(catalog):
    dbutils.notebook.exit(f"SKIPPED: {catalog} has no analyst or viewer access by design")

for statement in security.grant_statements(catalog):
    print(statement)
    spark.sql(statement)

print(f"APPLIED {len(security.grant_statements(catalog))} table grants on {catalog}")
