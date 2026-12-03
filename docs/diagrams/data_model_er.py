"""Generate the Gold star-schema ER diagram (Graphviz) from the information_schema export."""
import csv, html, sys
from collections import defaultdict

CSV = sys.argv[1]; OUT = sys.argv[2]
NAVY, TEAL, AMBER, CREAM, GREY, SLATE, DEEP, PLUM = "#10202F", "#1F9E92", "#F2A93B", "#F4F1EA", "#C3C0BB", "#5B6B7A", "#1B3147", "#954F72"

cols = defaultdict(list)
for r in csv.DictReader(open(CSV)):
    if r["table_schema"] == "gold_layer":
        cols[r["table_name"]].append((int(r["ordinal_position"]), r["column_name"], r["full_data_type"], r["is_nullable"]))

TABLES = {  # name: (kind, grain, extra header note)
    "fact_events": ("FACT", "1 row per deduplicated event (event_id)", "streaming table · AUTO CDC SCD1"),
    "dim_date": ("DIMENSION", "1 row per calendar day", "materialized view"),
    "dim_product": ("DIMENSION · SCD2", "1 row per product version", "materialized view"),
    "dim_product_scd2": ("SCD2 HISTORY", "1 row per product version", "streaming table · AUTO CDC SCD2"),
    "customer_metrics": ("CUSTOMER DIMENSION / MART", "1 row per customer (user_id)", "materialized view · column masks"),
    "product_performance": ("PRODUCT MART", "1 row per product (product_id)", "materialized view · row filter"),
    "agg_daily_kpis": ("AGGREGATE", "1 row per day", "materialized view"),
    "agg_hourly_kpis": ("AGGREGATE", "1 row per hour", "materialized view"),
    "data_freshness": ("OPERATIONS", "1 row per source file", "materialized view"),
}
HEADER = {"FACT": NAVY, "DIMENSION": TEAL, "DIMENSION · SCD2": TEAL, "SCD2 HISTORY": SLATE,
          "CUSTOMER DIMENSION / MART": TEAL, "PRODUCT MART": DEEP, "AGGREGATE": DEEP, "OPERATIONS": SLATE}

AUDIT = {"source_file", "source_file_created_at", "bronze_ingestion_timestamp", "gold_processed_at",
         "gold_refreshed_at", "latest_ingestion_timestamp", "latest_gold_load_timestamp",
         "file_created_at", "bronze_ingested_at", "gold_loaded_at"}
SCD = {"effective_from", "effective_to", "is_current", "__START_AT", "__END_AT"}
MARKS = {  # (table, column): badges
    ("fact_events", "event_id"): ["PK*"],
    ("fact_events", "date_key"): ["FK"], ("fact_events", "product_id"): ["FK", "BK"],
    ("fact_events", "user_id"): ["FK", "BK"], ("fact_events", "user_session"): ["DD"],
    ("dim_date", "date_key"): ["PK"],
    ("dim_product", "product_sk"): ["PK", "SK"], ("dim_product", "product_id"): ["BK"],
    ("dim_product_scd2", "product_id"): ["BK"],
    ("customer_metrics", "user_id"): ["PK", "BK", "MASK"], ("customer_metrics", "email"): ["MASK"],
    ("product_performance", "product_id"): ["PK", "BK"], ("product_performance", "product_sk"): ["FK"],
    ("product_performance", "category_level1"): ["RLS"],
    ("agg_daily_kpis", "date_key"): ["PK", "FK"],
}
BADGE = {"PK": (AMBER, NAVY), "PK*": (AMBER, NAVY), "FK": (TEAL, "#FFFFFF"), "SK": (NAVY, "#FFFFFF"),
         "BK": (GREY, NAVY), "MASK": (PLUM, "#FFFFFF"), "RLS": (PLUM, "#FFFFFF"),
         "AUDIT": (CREAM, SLATE), "SCD2": (CREAM, TEAL), "DD": (SLATE, "#FFFFFF")}

