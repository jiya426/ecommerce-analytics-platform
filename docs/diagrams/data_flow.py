"""Data flow diagram (top to bottom), same visual style as architecture_v2."""
import html
W, H = 1700, 1185
NAVY, TEAL, SLATE, AMBER = "#10202F", "#1F9E92", "#5B6B7A", "#F2A93B"
BLUE, ORANGE, GREEN, PURPLE, RED = "#2563B0", "#F08A24", "#2E9D5B", "#7B5EA7", "#C0504D"
o = []
def text(x, y, s, size=12, weight="normal", color=NAVY, anchor="start", italic=False):
    st = ' font-style="italic"' if italic else ""
    o.append(f'<text x="{x}" y="{y}" font-family="Inter" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{st}>{html.escape(s)}</text>')
def rrect(x, y, w, h, fill="#FFFFFF", stroke="#D5DCE4", r=10, dash=None, shadow=True, sw=1.3):
    f = ' filter="url(#sh)"' if shadow else ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{f}/>')
def card(x, y, w, h, title, lines=(), fill="#FFFFFF", stroke="#D5DCE4", dash=None, tsize=13.5, lsize=11):
    rrect(x, y, w, h, fill, stroke, dash=dash)
    cx = x + w / 2
    text(cx, y + 22, title, tsize, "bold", anchor="middle")
    for i, l in enumerate(lines):
        text(cx, y + 40 + i * 15, l, lsize, color="#33424F", anchor="middle")
