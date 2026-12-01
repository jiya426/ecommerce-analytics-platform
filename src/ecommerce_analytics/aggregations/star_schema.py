"""Star schema keys for the Gold layer (PDF Domain 4: table properties and constraints).

Primary keys are declared on the Gold dimensions and marts as informational
Unity Catalog constraints (``NOT NULL`` + ``PRIMARY KEY``). They document the grain
of each table for BI tools, Genie and the data model diagram; ``NOT NULL`` is
enforced by Delta; uniqueness is guaranteed by the transformation (each table is a
GROUP BY on its key) and verified by integration test IT-24.

Foreign keys: ``agg_daily_kpis.date_key -> dim_date.date_key`` is declared. It is safe
because ``agg_daily_kpis`` reads ``dim_date`` (a semi-join that changes no numbers), so the
pipeline always builds the parent first. Like all Unity Catalog PK/FK constraints it is
informational (not enforced, no RELY); referential integrity is enforced by the
integration tests (IT-14 fact date_key in dim_date, IT-16 fact product_id in dim_product,
IT-24 keys and constraints).

The fact table (an AUTO CDC streaming target) keeps its key ``event_id`` enforced by
AUTO CDC itself; changing its declared schema would force a full refresh of ~110M rows.
"""

from collections.abc import Mapping

from pyspark.sql import types as T

PRIMARY_KEYS = {
    "dim_date": ("date_key",),
    "dim_product": ("product_sk",),
    "customer_metrics": ("user_id",),
    "product_performance": ("product_id",),
    "agg_daily_kpis": ("date_key",),
}


# table -> ((column, parent table, parent column), ...)
FOREIGN_KEYS = {
    "agg_daily_kpis": (("date_key", "dim_date", "date_key"),),
}
GOLD_SCHEMA = "gold_layer"


def table_ddl(
    schema: T.StructType,
    table: str,
    masks: Mapping[str, str] | None = None,
    catalog: str | None = None,
) -> str:
    """SQL DDL for a pipeline table: all columns, NOT NULL on key columns, optional
    column masks, the PRIMARY KEY and any FOREIGN KEY constraints for ``table``."""
    masks = dict(masks or {})
    keys = PRIMARY_KEYS[table]
    names = schema.fieldNames()
    unknown = (set(masks) | set(keys)) - set(names)
    if unknown:
        raise ValueError(f"Columns not in schema of {table}: {sorted(unknown)}")
    columns = []
    for field in schema.fields:
        column = f"`{field.name}` {field.dataType.simpleString()}"
        if field.name in keys:
            column += " NOT NULL"
        if field.name in masks:
            column += f" MASK {masks[field.name]}"
        columns.append(column)
    key_list = ", ".join(f"`{k}`" for k in keys)
    columns.append(f"CONSTRAINT {table}_pk PRIMARY KEY ({key_list})")
    for column, parent, parent_column in FOREIGN_KEYS.get(table, ()):
        if catalog is None:
            raise ValueError(f"catalog is required for the foreign keys of {table}")
        columns.append(
            f"CONSTRAINT {table}_{column}_fk FOREIGN KEY (`{column}`) "
            f"REFERENCES {catalog}.{GOLD_SCHEMA}.{parent} (`{parent_column}`)"
        )
    return ", ".join(columns)
