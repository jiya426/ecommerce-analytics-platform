"""Architecture diagram in the 'Employee Performance Tracker' reference style (cards, icons, tinted lanes)."""
import html
W, H = 1760, 1120
NAVY, TEAL, SLATE, AMBER = "#10202F", "#1F9E92", "#5B6B7A", "#F2A93B"
BLUE, ORANGE, GREEN, PURPLE, RED = "#2563B0", "#F08A24", "#2E9D5B", "#7B5EA7", "#C0504D"
o = []
def esc(s): return html.escape(s)
def text(x, y, s, size=12, weight="normal", color=NAVY, anchor="start", italic=False):
    st = ' font-style="italic"' if italic else ""
    o.append(f'<text x="{x}" y="{y}" font-family="Inter" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{st}>{esc(s)}</text>')
def rrect(x, y, w, h, fill="#FFFFFF", stroke="#D5DCE4", r=10, dash=None, shadow=True, sw=1.2):
    f = ' filter="url(#sh)"' if shadow else ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{f}/>')

# ---------- simple icons (generic shapes, no product logos)
def ic_db(x, y, c=BLUE, s=1.0):
    w, h = 26 * s, 30 * s
    o.append(f'<g transform="translate({x},{y})"><rect x="0" y="{5*s}" width="{w}" height="{h-10*s}" fill="{c}" opacity="0.85"/>'
             f'<ellipse cx="{w/2}" cy="{5*s}" rx="{w/2}" ry="{5*s}" fill="{c}"/><ellipse cx="{w/2}" cy="{5*s}" rx="{w/2-2}" ry="{4*s}" fill="#FFFFFF" opacity="0.35"/>'
             f'<ellipse cx="{w/2}" cy="{h-5*s}" rx="{w/2}" ry="{5*s}" fill="{c}"/><path d="M0,{14*s} a{w/2},{5*s} 0 0 0 {w},0" stroke="#FFFFFF" stroke-width="1.2" fill="none" opacity="0.6"/></g>')
def ic_file(x, y, c=SLATE):
    o.append(f'<g transform="translate({x},{y})"><path d="M0,0 h16 l7,7 v21 h-23 z" fill="#FFFFFF" stroke="{c}" stroke-width="1.6"/>'
             f'<path d="M16,0 v7 h7" fill="none" stroke="{c}" stroke-width="1.6"/>'
             + "".join(f'<line x1="4" y1="{11+i*5}" x2="19" y2="{11+i*5}" stroke="{c}" stroke-width="1.3"/>' for i in range(3)) + '</g>')
def ic_cloud(x, y, c=BLUE):
    o.append(f'<g transform="translate({x},{y})"><path d="M8,24 h20 a7,7 0 0 0 0,-14 a10,10 0 0 0 -19,-2 a8,8 0 0 0 -1,16 z" fill="{c}" opacity="0.9"/></g>')
def ic_gear(x, y, c=SLATE):
    teeth = "".join(f'<rect x="11" y="-1" width="6" height="7" fill="{c}" transform="rotate({a} 14 14)"/>' for a in range(0, 360, 45))
    o.append(f'<g transform="translate({x},{y})">{teeth}<circle cx="14" cy="14" r="9" fill="{c}"/><circle cx="14" cy="14" r="4" fill="#FFFFFF"/></g>')
def ic_shield(x, y, c=RED):
    o.append(f'<g transform="translate({x},{y})"><path d="M13,0 l13,5 v9 c0,9 -6,14 -13,17 c-7,-3 -13,-8 -13,-17 v-9 z" fill="{c}"/>'
             f'<path d="M7,15 l4,4 l8,-9" stroke="#FFFFFF" stroke-width="2.4" fill="none"/></g>')
def ic_lock(x, y, c=PURPLE):
    o.append(f'<g transform="translate({x},{y})"><path d="M6,12 v-4 a7,7 0 0 1 14,0 v4" stroke="{c}" stroke-width="2.6" fill="none"/>'
             f'<rect x="2" y="12" width="22" height="16" rx="3" fill="{c}"/><circle cx="13" cy="20" r="2.6" fill="#FFFFFF"/></g>')
