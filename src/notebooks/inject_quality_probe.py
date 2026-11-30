# Databricks notebook source
# MAGIC %md
# MAGIC # Data quality and schema evolution probe (dev and staging only)
# MAGIC Writes one small CSV into the landing volume before the pipeline refresh.
# MAGIC The file contains **4 deliberately invalid rows** and **one extra column**
# MAGIC (`promo_code`) that the source schema does not have. The integration tests
# MAGIC then verify that:
# MAGIC * the pipeline did not fail on the new column (schema evolution),
# MAGIC * every invalid row reached `events_quarantine` with the expected rule names,
# MAGIC * no probe row reached Silver.
# MAGIC
# MAGIC Probe rows are identified by `user_session LIKE 'it-probe-<run_id>-%'`.
# MAGIC No valid synthetic row is written, so probe data can never reach Silver or Gold.
# MAGIC Disabled in prod (`enabled=false`).

# COMMAND ----------

for name, default in [("enabled", "false"), ("volume_root", ""), ("run_id", "")]:
    dbutils.widgets.text(name, default)

enabled = dbutils.widgets.get("enabled").strip().lower() == "true"
volume_root = dbutils.widgets.get("volume_root").strip().rstrip("/")
run_id = dbutils.widgets.get("run_id").strip()

if not enabled:
    print("Quality probe disabled for this environment.")
    dbutils.notebook.exit("SKIPPED")
if not volume_root.startswith("/Volumes/"):
    raise ValueError(f"volume_root must be a Unity Catalog volume path, got {volume_root!r}")
if not run_id.isdigit():
    raise ValueError(f"run_id must be the numeric job run id, got {run_id!r}")

# COMMAND ----------

HEADER = (
    "event_time,event_type,product_id,category_id,category_code,brand,price,"
    "user_id,user_session,promo_code"
)
PRODUCT = "1004237,2053013555631882655,electronics.smartphone,apple"
ROWS = [
    # case suffix          event_time                 type        price
    ("rescued_price", "2019-11-30 12:00:00 UTC", "purchase", "abc"),
    ("bad_time", "not-a-time", "view", "10.00"),
    ("bad_type", "2019-11-30 12:00:01 UTC", "refund", "10.00"),
    ("negative_price", "2019-11-30 12:00:02 UTC", "purchase", "-5.00"),
]

lines = [HEADER] + [
    f"{event_time},{event_type},{PRODUCT},{price},1,it-probe-{run_id}-{case},IT-PROBE"
    for case, event_time, event_type, price in ROWS
]
target = f"{volume_root}/incoming/it_probe_{run_id}.csv"
dbutils.fs.put(target, "\n".join(lines) + "\n", overwrite=False)
print(f"Wrote {len(ROWS)} probe rows to {target}")
