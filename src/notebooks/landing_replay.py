# Databricks notebook source
# MAGIC %md
# MAGIC # Landing replay (test harness for streaming and freshness)
# MAGIC The source data is historical (Oct-Nov 2019). To test incremental streaming
# MAGIC and the 5-minute freshness target with **real** data, one day is held out
# MAGIC of the Bronze backfill and released here, one hour of events per file.
# MAGIC
# MAGIC * `action=prepare`: split the held-out day from the source CSV into one
# MAGIC   folder per hour under `<volume>/pending/`. Idempotent: does nothing if
# MAGIC   the replay was already prepared.
# MAGIC * `action=release`: copy the next `hours_per_release` hour(s) into
# MAGIC   `<volume>/incoming/`, where Auto Loader picks them up. Copying (not moving)
# MAGIC   gives each released file a fresh creation time, so freshness is measured
# MAGIC   from the moment the file "arrives".
# MAGIC
# MAGIC Events are never altered or invented; every released row exists in the source.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql import types as T

for name, default in [
    ("action", "release"),
    ("hours_per_release", "1"),
    ("source_file", ""),
    ("volume_root", ""),
    ("holdout_start", "2019-11-30 00:00:00"),
    ("holdout_end", "2019-12-01 00:00:00"),
]:
    dbutils.widgets.text(name, default)

action = dbutils.widgets.get("action").strip().lower()
hours_per_release = int(dbutils.widgets.get("hours_per_release"))
source_file = dbutils.widgets.get("source_file").strip()
volume_root = dbutils.widgets.get("volume_root").strip().rstrip("/")
holdout_start = dbutils.widgets.get("holdout_start").strip()
holdout_end = dbutils.widgets.get("holdout_end").strip()

if action not in {"prepare", "release"}:
    raise ValueError(f"action must be 'prepare' or 'release', got {action!r}")
if not volume_root.startswith("/Volumes/"):
    raise ValueError(f"volume_root must be a Unity Catalog volume path, got {volume_root!r}")
if hours_per_release < 1:
    raise ValueError("hours_per_release must be >= 1")

PENDING = f"{volume_root}/pending"
INCOMING = f"{volume_root}/incoming"
SOURCE_COLUMNS = [
    "event_time", "event_type", "product_id", "category_id",
    "category_code", "brand", "price", "user_id", "user_session",
]


def path_exists(path):
    try:
        dbutils.fs.ls(path)
        return True
    except Exception as error:  # dbutils raises a generic exception for missing paths
        if "FileNotFoundException" in str(error) or "does not exist" in str(error):
            return False
        raise

# COMMAND ----------

if action == "prepare":
    if not source_file.startswith("abfss://"):
        raise ValueError(f"source_file must be an abfss:// path, got {source_file!r}")
    if path_exists(PENDING) or path_exists(INCOMING):
        print(f"Replay already prepared ({PENDING} or {INCOMING} exists); nothing to do.")
        dbutils.notebook.exit("ALREADY_PREPARED")
    as_text = T.StructType([T.StructField(c, T.StringType(), True) for c in SOURCE_COLUMNS])
    held_out = (
        spark.read.format("csv").option("header", "true").schema(as_text).load(source_file)
        .where((F.col("event_time") >= holdout_start) & (F.col("event_time") < holdout_end))
        .withColumn("replay_hour", F.substring("event_time", 12, 2))
    )
    (
        held_out.repartition("replay_hour")
        .write.mode("error")
        .partitionBy("replay_hour")
        .option("header", "true")
        .csv(PENDING)
    )
    hours = sorted(d.name for d in dbutils.fs.ls(PENDING) if d.name.startswith("replay_hour="))
    print(f"Prepared {len(hours)} hour folders in {PENDING}")
    print("Rows held out per hour:")
    held_out.groupBy("replay_hour").count().orderBy("replay_hour").show(24, truncate=False)

# COMMAND ----------

if action == "release":
    if not path_exists(PENDING):
        raise RuntimeError(f"{PENDING} not found; run with action=prepare first.")
    pending_hours = sorted(
        d for d in dbutils.fs.ls(PENDING) if d.name.startswith("replay_hour=")
    )
    if not pending_hours:
        print("Nothing left to release: all held-out hours are in incoming/.")
        dbutils.notebook.exit("NOTHING_TO_RELEASE")

    for hour_dir in pending_hours[:hours_per_release]:
        hour = hour_dir.name.rstrip("/").split("=")[1]
        csv_files = [f for f in dbutils.fs.ls(hour_dir.path) if f.name.endswith(".csv")]
        for index, csv_file in enumerate(csv_files):
            target = f"{INCOMING}/events_{holdout_start[:10]}_hour{hour}_{index:03d}.csv"
            dbutils.fs.cp(csv_file.path, target)
            print(f"Released {target} ({csv_file.size:,} bytes)")
        dbutils.fs.rm(hour_dir.path, recurse=True)

    remaining = len(pending_hours) - min(hours_per_release, len(pending_hours))
    print(f"Hours still pending: {remaining}")