def ic_chart(x, y, c=GREEN):
    o.append(f'<g transform="translate({x},{y})"><rect x="0" y="0" width="28" height="26" rx="4" fill="#FFFFFF" stroke="{c}" stroke-width="1.6"/>'
             f'<rect x="5" y="14" width="4" height="8" fill="{c}"/><rect x="12" y="9" width="4" height="13" fill="{c}"/><rect x="19" y="5" width="4" height="17" fill="{c}"/></g>')
def ic_term(x, y, c=NAVY):
    o.append(f'<g transform="translate({x},{y})"><rect x="0" y="0" width="30" height="24" rx="3" fill="{c}"/>'
             f'<path d="M5,7 l5,4 l-5,4" stroke="#FFFFFF" stroke-width="2" fill="none"/><line x1="13" y1="16" x2="22" y2="16" stroke="#FFFFFF" stroke-width="2"/></g>')
def ic_branch(x, y, c=ORANGE):
    o.append(f'<g transform="translate({x},{y})"><circle cx="6" cy="5" r="4" fill="{c}"/><circle cx="6" cy="25" r="4" fill="{c}"/><circle cx="22" cy="11" r="4" fill="{c}"/>'
             f'<line x1="6" y1="9" x2="6" y2="21" stroke="{c}" stroke-width="2.4"/><path d="M22,15 c0,6 -16,4 -16,10" stroke="{c}" stroke-width="2.4" fill="none"/></g>')
def ic_users(x, y, c=TEAL):
    o.append(f'<g transform="translate({x},{y})"><circle cx="10" cy="8" r="5" fill="{c}"/><path d="M1,26 a9,9 0 0 1 18,0 z" fill="{c}"/>'
             f'<circle cx="21" cy="10" r="4" fill="{c}" opacity="0.6"/><path d="M15,26 a7,7 0 0 1 14,0 z" fill="{c}" opacity="0.6"/></g>')
def ic_key(x, y, c=AMBER):
    o.append(f'<g transform="translate({x},{y})"><circle cx="8" cy="14" r="7" fill="none" stroke="{c}" stroke-width="3"/>'
             f'<line x1="14" y1="14" x2="28" y2="14" stroke="{c}" stroke-width="3"/><line x1="24" y1="14" x2="24" y2="20" stroke="{c}" stroke-width="3"/></g>')
def ic_clock(x, y, c=PURPLE):
    o.append(f'<g transform="translate({x},{y})"><circle cx="14" cy="14" r="12" fill="#FFFFFF" stroke="{c}" stroke-width="2.4"/>'
             f'<path d="M14,7 v7 l5,3" stroke="{c}" stroke-width="2.4" fill="none"/></g>')
ICON = {"db": ic_db, "file": ic_file, "cloud": ic_cloud, "gear": ic_gear, "shield": ic_shield, "lock": ic_lock,
        "chart": ic_chart, "term": ic_term, "branch": ic_branch, "users": ic_users, "key": ic_key, "clock": ic_clock}

def card(x, y, w, h, title, sub=None, bullets=(), icon=None, icolor=None, accent=None, dash=None, tsize=15, bsize=11.5, fill="#FFFFFF", bcolor=None):
    rrect(x, y, w, h, fill=fill, stroke=accent or "#D5DCE4", dash=dash)
    tx = x + 14
    if icon:
        args = (x + 12, y + 11) + ((icolor,) if icolor else ())
        ICON[icon](*args); tx = x + 50
    text(tx, y + 27, title, tsize, "bold")
    yy = y + 45
    if sub:
        text(tx, yy, sub, 11.5, color=SLATE); yy += 18
    for b in bullets:
        if not b.startswith("  "):
            o.append(f'<circle cx="{x+18}" cy="{yy-4}" r="2.6" fill="{bcolor or accent or BLUE}"/>')
        text(x + 27, yy, b.strip(), bsize, color="#24323F"); yy += 16.5

