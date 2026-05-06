"""
Stage 2 & 3: waterfall_sql.py
Computes the 7-bucket McKinsey pocket-price waterfall in DuckDB SQL.
Also creates three analytical views used by charts and the dashboard.
"""
import json
import time
from pathlib import Path

import duckdb
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
DB_PATH   = BASE_DIR / "pricing.duckdb"
ARTIFACTS = BASE_DIR / "artifacts"
MANIFESTS = ARTIFACTS / "manifests"
PARQUET   = ARTIFACTS / "parquet"


PAYMENT_TERMS_SQL = """
    CASE payment_terms
        WHEN 'NET30'      THEN 0.000
        WHEN 'NET60'      THEN 0.005
        WHEN 'NET90'      THEN 0.012
        WHEN '2/10NET30'  THEN 0.020
        WHEN 'COD'        THEN -0.003
        ELSE 0.000
    END
"""


def compute_waterfall(conn):
    print("  Computing waterfall buckets…")
    conn.execute(f"""
        CREATE OR REPLACE TABLE main.waterfall_fact AS
        SELECT
            order_id,
            customer_id,
            product_id,
            payment_terms,

            -- Bucket 1: List price
            ROUND(list_price, 4)                                         AS list_price,

            -- Bucket 2: Invoice discount amount
            ROUND(list_price * discount_pct, 4)                          AS invoice_discount_amt,

            -- Bucket 3: Invoice price
            ROUND(list_price * (1.0 - discount_pct), 4)                  AS invoice_price,

            -- Bucket 4 & 5: Freight absorption
            ROUND(CASE WHEN freight_charge < 0 THEN ABS(freight_charge) ELSE 0.0 END, 4)
                                                                         AS freight_absorption_amt,

            -- Bucket 6: Payment terms adjustment (off-invoice)
            ROUND(list_price * ({PAYMENT_TERMS_SQL}), 4)                 AS payment_terms_adj_amt,

            -- Bucket 7: Pocket price
            ROUND(
                list_price * (1.0 - discount_pct)
                - CASE WHEN freight_charge < 0 THEN ABS(freight_charge) ELSE 0.0 END
                - list_price * ({PAYMENT_TERMS_SQL}),
                4
            )                                                            AS pocket_price,

            -- Derived KPIs
            ROUND(
                CASE WHEN list_price > 0 THEN
                    (list_price * (1.0 - discount_pct)
                     - CASE WHEN freight_charge < 0 THEN ABS(freight_charge) ELSE 0.0 END
                     - list_price * ({PAYMENT_TERMS_SQL}))
                    / list_price
                ELSE NULL END,
                6
            )                                                            AS pocket_price_pct,

            ROUND(
                CASE WHEN list_price > 0 THEN
                    1.0 - (
                        (list_price * (1.0 - discount_pct)
                         - CASE WHEN freight_charge < 0 THEN ABS(freight_charge) ELSE 0.0 END
                         - list_price * ({PAYMENT_TERMS_SQL}))
                        / list_price
                    )
                ELSE NULL END,
                6
            )                                                            AS total_leakage_pct,

            -- Placeholder for model leakage score (written back by train_model.py)
            CAST(NULL AS FLOAT)                                          AS leakage_score,

            -- Raw input fields kept for reference
            discount_pct,
            freight_charge,
            COALESCE(TRY_CAST(order_date AS DATE), CURRENT_DATE)         AS order_date,

            ({PAYMENT_TERMS_SQL})                                        AS payment_terms_rate

        FROM main.raw_invoices
        WHERE list_price > 0
    """)
    n = conn.execute("SELECT COUNT(*) FROM main.waterfall_fact").fetchone()[0]
    print(f"  waterfall_fact: {n:,} rows")
    return n