def badge(text):
    bg, fg = BADGE[text]
    return f'<FONT POINT-SIZE="8" COLOR="{fg}"><B> {html.escape(text)} </B></FONT>', bg

def label(t):
    kind, grain, note = TABLES[t]
    rows = [f'<TR><TD COLSPAN="3" BGCOLOR="{HEADER[kind]}" CELLPADDING="5">'
            f'<TABLE BORDER="0" CELLSPACING="0" CELLPADDING="1">'
            f'<TR><TD ALIGN="LEFT"><FONT COLOR="#FFFFFF" POINT-SIZE="13"><B>{t}</B></FONT></TD></TR>'
            f'<TR><TD ALIGN="LEFT"><FONT COLOR="{AMBER}" POINT-SIZE="8"><B>{kind}</B></FONT>'
            f'<FONT COLOR="#D9DEE3" POINT-SIZE="8">  ·  {html.escape(note)}</FONT></TD></TR>'
            f'<TR><TD ALIGN="LEFT"><FONT COLOR="#D9DEE3" POINT-SIZE="8"><I>grain: {html.escape(grain)}</I></FONT></TD></TR>'
            f'</TABLE></TD></TR>']
    for _, name, dtype, nullable in sorted(cols[t]):
        marks = list(MARKS.get((t, name), []))
        if name in AUDIT: marks.append("AUDIT")
        if name in SCD: marks.append("SCD2")
        cells = ""
        for m in marks:
            txt, bg = badge(m)
            cells += f'<TD BGCOLOR="{bg}" CELLPADDING="1" BORDER="0">{txt}</TD>'
        badges = (f'<TABLE BORDER="0" CELLSPACING="2" CELLPADDING="0"><TR>{cells}</TR></TABLE>'
                  if cells else " ")
        audit = name in AUDIT or name in SCD
        color = SLATE if audit else NAVY
        nn = " NOT NULL" if nullable == "NO" else ""
        bg = ' BGCOLOR="#FAF8F3"' if audit else ""
        rows.append(
            f'<TR><TD PORT="{name}_l" ALIGN="LEFT"{bg} CELLPADDING="3"><FONT COLOR="{color}" POINT-SIZE="10">'
            f'{"<I>" if audit else "<B>" if marks and not audit else ""}{html.escape(name)}'
            f'{"</I>" if audit else "</B>" if marks and not audit else ""}</FONT></TD>'
            f'<TD ALIGN="LEFT"{bg} CELLPADDING="3"><FONT COLOR="{SLATE}" POINT-SIZE="9">{html.escape(dtype)}{nn}</FONT></TD>'
            f'<TD PORT="{name}_r" ALIGN="LEFT"{bg}>{badges}</TD></TR>')
    return ('<<TABLE BORDER="1" COLOR="#C3C0BB" CELLBORDER="0" CELLSPACING="0" BGCOLOR="#FFFFFF">'
            + "".join(rows) + "</TABLE>>")

out = ['digraph G {', 'graph [rankdir=LR, bgcolor="#FFFFFF", fontname="Inter", pad=0.4, nodesep=0.45, ranksep=1.3, splines=spline,',
       f' label=<<FONT POINT-SIZE="22" COLOR="{NAVY}"><B>Gold layer data model: star schema</B></FONT><BR/>'
       f'<FONT POINT-SIZE="11" COLOR="{SLATE}">ecommerce_analytics_&lt;env&gt;.gold_layer · generated from Unity Catalog information_schema (staging, 2 Dec 2026)</FONT>>, labelloc=t];',
       'node [shape=plain, fontname="Inter"]; edge [fontname="Inter", fontsize=9, color="#5B6B7A", arrowsize=0.8];']
for t in TABLES:
    out.append(f'{t} [label={label(t)}];')
