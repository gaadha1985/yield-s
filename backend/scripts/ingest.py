"""
Stage 1: ingest.py
Reads CSVs from data/raw/, ingests into DuckDB as main.raw_invoices,
normalises discount_pct, writes data_profile.json manifest.
"""
import json
import os
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR  = Path(os.getenv("PIPELINE_BASE_DIR", Path(__file__).parent.parent)).resolve()
DB_PATH   = BASE_DIR / "pricing.duckdb"
DATA_DIR  = BASE_DIR / "data" / "raw"
ARTIFACTS = BASE_DIR / "artifacts"
MANIFESTS = ARTIFACTS / "manifests"

REQUIRED_COLS = {
    "order_id", "customer_id", "product_id",
    "list_price", "discount_pct", "freight_charge", "payment_terms"
}


def find_csv() -> Path:
    """Return the most recently modified CSV in data/raw/."""
    # Check for a column_map.json pointing to a specific file
    col_map_path = BASE_DIR / "scripts" / "column_map.json"
    if col_map_path.exists():
        col_map = json.loads(col_map_path.read_text())
        named = DATA_DIR / col_map.get("csv_filename", "")
        if named.exists():
            return named

    csvs = sorted(DATA_DIR.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not csvs:
        raise FileNotFoundError(f"No CSV files found in {DATA_DIR}")
    return csvs[0]


def apply_column_map(df: pd.DataFrame, col_map_path: Path) -> pd.DataFrame:
    """Rename columns according to the wizard's column_map.json if present."""
    if not col_map_path.exists():
        return df
    spec      = json.loads(col_map_path.read_text())
    col_map   = spec.get("column_map", {})      # {csv_col: pipeline_col}
    multiplier = spec.get("discount_multiplier", 1.0)

    df = df.rename(columns=col_map)

    # Apply discount multiplier (1.0 if already decimal, 0.01 if percentage like 10)
    if "discount_pct" in df.columns and multiplier != 1.0:
        df["discount_pct"] = df["discount_pct"] * multiplier

    return df


def ingest():
    t0 = time.monotonic()

    # ── Directories ────────────────────────────────────────────────
    for d in [DATA_DIR, MANIFESTS, ARTIFACTS / "charts",
              ARTIFACTS / "decks", ARTIFACTS / "models",
              ARTIFACTS / "parquet", ARTIFACTS / "narration"]:
        d.mkdir(parents=True, exist_ok=True)

    # ── Load CSV ───────────────────────────────────────────────────
    csv_path = find_csv()
    print(f"  Loading: {csv_path.name}")

    col_map_path = BASE_DIR / "scripts" / "column_map.json"
    df = pd.read_csv(csv_path, low_memory=False)
    df = apply_column_map(df, col_map_path)

    print(f"  Rows: {len(df):,}  Cols: {list(df.columns)}")

    # ── Validate required columns ──────────────────────────────────
    missing = REQUIRED_COLS - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing required columns: {missing}\n"
            f"Available: {list(df.columns)}\n"
            f"Tip: Use the Setup Wizard to map your columns."
        )

    # ── Normalise types ────────────────────────────────────────────
    df["list_price"]     = pd.to_numeric(df["list_price"],     errors="coerce").fillna(0.0)
    df["discount_pct"]   = pd.to_numeric(df["discount_pct"],   errors="coerce").fillna(0.0)
    df["freight_charge"] = pd.to_numeric(df["freight_charge"], errors="coerce").fillna(0.0)

    # Normalise discount: if median > 1, assume it's percentage-form (e.g. 10 = 10%)
    if df["discount_pct"].median() > 1:
        print("  Normalising discount_pct from percentage to decimal")
        df["discount_pct"] = df["discount_pct"] / 100.0

    df["discount_pct"]   = df["discount_pct"].clip(0, 1)
    df["payment_terms"]  = df["payment_terms"].astype(str).str.strip().str.upper()
    df["order_id"]       = df["order_id"].astype(str).str.strip()
    df["customer_id"]    = df["customer_id"].astype(str).str.strip()
    df["product_id"]     = df["product_id"].astype(str).str.strip()

    # ── Parse order_date if present ────────────────────────────────
    if "order_date" in df.columns:
        df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    else:
        df["order_date"] = pd.Timestamp("2023-01-01")

    # ── Write to DuckDB ────────────────────────────────────────────
    conn = duckdb.connect(str(DB_PATH))
    conn.execute("DROP TABLE IF EXISTS main.raw_invoices")
    conn.execute("CREATE TABLE main.raw_invoices AS SELECT * FROM df")
    row_count = conn.execute("SELECT COUNT(*) FROM main.raw_invoices").fetchone()[0]
    conn.close()
    print(f"  Ingested {row_count:,} rows → main.raw_invoices")

    # ── Profile manifest ───────────────────────────────────────────
    profile = {
        "csv_file":   csv_path.name,
        "row_count":  row_count,
        "columns":    list(df.columns),
        "dtypes":     {c: str(t) for c, t in df.dtypes.items()},
        "null_counts":{c: int(df[c].isna().sum()) for c in df.columns},
        "discount_range": {
            "min": float(df["discount_pct"].min()),
            "max": float(df["discount_pct"].max()),
            "mean": float(df["discount_pct"].mean()),
        },
        "elapsed_s":  round(time.monotonic() - t0, 2),
    }
    (MANIFESTS / "data_profile.json").write_text(json.dumps(profile, indent=2))
    print(f"  Profile manifest written — elapsed {profile['elapsed_s']}s")


if __name__ == "__main__":
    ingest()
