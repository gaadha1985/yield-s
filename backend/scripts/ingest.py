"""
Stage 1: ingest.py
Reads CSVs from data/raw/, ingests into DuckDB as main.raw_invoices,
normalises discount_pct, writes data_profile.json manifest.
"""
import json
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
DB_PATH   = BASE_DIR / "pricing.duckdb"
DATA_DIR  = BASE_DIR / "data" / "raw"
ARTIFACTS = BASE_DIR / "artifacts"
MANIFESTS = ARTIFACTS / "manifests"

REQUIRED_COLS = {
    "order_id", "customer_id", "product_id",
    "list_price", "discount_pct", "freight_charge", "payment_terms"
}

def column_map_path() -> Path:
    """Locate wizard mapping file regardless of PIPELINE_BASE_DIR layout."""
    candidates = [
        BASE_DIR / "scripts" / "column_map.json",
        Path(__file__).parent / "column_map.json",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def find_csv() -> Path:
    """Return the most recently modified CSV in data/raw/."""
    # Check for a column_map.json pointing to a specific file
    col_map_path = column_map_path()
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

    col_map_path = column_map_path()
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
    df["list_price"]     = pd.to_numeric(df["list_price"], errors="coerce").fillna(0.0)
    df["discount_pct"]   = pd.to_numeric(df["discount_pct"], errors="coerce").fillna(0.0)
    df["freight_charge"] = pd.to_numeric(df["freight_charge"], errors="coerce").fillna(0.0)

    # Ensure discount_pct is in decimal form (0.0 - 1.0)
    if df["discount_pct"].max() > 1.0:
        df["discount_pct"] = df["discount_pct"] / 100.0

    # ── Write to DuckDB ────────────────────────────────────────────
    con = None
    last_err = None
    for _ in range(8):
        try:
            con = duckdb.connect(str(DB_PATH))
            break
        except Exception as e:
            last_err = e
            # DuckDB can briefly report a conflicting lock if another process
            # just released a connection; retry a few times before failing.
            if "Conflicting lock" not in str(e):
                raise
            time.sleep(0.35)
    if con is None:
        raise RuntimeError(
            "Could not acquire DuckDB write lock. "
            "Close duplicate app/server instances and retry."
        ) from last_err
    con.execute("CREATE SCHEMA IF NOT EXISTS main")
    con.execute("DROP TABLE IF EXISTS main.raw_invoices")
    con.execute("CREATE TABLE main.raw_invoices AS SELECT * FROM df")
    
    row_count = con.execute("SELECT COUNT(*) FROM main.raw_invoices").fetchone()[0]
    con.close()

    # ── Write data profile manifest ────────────────────────────────
    manifest = {
        "stage": "ingest",
        "source_file": csv_path.name,
        "row_count": row_count,
        "columns": list(df.columns),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": round(time.monotonic() - t0, 2)
    }
    
    manifest_path = MANIFESTS / "data_profile.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    
    print(f"  Ingested {row_count:,} rows into main.raw_invoices")
    print(f"  Manifest written to {manifest_path}")

    return manifest


if __name__ == "__main__":
    try:
        ingest()
    except Exception as e:
        print(f"ERROR in ingest stage: {e}", file=sys.stderr)
        sys.exit(1)