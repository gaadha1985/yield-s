"""
Stage 4: charts.py
Renders 5 chart PNGs directly from DuckDB views.
  01_waterfall.png      — avg pocket-price waterfall bar chart
  02_leakage_heatmap.png — customer × product leakage heatmap
  03_customer_scatter.png — customer pocket% vs revenue scatter
  04_product_margin.png  — top 15 products by leakage amount
  05_payment_terms_box.png — pocket% distribution by payment terms
"""
import time
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
DB_PATH   = BASE_DIR / "pricing.duckdb"
CHARTS    = BASE_DIR / "artifacts" / "charts"

NAVY   = "#133058"
TEAL   = "#0FA87A"
AMBER  = "#EFA020"
RED    = "#DE4A4A"
GREY   = "#888780"

plt.rcParams.update({
    "font.family":   "DejaVu Sans",
    "font.size":     10,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "figure.dpi":    150,
})


def get_conn():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    return conn


def chart_01_waterfall(conn):
    """Average pocket-price waterfall bar chart."""
    row = conn.execute("""
        SELECT
            AVG(list_price)              AS list_price,
            AVG(invoice_discount_amt)    AS discount,
            AVG(invoice_price)           AS invoice_price,
            AVG(freight_absorption_amt)  AS freight,
            AVG(payment_terms_adj_amt)   AS terms,
            AVG(pocket_price)            AS pocket
        FROM main.waterfall_fact
    """).fetchone()

    labels  = ["List price", "Inv. discount", "Invoice price", "Freight abs.", "Terms adj.", "Pocket price"]
    values  = [row[0], -row[1], row[2], -row[3], -row[4], row[5]]
    colors  = [NAVY, RED, "#3D7CC9", AMBER, AMBER, TEAL]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(labels, values, color=colors, width=0.6, edgecolor="white", linewidth=0.5)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"${abs(val):.2f}", ha="center", va="bottom", fontsize=8.5,
                color="#333")
    ax.set_ylabel("Average $ per order")
    ax.set_title("Pocket-Price Waterfall — Average Per Order", fontweight="bold", pad=14)
    ax.axhline(0, color="#ccc", linewidth=0.8)
    plt.tight_layout()
    out = CHARTS / "01_waterfall.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"  01_waterfall.png saved")


def chart_02_heatmap(conn):
    """Top-20 customer × top-20 product leakage heatmap."""
    df = conn.execute("""
        SELECT customer_id, product_id,
               ROUND(avg_leakage_pct, 1) AS leakage_pct
        FROM main.vw_leakage_summary
        ORDER BY leakage_pct DESC
        LIMIT 400
    """).df()

    if df.empty:
        print("  02_leakage_heatmap.png skipped — no data"); return

    top_cust = df.groupby("customer_id")["leakage_pct"].mean().nlargest(20).index.tolist()
    top_prod = df.groupby("product_id")["leakage_pct"].mean().nlargest(20).index.tolist()
    pivot = df[df.customer_id.isin(top_cust) & df.product_id.isin(top_prod)] \
              .pivot_table(index="customer_id", columns="product_id",
                           values="leakage_pct", aggfunc="mean") \
              .reindex(index=top_cust, columns=top_prod).fillna(0)

    fig, ax = plt.subplots(figsize=(12, 7))
    im = ax.imshow(pivot.values, cmap="RdYlGn_r", aspect="auto", vmin=0, vmax=25)
    ax.set_xticks(range(len(pivot.columns))); ax.set_xticklabels(pivot.columns, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(len(pivot.index)));   ax.set_yticklabels(pivot.index, fontsize=7)
    plt.colorbar(im, ax=ax, label="Leakage %")
    ax.set_title("Leakage Heatmap — Top 20 Customers × Top 20 Products", fontweight="bold", pad=14)
    plt.tight_layout()
    out = CHARTS / "02_leakage_heatmap.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"  02_leakage_heatmap.png saved")