def lane(x, y, w, h, title, tint, hcolor=NAVY, strong=False, icon=None):
    rrect(x, y, w, h, fill="#FBFCFD", stroke="#E3E8EE", r=12, shadow=False)
    o.append(f'<path d="M{x+12},{y} h{w-24} a12,12 0 0 1 12,12 v34 h-{w} v-34 a12,12 0 0 1 12,-12 z" fill="{tint}"/>')
    if icon:
        ICON[icon](x + 18, y + 9, "#FFFFFF"); text(x + 56, y + 30, title, 17, "bold", "#FFFFFF" if strong else hcolor)
    else:
        text(x + w / 2, y + 30, title, 17, "bold", "#FFFFFF" if strong else hcolor, "middle")

def arrow(points, color=BLUE, dash=None, head=True, both=False, width=2):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = f' marker-end="url(#a_{color[1:]})"' if head else ""
    ms = f' marker-start="url(#s_{color[1:]})"' if both else ""
    pts = " ".join(f"{a},{b}" for a, b in points)
    o.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"{d}{m}{ms}/>')

o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
defs = '<defs><filter id="sh" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#1B2A38" flood-opacity="0.10"/></filter>'
for c in (BLUE, ORANGE, GREEN, PURPLE, SLATE):
    defs += (f'<marker id="a_{c[1:]}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
             f'<marker id="s_{c[1:]}" markerWidth="10" markerHeight="10" refX="2" refY="5" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="{c}"/></marker>')
o.append(defs + '</defs>')
o.append(f'<rect width="{W}" height="{H}" fill="#F6F8FA"/>')
text(40, 46, "E-Commerce Analytics Platform: solution architecture", 26, "bold")
text(40, 72, "Azure Databricks lakehouse (Lakeflow, Unity Catalog), deployed from GitHub with Databricks Asset Bundles", 14, color=SLATE)

# ---------------- lanes
TOP = 100
lane(30, TOP, 255, 760, "Data Sources", "#FBE9DC")
lane(300, TOP, 300, 760, "Storage & Landing Layer", "#DDE9F8")
lane(615, TOP, 820, 760, "E-Commerce Lakehouse (Azure Databricks)", TEAL, strong=True, icon="gear")
lane(1450, TOP, 280, 760, "Consumption", "#E4EEE6")

# Sources
card(45, 160, 225, 150, "Kaggle dataset", "eCommerce behavior data", ["multi-category store", "Oct–Nov 2019", "109,950,743 events", "0 malformed rows"], icon="file", icolor=ORANGE, accent=None, bcolor=ORANGE)
card(45, 325, 225, 82, "2019-Oct.csv", "42.4M rows · 5.7 GB", icon="file", icolor=SLATE)
card(45, 420, 225, 82, "2019-Nov.csv", "67.5M rows · 9.0 GB", icon="file", icolor=SLATE)
card(45, 520, 225, 128, "Dataset profiling", "one-off job", ["130,750 duplicate events", "32% missing category", "→ design decisions D1–D12"], icon="chart", icolor=ORANGE, dash="5,4", bcolor=ORANGE)

# Storage & landing
card(315, 160, 270, 150, "ADLS Gen2", "sanvidatabricks (HNS, private)", ["landing · source files", "lakehouse-dev / -staging / -prod", "managed identity access", "(access connector)"], icon="cloud", icolor=BLUE)
card(315, 325, 270, 150, "Landing zone volume", "<catalog>.bronze_layer.landing_zone", ["pending/replay_hour=00…23", "incoming/ (new files)", "one volume per environment"], icon="db", icolor=BLUE)
card(315, 490, 270, 158, "Replay harness", "job: landing_replay", ["holds out 2019-11-30", "releases 1 hour per run", "= real streaming arrivals", "+ quality probe (bad rows,", "  new column)"], icon="clock", icolor=PURPLE, dash="5,4", bcolor=PURPLE)