def create_views(conn=None):
    close = False
    if conn is None:
        conn = duckdb.connect(str(DB_PATH))
        close = True

    print("  Creating analytical views…")

    # View 1: Customer-level leakage summary
    conn.execute("""
        CREATE OR REPLACE VIEW main.vw_leakage_summary AS
        SELECT
            customer_id,
            product_id,
            COUNT(*)                              AS order_count,
            ROUND(AVG(list_price), 2)             AS avg_list_price,
            ROUND(AVG(pocket_price_pct) * 100, 2) AS avg_pocket_pct,
            ROUND(AVG(total_leakage_pct) * 100, 2)AS avg_leakage_pct,
            ROUND(SUM(list_price - pocket_price), 2) AS total_leakage_amt,
            ROUND(SUM(list_price), 2)             AS total_list_revenue
        FROM main.waterfall_fact
        GROUP BY customer_id, product_id
    """)

    # View 2: Customer-segment scatter data
    conn.execute("""
        CREATE OR REPLACE VIEW main.vw_customer_segment AS
        SELECT
            customer_id,
            COUNT(*)                              AS order_count,
            ROUND(AVG(pocket_price_pct) * 100, 2) AS avg_pocket_price_pct,
            ROUND(AVG(total_leakage_pct) * 100, 2)AS avg_leakage_pct,
            ROUND(SUM(list_price), 2)             AS total_list_revenue,
            ROUND(SUM(invoice_discount_amt), 2)   AS total_discount_amt,
            ROUND(SUM(freight_absorption_amt), 2) AS total_freight_amt,
            ROUND(SUM(list_price - pocket_price), 2) AS total_leakage_amt
        FROM main.waterfall_fact
        GROUP BY customer_id
    """)

    # View 3: Product-level margin ranking
    conn.execute("""
        CREATE OR REPLACE VIEW main.vw_product_margin AS
        SELECT
            product_id,
            COUNT(*)                              AS order_count,
            ROUND(AVG(list_price), 2)             AS avg_list_price,
            ROUND(AVG(pocket_price_pct) * 100, 2) AS avg_pocket_price_pct,
            ROUND(AVG(total_leakage_pct) * 100, 2)AS avg_leakage_pct,
            ROUND(SUM(list_price - pocket_price), 2) AS leakage_amt,
            ROUND(SUM(list_price), 2)             AS total_list_revenue,
            ROUND(AVG(invoice_discount_amt / NULLIF(list_price, 0)), 4) AS avg_disc_rate
        FROM main.waterfall_fact
        GROUP BY product_id
    """)

    print("  Views created: vw_leakage_summary, vw_customer_segment, vw_product_margin")
    if close:
        conn.close()


def export_parquet(conn):
    PARQUET.mkdir(parents=True, exist_ok=True)
    out = PARQUET / "waterfall_fact.parquet"
    conn.execute(f"COPY main.waterfall_fact TO '{out}' (FORMAT PARQUET)")
    size_mb = round(out.stat().st_size / 1e6, 1)
    print(f"  Parquet export: {out.name} ({size_mb} MB)")


def run():
    t0 = time.monotonic()
    MANIFESTS.mkdir(parents=True, exist_ok=True)

    conn = duckdb.connect(str(DB_PATH))
    conn.execute("PRAGMA threads=4")

    row_count = compute_waterfall(conn)
    create_views(conn)
    export_parquet(conn)

    # Summary stats for manifest
    stats = conn.execute("""
        SELECT
            ROUND(AVG(list_price), 2)              AS avg_list,
            ROUND(AVG(pocket_price_pct) * 100, 2)  AS avg_pocket_pct,
            ROUND(AVG(total_leakage_pct) * 100, 2) AS avg_leakage_pct,
            ROUND(SUM(list_price) / 1e6, 2)        AS total_list_M,
            ROUND(SUM(pocket_price) / 1e6, 2)      AS total_pocket_M,
            ROUND(SUM(invoice_discount_amt) / 1e6, 2) AS total_disc_M,
            ROUND(SUM(freight_absorption_amt) / 1e6, 2) AS total_freight_M,
            ROUND(SUM(payment_terms_adj_amt) / 1e6, 2) AS total_terms_M
        FROM main.waterfall_fact
    """).fetchone()

    conn.close()

    manifest = {
        "row_count":        row_count,
        "avg_list_price":   stats[0],
        "avg_pocket_pct":   stats[1],
        "avg_leakage_pct":  stats[2],
        "total_list_M":     stats[3],
        "total_pocket_M":   stats[4],
        "total_disc_M":     stats[5],
        "total_freight_M":  stats[6],
        "total_terms_M":    stats[7],
        "elapsed_s":        round(time.monotonic() - t0, 2),
    }
    (MANIFESTS / "leakage_summary.json").write_text(json.dumps(manifest, indent=2))
    print(f"  Manifest written — elapsed {manifest['elapsed_s']}s")


if __name__ == "__main__":
    run()