def arrow(points, color=SLATE, dash=None, label=None, lx=None, ly=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    pts = " ".join(f"{a},{b}" for a, b in points)
    o.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.8"{d} marker-end="url(#a_{color[1:]})"/>')
    if label:
        text(lx, ly, label, 10.5, color=color, italic=True)
STAGE = {"Source": ("#FBE9DC", "#E0A47A"), "Landing": ("#DDE9F8", "#7FA3D6"), "Ingestion": ("#FCE4C8", "#D9893A"),
         "Bronze": ("#FCE4C8", "#D9893A"), "Silver": ("#ECECEC", "#9AA0A6"), "Gold": ("#FFF0C2", "#D6A624"),
         "Validate": ("#E8DDF0", "#9A7AB5"), "Consume": ("#E4EEE6", "#6BA35F")}
def stage(y, h, name):
    fill, stroke = STAGE[name]
    rrect(30, y, 120, h, fill, stroke, shadow=False)
    text(90, y + h / 2 + 5, name, 14, "bold", anchor="middle")

o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
defs = '<defs><filter id="sh" x="-10%" y="-10%" width="120%" height="140%"><feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#1B2A38" flood-opacity="0.10"/></filter>'
for c in (SLATE, BLUE, RED, PURPLE, GREEN, ORANGE):
    defs += f'<marker id="a_{c[1:]}" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto"><path d="M0,0 L9,4.5 L0,9 z" fill="{c}"/></marker>'
o.append(defs + "</defs>")
o.append(f'<rect width="{W}" height="{H}" fill="#F6F8FA"/>')
text(30, 36, "DATA FLOW: SOURCE TO INSIGHT (TOP TO BOTTOM)", 14, "bold", TEAL)
text(30, 66, "Two months of history plus an hour-by-hour replay move through Bronze, Silver and Gold", 24, "bold")

X0, X1 = 170, 1670          # content area
FULL = X1 - X0
def cols(n, gap=20):
    w = (FULL - gap * (n - 1)) / n
    return [(X0 + i * (w + gap), w) for i in range(n)]

# 1 Source
y = 90; h = 66; stage(y, h, "Source")
(a, aw), (b, bw) = cols(2)
card(a, y, aw, h, "2019-Oct.csv (Kaggle)", ["42,448,764 events · 5.7 GB"])
card(b, y, bw, h, "2019-Nov.csv (Kaggle)", ["67,501,979 events · 9.0 GB · includes the held-out day 2019-11-30"])
# 2 Landing
y2 = y + h + 40; h2 = 86; stage(y2, h2, "Landing")
(a2, aw2), (b2, bw2), (c2, cw2) = cols(3)
card(a2, y2, aw2, h2, "ADLS landing container", ["files read in place (no copy)", "external location el_ecommerce_landing", "events before 2019-11-30"], fill="#EEF4FC", stroke="#7FA3D6")
card(b2, y2, bw2, h2, "Replay harness (landing_replay)", ["2019-11-30 split into 24 hourly files", "volume landing_zone/pending/replay_hour=HH", "each orchestration run releases 1 hour → incoming/"], fill="#EEF4FC", stroke="#7FA3D6")
card(c2, y2, cw2, h2, "Quality probe (dev / staging only)", ["4 deliberately bad rows + new column promo_code", "written to incoming/ each run", "proves quarantine + schema evolution"], fill="#FFFFFF", stroke=PURPLE, dash="5,4")
arrow([(a + aw / 2, y + h), (a2 + aw2 / 2, y2)])
arrow([(b + bw * 0.3, y + h), (a2 + aw2 * 0.8, y2)])
arrow([(b + bw * 0.7, y + h), (b2 + bw2 / 2, y2)], label="held-out day", lx=b + bw * 0.7 + 6, ly=y + h + 24)
# 3 Ingestion
y3 = y2 + h2 + 40; h3 = 70; stage(y3, h3, "Ingestion")
(a3, aw3), (b3, bw3) = cols(2)
card(a3, y3, aw3, h3, "Flow 1: bronze_backfill_historical", ["batch CSV read · runs once · explicit schema · 1 Oct – 29 Nov 2019 in one load"], stroke="#D9893A")
card(b3, y3, bw3, h3, "Flow 2: bronze_incoming_stream (Auto Loader)", ["cloudFiles on incoming/ · checkpointed, exactly-once · schema hints + addNewColumns · _rescued_data"], stroke="#D9893A")
arrow([(a2 + aw2 / 2, y2 + h2), (a3 + aw3 / 2, y3)])
arrow([(b2 + bw2 / 2, y2 + h2), (b3 + bw3 * 0.35, y3)])
arrow([(c2 + cw2 / 2, y2 + h2), (b3 + bw3 * 0.75, y3)], PURPLE, "5,4")
# 4 Bronze
y4 = y3 + h3 + 40; h4 = 70; stage(y4, h4, "Bronze")
card(X0, y4, FULL, h4, "bronze_layer.events_raw (streaming table, append-only)", ["all source columns as delivered + audit columns source_file · source_file_size · created_at · ingestion_timestamp",
     "warn-only expectations (raw data is never dropped) · reconciled to the source row count on every run (IT-02)"], fill="#FDF0E1", stroke="#D9893A")
arrow([(a3 + aw3 / 2, y3 + h3), (a3 + aw3 / 2, y4)]); arrow([(b3 + bw3 / 2, y3 + h3), (b3 + bw3 / 2, y4)])
# 5 Silver
y5 = y4 + h4 + 40; h5 = 150; stage(y5, h5, "Silver")
sw = 380
card(X0, y5, sw, 64, "1 · Standardise (view)", ["parse event_time → UTC timestamp · event_id = sha2(key)", "category_level1 · is_* flags · UNKNOWN for missing values"], lsize=10.5)
card(X0, y5 + 84, sw, 66, "2 · Validate: 7 quality rules", ["time · type · product · category · user · price · rescued data", "expect_all_or_drop + 2 warning rules"], lsize=10.5, stroke=RED)
card(X0 + sw + 40, y5 + 84, 420, 66, "3 · silver_layer.events_cleaned", ["AUTO CDC SCD Type 1 on event_id → duplicates and replays removed", "108,353,375 rows (dev run) · 0 duplicates (IT-04)"], fill="#F2F2F2", stroke="#9AA0A6", lsize=10.5)
card(X1 - 420, y5 + 84, 420, 66, "Dead-letter queue: events_quarantine", ["failed rows kept with dq_failed_rules + quarantined_at", "alert if > 1% of new rows (pipeline_monitor)"], stroke=RED, lsize=10.5)
arrow([(X0 + FULL / 2, y4 + h4), (X0 + FULL / 2, y5 - 8), (X0 + sw / 2, y5 - 8), (X0 + sw / 2, y5)])
arrow([(X0 + sw / 2, y5 + 64), (X0 + sw / 2, y5 + 84)])
arrow([(X0 + sw, y5 + 117), (X0 + sw + 40, y5 + 117)], label="valid rows", lx=X0 + sw + 2, ly=y5 + 110)
arrow([(X0 + sw / 2 + 120, y5 + 84), (X0 + sw / 2 + 120, y5 + 74), (X1 - 210, y5 + 74), (X1 - 210, y5 + 84)], RED, label="failed rows", lx=X1 - 330, ly=y5 + 70)
# 6 Gold
y6 = y5 + h5 + 44; h6 = 182; stage(y6, h6, "Gold")
g = cols(4)
card(g[0][0], y6, g[0][1], 72, "fact_events", ["AUTO CDC SCD1 on event_id", "from the validated stream (same as Silver)"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(g[1][0], y6, g[1][1], 72, "dim_product_scd2 → dim_product", ["AUTO CDC SCD Type 2 on category / brand", "surrogate key product_sk · is_current"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(g[2][0], y6, g[2][1], 72, "dim_date", ["one row per day of the event range", "PK date_key"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(g[3][0], y6, g[3][1], 72, "Governance applied", ["apply_governance task creates filter + masks", "pipeline attaches them to Gold tables"], stroke=GREEN, lsize=10.5)
m = cols(4)
card(m[0][0], y6 + 110, m[0][1], 72, "agg_daily_kpis · agg_hourly_kpis", ["daily / hourly funnel and revenue", "FK agg_daily_kpis.date_key → dim_date"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(m[1][0], y6 + 110, m[1][1], 72, "data_freshness", ["file arrival → Bronze → Gold latency", "5-minute target per file"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(m[2][0], y6 + 110, m[2][1], 72, "customer_metrics", ["journey stage, funnel, revenue per customer", "masks: user_id (salted), email"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
card(m[3][0], y6 + 110, m[3][1], 72, "product_performance", ["conversion, revenue, sales velocity", "row filter: category per analyst group"], fill="#FFF7DC", stroke="#D6A624", lsize=10.5)
vx = X0 + sw / 2
arrow([(vx - 60, y5 + 150), (vx - 60, y6 - 14), (g[0][0] + g[0][1] / 2, y6 - 14), (g[0][0] + g[0][1] / 2, y6)], label="validated stream", lx=vx - 54, ly=y6 - 20)
arrow([(g[0][0] + g[0][1] / 2 + 40, y6 - 14), (g[1][0] + g[1][1] / 2, y6 - 14), (g[1][0] + g[1][1] / 2, y6)])
arrow([(g[3][0] + g[3][1] * 0.75, y6 + 72), (g[3][0] + g[3][1] * 0.75, y6 + 110)], GREEN, "5,4")
arrow([(g[3][0] + g[3][1] * 0.25, y6 + 72), (m[2][0] + m[2][1] * 0.7, y6 + 110)], GREEN, "5,4")
arrow([(g[2][0] + g[2][1] / 2, y6 + 92), (g[2][0] + g[2][1] / 2, y6 + 72)])
for i in range(3):
    arrow([(g[0][0] + g[0][1] * 0.5, y6 + 72), (g[0][0] + g[0][1] * 0.5, y6 + 92), (m[i][0] + m[i][1] * 0.4, y6 + 92), (m[i][0] + m[i][1] * 0.4, y6 + 110)])
arrow([(m[2][0] + m[2][1] * 0.4, y6 + 92), (m[3][0] + m[3][1] * 0.4, y6 + 92), (m[3][0] + m[3][1] * 0.4, y6 + 110)])
text(g[0][0] + g[0][1] * 0.5 + 6, y6 + 89, "aggregated from fact_events", 9.5, color=SLATE, italic=True)
# 7 Validate
y7 = y6 + h6 + 40; h7 = 72; stage(y7, h7, "Validate")
v = cols(3)
card(v[0][0], y7, v[0][1], h7, "integration_tests (24 checks, 23 in dev)", ["reconciliation · dedup · quarantine · schema evolution", "SCD2 · keys · masks · row filter · retention"], fill="#F4EEF8", stroke="#9A7AB5", lsize=10.5)
card(v[1][0], y7, v[1][1], h7, "pipeline_monitor", ["quarantine rate ≤ 1% (fail) · freshness ≤ 5 min (warn)", "history in governance.pipeline_monitoring_log"], fill="#F4EEF8", stroke="#9A7AB5", lsize=10.5)
card(v[2][0], y7, v[2][1], h7, "Alerts", ["job / pipeline failure e-mails", "audit log → Log Analytics → denied-access alert"], fill="#F4EEF8", stroke="#9A7AB5", lsize=10.5)
for i in range(3):
    arrow([(v[i][0] + v[i][1] / 2, y6 + h6), (v[i][0] + v[i][1] / 2, y7)], PURPLE, "4,3")
# 8 Consume
y8 = y7 + h7 + 40; h8 = 66; stage(y8, h8, "Consume")
c = cols(4)
card(c[0][0], y8, c[0][1], h8, "Analysts (SQL warehouse)", ["curated Gold · own category · PII masked"], fill="#EAF6E6", stroke="#6BA35F", lsize=10.5)
card(c[1][0], y8, c[1][1], h8, "Business viewers", ["daily / hourly KPI tables only"], fill="#EAF6E6", stroke="#6BA35F", lsize=10.5)
card(c[2][0], y8, c[2][1], h8, "Dashboards (planned)", ["business KPIs · real-time · resource usage"], stroke="#6BA35F", dash="5,4", lsize=10.5)
card(c[3][0], y8, c[3][1], h8, "Lineage & audit", ["Unity Catalog lineage · KQL audit queries"], fill="#EAF6E6", stroke="#6BA35F", lsize=10.5)
arrow([(X0 + FULL / 2, y7 + h7), (X0 + FULL / 2, y7 + h7 + 18)], SLATE)
for i in range(4):
    arrow([(X0 + FULL / 2, y7 + h7 + 18), (c[i][0] + c[i][1] / 2, y7 + h7 + 18), (c[i][0] + c[i][1] / 2, y8)])
text(30, H - 16, "Every hourly orchestration run repeats Landing (release) → Ingestion (Auto Loader) → Silver → Gold → Validate. Row counts from the dev run of 2 Dec 2026.", 10.5, color=SLATE, italic=True)
text(W - 30, H - 16, "v4c.ai · Confidential", 11, "bold", SLATE, "end")
o.append("</svg>")
open("docs/images/data_flow_diagram.svg", "w").write("\n".join(o))
