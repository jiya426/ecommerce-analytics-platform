# Databricks notebook source
# MAGIC %md
# MAGIC # Platform smoke test
# MAGIC Post-deployment verification for one environment. Checks that the identity
# MAGIC running this notebook can:
# MAGIC 1. use the environment's catalog,
# MAGIC 2. see the three medallion schemas,
# MAGIC 3. list the landing zone (external location `el_ecommerce_landing`).
# MAGIC
# MAGIC The notebook raises an error (and the job run fails) if any check fails.

# COMMAND ----------

import re

dbutils.widgets.text("catalog", "")
dbutils.widgets.text("landing_path", "")

catalog = dbutils.widgets.get("catalog").strip()
landing_path = dbutils.widgets.get("landing_path").strip()

if not re.fullmatch(r"ecommerce_analytics_(dev|staging|prod)", catalog):
    raise ValueError(f"Unexpected catalog name: {catalog!r}")
if not landing_path.startswith("abfss://"):
    raise ValueError(f"Unexpected landing path: {landing_path!r}")

REQUIRED_SCHEMAS = {"bronze_layer", "silver_layer", "gold_layer"}

# COMMAND ----------

identity = spark.sql("SELECT current_user() AS identity").first()["identity"]
print(f"Running as: {identity}")
print(f"Catalog:    {catalog}")

schemas = {row[0] for row in spark.sql(f"SHOW SCHEMAS IN {catalog}").collect()}
missing = REQUIRED_SCHEMAS - schemas
if missing:
    raise AssertionError(f"Missing schemas in {catalog}: {sorted(missing)}")
print(f"Schemas OK: {sorted(REQUIRED_SCHEMAS)}")

# COMMAND ----------

files = dbutils.fs.ls(landing_path)
if not files:
    raise AssertionError(f"No files found in landing path {landing_path}")
for f in files:
    print(f"Landing file: {f.name} ({f.size:,} bytes)")

print("SMOKE TEST PASSED")