def chart_03_scatter(conn):
    """Customer pocket% vs list revenue scatter."""
    df = conn.execute("""
        SELECT customer_id,
               avg_pocket_price_pct,
               total_list_revenue / 1e3 AS revenue_K
        FROM main.vw_customer_segment
        WHERE total_list_revenue > 0
        LIMIT 500
    """).df()

    if df.empty:
        print("  03_customer_scatter.png skipped"); return

    def seg_color(cid):
        if "ENT" in str(cid): return NAVY
        if "MID" in str(cid): return TEAL
        return GREY

    colors = df["customer_id"].map(seg_color)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(df["revenue_K"], df["avg_pocket_price_pct"],
               c=colors, alpha=0.6, s=40, edgecolors="white", linewidths=0.4)
    ax.set_xlabel("Total List Revenue ($K)")
    ax.set_ylabel("Avg Pocket Price %")
    ax.set_title("Customer Pocket Price vs Revenue", fontweight="bold", pad=14)
    legend = [mpatches.Patch(color=NAVY, label="Enterprise"),
              mpatches.Patch(color=TEAL, label="Mid-market"),
              mpatches.Patch(color=GREY, label="Small business")]
    ax.legend(handles=legend, fontsize=8)
    plt.tight_layout()
    out = CHARTS / "03_customer_scatter.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"  03_customer_scatter.png saved")


def chart_04_product(conn):
    """Top 15 products by leakage amount."""
    df = conn.execute("""
        SELECT product_id,
               ROUND(leakage_amt / 1e3, 1) AS leakage_K,
               ROUND(avg_leakage_pct, 1)   AS leakage_pct
        FROM main.vw_product_margin
        ORDER BY leakage_amt DESC
        LIMIT 15
    """).df()

    if df.empty:
        print("  04_product_margin.png skipped"); return

    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(df["product_id"][::-1], df["leakage_K"][::-1],
                   color=RED, alpha=0.85, edgecolor="white")
    for bar, pct in zip(bars, df["leakage_pct"][::-1]):
        ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                f"{pct}%", va="center", fontsize=8)
    ax.set_xlabel("Total Leakage ($K)")
    ax.set_title("Top 15 Products by Leakage Amount", fontweight="bold", pad=14)
    plt.tight_layout()
    out = CHARTS / "04_product_margin.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"  04_product_margin.png saved")


def chart_05_terms(conn):
    """Pocket% distribution by payment terms."""
    df = conn.execute("""
        SELECT payment_terms,
               pocket_price_pct * 100 AS pocket_pct
        FROM main.waterfall_fact
        WHERE payment_terms IS NOT NULL
          AND pocket_price_pct IS NOT NULL
        LIMIT 50000
    """).df()

    if df.empty:
        print("  05_payment_terms_box.png skipped"); return

    terms_order = ["COD", "NET30", "2/10NET30", "NET60", "NET90"]
    groups = {t: df[df["payment_terms"] == t]["pocket_pct"].dropna().values
              for t in terms_order if t in df["payment_terms"].values}
    if not groups:
        groups = {t: df[df["payment_terms"] == t]["pocket_pct"].dropna().values
                  for t in df["payment_terms"].unique()[:6]}

    fig, ax = plt.subplots(figsize=(8, 5))
    bp = ax.boxplot(list(groups.values()), labels=list(groups.keys()),
                    patch_artist=True, medianprops={"color": "white", "linewidth": 2})
    colors_list = [TEAL, NAVY, AMBER, "#3D7CC9", RED]
    for patch, color in zip(bp["boxes"], colors_list):
        patch.set_facecolor(color)
        patch.set_alpha(0.8)
    ax.set_ylabel("Pocket Price %")
    ax.set_title("Pocket Price Distribution by Payment Terms", fontweight="bold", pad=14)
    plt.tight_layout()
    out = CHARTS / "05_payment_terms_box.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"  05_payment_terms_box.png saved")


def run():
    t0 = time.monotonic()
    CHARTS.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    chart_01_waterfall(conn)
    chart_02_heatmap(conn)
    chart_03_scatter(conn)
    chart_04_product(conn)
    chart_05_terms(conn)
    conn.close()
    print(f"  All charts done — elapsed {round(time.monotonic()-t0, 1)}s")


if __name__ == "__main__":
    run()