# Lakehouse: pipeline header card
card(635, 160, 780, 70, "Lakeflow Spark Declarative Pipeline: ecommerce-medallion-<env>", "serverless · triggered · streaming tables + materialized views · expectations · AUTO CDC", icon="gear", icolor=TEAL, tsize=15)
# medallion cards
bx, bw, by, bh = 635, 250, 252, 250
card(bx, by, bw, bh, "Bronze", "events_raw (append-only)", ["backfill flow (batch, once)", "Auto Loader flow (incoming/)", "schema hints + new columns", "_rescued_data", "audit: source_file,", "  created_at, ingestion_timestamp", "warn-only expectations"], icon="db", icolor="#C77D3A", accent="#E8B98A", bcolor="#C77D3A")
card(bx + 265, by, bw, bh, "Silver", "events_cleaned", ["parse UTC time, event_id", "7 quality rules", "failures → events_quarantine", "  (dead-letter queue)", "AUTO CDC SCD1 dedup", "108,353,375 rows (dev run)", "30-day time travel"], icon="db", icolor="#8D9396", accent="#C9CED3", bcolor="#8D9396")
card(bx + 530, by, bw, bh, "Gold (star schema)", "facts, dimensions, marts", ["fact_events", "dim_date · dim_product (SCD2, SK)", "customer_metrics (masked)", "product_performance (row filter)", "agg_daily / hourly_kpis", "PK/FK constraints", "data_freshness"], icon="db", icolor="#D6A624", accent="#EBCB6E", bcolor="#D6A624")
arrow([(bx + bw, by + 120), (bx + 265, by + 120)])
arrow([(bx + 265 + bw, by + 120), (bx + 530, by + 120)])
text(bx + 1032 - 520, by + 112, "", 1)

# orchestration + tests row
card(635, 520, 385, 128, "Orchestration job", "ecommerce-medallion-orchestration-<env>", ["apply_governance → land next hour →", "  refresh pipeline → integration tests", "  (24 checks) + pipeline_monitor", "hourly schedule (paused) · e-mail on failure"], icon="term", icolor=NAVY, bcolor=NAVY)
card(1030, 520, 385, 128, "Quality & performance", "measured, not assumed", ["quarantine rate ≤ 1% (monitor)", "freshness file → Gold (5-min target)", "OPTIMIZE + liquid clustering:", "  −57.5% latency, −94–99.8% files read"], icon="chart", icolor=GREEN, bcolor=GREEN)

# governance group (dashed, like the reference's shared component box)
rrect(630, 668, 790, 178, fill="#FFFFFF", stroke="#9AA9B8", dash="6,5", shadow=False)
text(648, 692, "Unity Catalog governance (one catalog per environment: ecommerce_analytics_dev · _staging · _prod)", 13, "bold", NAVY)
gw = 186
card(645, 705, gw, 128, "Access control", "6 groups, least privilege", ["owners · engineers", "automation (SP)", "analysts · viewers"], icon="users", icolor=TEAL, bcolor=TEAL, tsize=13.5, bsize=11)
card(645 + 194, 705, gw, 128, "Row & column", "security functions", ["category row filter", "mask_email", "mask_user_id (salted)"], icon="lock", icolor=PURPLE, bcolor=PURPLE, tsize=13.5, bsize=11)
card(645 + 388, 705, gw, 128, "Secrets & identity", "no secrets in code", ["Key Vault + scope", "OIDC for CI/CD", "managed identity"], icon="key", icolor=AMBER, bcolor=AMBER, tsize=13.5, bsize=11)
card(645 + 582, 705, gw, 128, "Audit & lineage", "Azure Monitor", ["UC audit → Log Analytics", "denied-access alert", "UC lineage"], icon="shield", icolor=RED, bcolor=RED, tsize=13.5, bsize=11)

# Consumption
card(1465, 160, 250, 120, "SQL warehouse", "Serverless Starter Warehouse", ["SQL Editor & BI queries", "Photon, auto-stop"], icon="term", icolor=GREEN, bcolor=GREEN)
card(1465, 295, 250, 128, "Analysts", "electronics / appliances", ["curated Gold tables", "own category only", "PII masked"], icon="users", icolor=GREEN, bcolor=GREEN)
card(1465, 438, 250, 100, "Business viewers", "KPI tables only", ["agg_daily_kpis", "agg_hourly_kpis"], icon="users", icolor=TEAL, bcolor=TEAL)
card(1465, 553, 250, 118, "Dashboards", "planned (Step 6)", ["business KPIs", "real-time freshness", "resource usage"], icon="chart", icolor=GREEN, dash="5,4", bcolor=GREEN)

