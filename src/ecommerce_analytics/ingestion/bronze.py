"""Bronze-layer ingestion helpers.

Bronze keeps the source data as delivered: same 9 columns, no business rules.
It adds only audit columns and keeps any value that does not fit the expected
type in ``_rescued_data`` instead of dropping it.

Column types come from the dataset profiling report (docs/dataset_profile.md):
identifiers are integers (``category_id`` needs BIGINT), prices have at most two
decimals, and ``event_time`` is kept as the original text so Silver can parse it
and quarantine anything unparseable.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql import types as T

RESCUED_DATA_COLUMN = "_rescued_data"

SOURCE_SCHEMA = T.StructType(
    [
        T.StructField("event_time", T.StringType(), True),
        T.StructField("event_type", T.StringType(), True),
        T.StructField("product_id", T.LongType(), True),
        T.StructField("category_id", T.LongType(), True),
        T.StructField("category_code", T.StringType(), True),
        T.StructField("brand", T.StringType(), True),
        T.StructField("price", T.DecimalType(10, 2), True),
        T.StructField("user_id", T.LongType(), True),
        T.StructField("user_session", T.StringType(), True),
    ]
)

AUDIT_COLUMNS = ("source_file", "source_file_size", "created_at", "ingestion_timestamp")

_CSV_OPTIONS = {
    "header": "true",
    "encoding": "UTF-8",
    "mode": "PERMISSIVE",
    "rescuedDataColumn": RESCUED_DATA_COLUMN,
}

# Warn-only data quality checks: Bronze records problems but never drops rows.
BRONZE_EXPECTATIONS = {
    "event_time_present": "event_time IS NOT NULL",
    "event_type_known": "event_type IN ('view', 'cart', 'remove_from_cart', 'purchase')",
    "no_rescued_data": f"{RESCUED_DATA_COLUMN} IS NULL",
}


def schema_hints(schema: T.StructType = SOURCE_SCHEMA) -> str:
    """Return the schema as an Auto Loader ``cloudFiles.schemaHints`` string.

    Hints pin the type of every known column while still letting Auto Loader
    infer and add columns that appear in future files (schema evolution).
    """
    return ", ".join(f"{field.name} {field.dataType.simpleString()}" for field in schema.fields)


def autoloader_options() -> dict:
    """Auto Loader options for incremental CSV ingestion with schema evolution."""
    return {
        "cloudFiles.format": "csv",
        "cloudFiles.inferColumnTypes": "true",
        "cloudFiles.schemaHints": schema_hints(),
        "cloudFiles.schemaEvolutionMode": "addNewColumns",
        **_CSV_OPTIONS,
    }


def batch_reader_options() -> dict:
    """CSV options for the one-time historical backfill (batch read)."""
    return dict(_CSV_OPTIONS)


def add_audit_columns(df: DataFrame) -> DataFrame:
    """Add Bronze audit columns from the file metadata of the source reader.

    - ``source_file``: full path of the file the row came from
    - ``source_file_size``: size of that file in bytes
    - ``created_at``: when the source file was created in the landing zone
      (file modification time); the start point for freshness measurement
    - ``ingestion_timestamp``: when the pipeline ingested the row
    """
    return df.select(
        "*",
        F.col("_metadata.file_path").alias("source_file"),
        F.col("_metadata.file_size").alias("source_file_size"),
        F.col("_metadata.file_modification_time").alias("created_at"),
        F.current_timestamp().alias("ingestion_timestamp"),
    )


def before_holdout(df: DataFrame, holdout_start: str) -> DataFrame:
    """Keep rows that are not part of the held-out replay window.

    Rows with a missing ``event_time`` are kept (Bronze never drops data);
    ``event_time`` text compares correctly because its format is
    ``yyyy-MM-dd HH:mm:ss UTC``.
    """
    return df.where(F.coalesce(F.col("event_time") < F.lit(holdout_start), F.lit(True)))