# rank layout: left marts/aggregates -> fact -> dimensions -> history
out.append('{rank=same; fact_events;}')
out.append('{rank=same; dim_date; dim_product; customer_metrics;}')
out.append('{rank=same; dim_product_scd2;}')
E = []
def edge(a, ac, b, bc, style, lbl, color=SLATE, extra=""):
    E.append(f'{a}:{ac}_r -> {b}:{bc}_l [style={style}, color="{color}", fontcolor="{color}", label=<{lbl}>, arrowhead=crow, arrowtail=none {extra}];')
edge("fact_events", "date_key", "dim_date", "date_key", "dashed", "N:1 logical FK<BR/>(tested IT-14)")
edge("fact_events", "product_id", "dim_product", "product_id", "dashed", "N:1 logical FK, SCD2 lookup:<BR/>event_ts within effective_from/to<BR/>(tested IT-16)")
edge("fact_events", "user_id", "customer_metrics", "user_id", "dashed", "N:1 logical FK")
out += E
out.append(f'agg_daily_kpis:date_key_r -> dim_date:date_key_l [style=bold, color="{TEAL}", fontcolor="{TEAL}", penwidth=2, label=<<B>declared FK</B><BR/>agg_daily_kpis_date_key_fk>, arrowhead=crow];')
out.append(f'product_performance:product_sk_r -> dim_product:product_sk_l [style=dashed, label=<N:1 logical FK<BR/>(current version)>, arrowhead=crow];')
out.append(f'dim_product -> dim_product_scd2 [dir=back, style=dotted, color="{SLATE}", fontcolor="{SLATE}", label=<derived: product_sk = sha2(product_id | __START_AT)<BR/>effective_from/to = __START_AT/__END_AT>, arrowtail=normal, arrowhead=none];')
for agg in ("agg_daily_kpis", "agg_hourly_kpis", "product_performance", "data_freshness"):
    out.append(f'{agg} -> fact_events [dir=back, style=dotted, color="{GREY}", arrowtail=normal, arrowhead=none, constraint=true];')
# legend
leg = [("PK", "primary key (declared, NOT NULL)"), ("PK*", "key enforced by AUTO CDC (event_id)"), ("SK", "surrogate key"),
       ("FK", "foreign key"), ("BK", "business / natural key"), ("DD", "degenerate dimension (session id kept in the fact)"), ("MASK", "column mask (PII)"), ("RLS", "row filter column"),
       ("AUDIT", "lineage / load audit column"), ("SCD2", "SCD Type 2 validity column")]
lrows = "".join(f'<TR><TD BGCOLOR="{BADGE[k][0]}"><FONT COLOR="{BADGE[k][1]}" POINT-SIZE="8"><B> {html.escape(k)} </B></FONT></TD><TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{NAVY}">{html.escape(v)}</FONT></TD></TR>' for k, v in leg)
lrows += (f'<TR><TD COLSPAN="2" ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{TEAL}"><B>━━ declared FK</B></FONT>'
          f'<FONT POINT-SIZE="9" COLOR="{SLATE}">   ┅┅ logical FK (enforced by tests)   ··· derived from</FONT></TD></TR>'
          f'<TR><TD COLSPAN="2" ALIGN="LEFT"><FONT POINT-SIZE="8" COLOR="{SLATE}"><I>Unity Catalog PK/FK constraints are informational (not enforced, no RELY);<BR ALIGN="LEFT"/>'
          f'referential integrity is enforced by integration tests IT-14, IT-16 and IT-24 on every run.</I></FONT><BR ALIGN="LEFT"/></TD></TR>')
out.append(f'legend [label=<<TABLE BORDER="1" COLOR="#C3C0BB" CELLBORDER="0" CELLSPACING="3" CELLPADDING="3"><TR><TD COLSPAN="2" ALIGN="LEFT"><FONT POINT-SIZE="11" COLOR="{NAVY}"><B>Legend</B></FONT></TD></TR>{lrows}</TABLE>>];')
out.append('{rank=same; legend; dim_product_scd2;}')
out.append('}')
open(OUT, "w").write("\n".join(out))