# ---------------- CI/CD band (bottom)
CY = 880
rrect(30, CY, 1700, 190, fill="#FFF8F0", stroke="#F3C99A", r=12, shadow=False)
text(48, CY + 28, "CI/CD and environments: every staging / prod change goes through GitHub (no manual edits)", 15, "bold", "#8A4B10")
cw = 318
cx = [45, 382, 719, 1056, 1393]
card(cx[0], CY + 42, cw, 132, "GitHub repository", "trunk-based: main + feature/*", ["protected main, pull requests", "self-review + CI must pass", "Dependabot (grouped updates)"], icon="branch", icolor=ORANGE, bcolor=ORANGE, tsize=14)
card(cx[1], CY + 42, cw, 132, "CI: ci.yml", "on every pull request", ["ruff lint + format", "pytest unit tests", "bundle validate dev/staging/prod"], icon="term", icolor=ORANGE, bcolor=ORANGE, tsize=14)
card(cx[2], CY + 42, cw, 132, "CD: deploy.yml", "OIDC → service principal", ["merge to main → staging", "tag v*.*.* → prod (approval)", "deploy → smoke test → run"], icon="key", icolor=ORANGE, bcolor=ORANGE, tsize=14)
card(cx[3], CY + 42, cw, 132, "Databricks Asset Bundle", "databricks.yml + environments/", ["dev: development mode", "staging / prod: run_as SP", "1 pipeline + 5 jobs per env"], icon="file", icolor=ORANGE, bcolor=ORANGE, tsize=14)
card(cx[4], CY + 42, cw, 132, "Environments", "catalog + container per env", ["dev: developers build & test", "staging: CI deploys, tests run", "prod: tagged releases only"], icon="db", icolor=ORANGE, bcolor=ORANGE, tsize=14)
for i in range(4):
    arrow([(cx[i] + cw, CY + 108), (cx[i + 1], CY + 108)], ORANGE)

# ---------------- flows
arrow([(270, 235), (315, 235)])                                   # Kaggle -> ADLS
arrow([(450, 310), (450, 325)])                                   # ADLS -> volume
arrow([(585, 235), (612, 235), (612, 330), (635, 330)])            # ADLS (history) -> Bronze
arrow([(585, 400), (620, 400), (620, 360), (635, 360)])            # incoming -> Bronze
arrow([(450, 490), (450, 475)], PURPLE, "5,4")                     # replay -> volume
arrow([(1415, 377), (1440, 377), (1440, 220), (1465, 220)])        # Gold -> warehouse
arrow([(1440, 359), (1465, 359)])                                   # Gold -> analysts
arrow([(1440, 488), (1465, 488)])
arrow([(1440, 377), (1440, 488)], BLUE, head=False)
arrow([(827, 520), (827, 505)], NAVY if False else SLATE, "4,3")   # job -> pipeline
arrow([(1025, 668), (1025, 648)], GREEN, "5,4")                    # governance -> lakehouse
arrow([(1222, 668), (1222, 648)], GREEN, "5,4")
arrow([(1225, 880), (1225, 850)], ORANGE, "6,4")                   # CI/CD deploys lakehouse
text(1235, 870, "deploys", 11, color=ORANGE)

# legend
LX, LY = 1465, 690
rrect(LX, LY, 250, 150, fill="#FFFFFF", stroke="#D5DCE4")
text(LX + 14, LY + 24, "Legend", 13, "bold")
items = [(BLUE, None, "data flow"), (ORANGE, "6,4", "deployment (CI/CD)"), (GREEN, "5,4", "governance applied"), (PURPLE, "5,4", "test harness"), (SLATE, "4,3", "orchestration")]
for i, (c, d, lab) in enumerate(items):
    yy = LY + 46 + i * 19
    arrow([(LX + 14, yy - 4), (LX + 54, yy - 4)], c, d)
    text(LX + 64, yy, lab, 11.5, color="#24323F")
text(LX + 14, LY + 142, "dashed card = test harness / planned", 10.5, color=SLATE, italic=True)

text(40, H - 16, "All components, names and numbers verified against the repository and the dev / staging runs (2 Dec 2026). Generic icons; no product logos.", 10.5, color=SLATE, italic=True)
text(W - 40, H - 16, "v4c.ai · Confidential", 11, "bold", SLATE, "end")
o.append("</svg>")
open("docs/images/architecture_diagram.svg", "w").write("\n".join(o))
