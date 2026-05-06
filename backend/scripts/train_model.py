"""
Stage 6: train_model.py
Trains XGBoost price-response model, computes OLS log-log elasticity
by segment (KMeans k=4, HC3 robust SEs), writes leakage scores back
to waterfall_fact, saves model artifacts.
"""
import json
import pickle
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import LabelEncoder
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

warnings.filterwarnings("ignore")

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
DB_PATH   = BASE_DIR / "pricing.duckdb"
MODELS    = BASE_DIR / "artifacts" / "models"
MANIFESTS = BASE_DIR / "artifacts" / "manifests"


def build_features(conn) -> pd.DataFrame:
    print("  Building feature table…")
    df = conn.execute("""
        SELECT
            wf.order_id,
            wf.customer_id,
            wf.product_id,
            wf.pocket_price_pct                                           AS target,
            wf.discount_pct,
            wf.freight_absorption_amt / NULLIF(wf.list_price, 0)         AS freight_pct_of_list,
            wf.payment_terms_rate,
            wf.list_price,
            wf.order_date,
            -- Customer rolling features (90-day avg discount)
            AVG(wf.discount_pct) OVER (
                PARTITION BY wf.customer_id
                ORDER BY wf.order_date
                ROWS BETWEEN 89 PRECEDING AND 1 PRECEDING
            )                                                             AS cust_avg_disc_90d,
            -- Customer order count (365-day)
            COUNT(*) OVER (
                PARTITION BY wf.customer_id
                ORDER BY wf.order_date
                ROWS BETWEEN 364 PRECEDING AND 1 PRECEDING
            )                                                             AS cust_order_count_365d,
            -- Product aggregates
            AVG(wf.pocket_price_pct) OVER (PARTITION BY wf.product_id)   AS prod_avg_pocket_pct,
            STDDEV(wf.discount_pct)  OVER (PARTITION BY wf.product_id)   AS prod_disc_stddev,
            -- Calendar
            EXTRACT(MONTH   FROM wf.order_date)                          AS order_month,
            EXTRACT(QUARTER FROM wf.order_date)                          AS order_quarter,
            -- Interaction
            wf.discount_pct * wf.payment_terms_rate                      AS disc_x_terms
        FROM main.waterfall_fact wf
        WHERE wf.pocket_price_pct IS NOT NULL
          AND wf.list_price > 0
        ORDER BY wf.order_date
    """).df()

    # Fill rolling NAs with global means
    for col in ["cust_avg_disc_90d", "cust_order_count_365d", "prod_disc_stddev"]:
        df[col] = df[col].fillna(df[col].median())

    print(f"  Feature table: {len(df):,} rows, {len(df.columns)} columns")
    return df


def train_xgboost(df: pd.DataFrame):
    try:
        import xgboost as xgb
    except ImportError:
        print("  XGBoost not installed — skipping model training")
        return None, None, {}

    print("  Training XGBoost model…")
    FEATURE_COLS = [
        "discount_pct", "freight_pct_of_list", "payment_terms_rate",
        "cust_avg_disc_90d", "cust_order_count_365d",
        "prod_avg_pocket_pct", "prod_disc_stddev",
        "order_month", "order_quarter", "disc_x_terms",
    ]

    X = df[FEATURE_COLS].fillna(0).values
    y = df["target"].values

    # Time-ordered split: 70 / 20 / 10
    n = len(X)
    i1, i2 = int(n * 0.70), int(n * 0.90)
    X_train, X_val, X_test = X[:i1], X[i1:i2], X[i2:]
    y_train, y_val, y_test = y[:i1], y[i1:i2], y[i2:]

    model = xgb.XGBRegressor(
        objective="reg:squarederror",
        n_estimators=400,
        learning_rate=0.05,
        max_depth=6,
        min_child_weight=10,
        subsample=0.8,
        colsample_bytree=0.8,
        tree_method="hist",
        early_stopping_rounds=20,
        eval_metric="rmse",
        verbosity=0,
    )
    model.fit(X_train, y_train,
              eval_set=[(X_val, y_val)],
              verbose=False)

    from sklearn.metrics import r2_score, mean_squared_error
    preds_val  = model.predict(X_val)
    preds_test = model.predict(X_test)
    metrics = {
        "r2_val":    round(float(r2_score(y_val,  preds_val)),  4),
        "rmse_val":  round(float(np.sqrt(mean_squared_error(y_val, preds_val))), 4),
        "r2_test":   round(float(r2_score(y_test, preds_test)), 4),
        "rmse_test": round(float(np.sqrt(mean_squared_error(y_test, preds_test))), 4),
        "best_iteration": int(model.best_iteration),
        "features":  FEATURE_COLS,
    }
    print(f"  XGBoost R²(test)={metrics['r2_test']}  RMSE(test)={metrics['rmse_test']}")

    # SHAP feature importance
    try:
        import shap
        explainer = shap.TreeExplainer(model)
        shap_vals = explainer.shap_values(X_test[:500])
        importance = {f: round(float(np.abs(shap_vals[:, i]).mean()), 6)
                      for i, f in enumerate(FEATURE_COLS)}
        metrics["shap_importance"] = dict(sorted(importance.items(), key=lambda x: -x[1]))
    except Exception:
        pass

    # Predict all rows for leakage scoring
    preds_all = model.predict(X)
    return model, preds_all, metrics


def compute_leakage_scores(df: pd.DataFrame, preds_all, conn):
    """
    Leakage score = percentile rank of (predicted - actual pocket_price_pct).
    High score → order is more under-priced than expected.
    """
    print("  Computing leakage scores…")
    gap = preds_all - df["target"].values
    pct_ranks = pd.Series(gap).rank(pct=True) * 100
    df["leakage_score"] = pct_ranks.round(1).values

    # Write back to waterfall_fact
    temp = df[["order_id", "leakage_score"]].copy()
    conn.execute("DROP TABLE IF EXISTS temp_scores")
    conn.execute("CREATE TABLE temp_scores AS SELECT * FROM temp")
    conn.execute("""
        UPDATE main.waterfall_fact AS wf
        SET leakage_score = ts.leakage_score
        FROM temp_scores ts
        WHERE wf.order_id = ts.order_id
    """)
    conn.execute("DROP TABLE IF EXISTS temp_scores")

    stats = {
        "mean":  round(float(df["leakage_score"].mean()), 2),
        "p50":   round(float(df["leakage_score"].quantile(0.5)), 2),
        "p90":   round(float(df["leakage_score"].quantile(0.9)), 2),
        "p99":   round(float(df["leakage_score"].quantile(0.99)), 2),
    }
    print(f"  Leakage scores written — mean={stats['mean']} P90={stats['p90']}")
    return stats


def ols_elasticity(df: pd.DataFrame):
    """Log-log OLS with KMeans(k=4) segmentation and HC3 robust SEs."""
    try:
        import statsmodels.api as sm
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return []

    print("  Computing OLS elasticity by segment…")
    results = []

    # KMeans segmentation on key features
    seg_features = ["discount_pct", "freight_pct_of_list", "payment_terms_rate"]
    Xseg = df[seg_features].fillna(0).values
    try:
        km = KMeans(n_clusters=4, random_state=42, n_init=10)
        segments = km.fit_predict(Xseg)
    except Exception:
        segments = np.zeros(len(df), dtype=int)

    for seg in range(4):
        mask = segments == seg
        sub  = df[mask].copy()
        if len(sub) < 50:
            continue
        sub = sub[(sub["target"] > 0) & (sub["discount_pct"] > 0)].copy()
        if len(sub) < 50:
            continue

        log_y = np.log(sub["target"].clip(1e-6, 1))
        log_x = np.log(sub["discount_pct"].clip(1e-6, 1))
        X_ols = sm.add_constant(log_x)

        try:
            ols = sm.OLS(log_y, X_ols).fit(cov_type="HC3")
            coef = ols.params.get("discount_pct", ols.params.iloc[-1])
            pval = ols.pvalues.get("discount_pct", ols.pvalues.iloc[-1])
            ci   = ols.conf_int().iloc[-1]
            results.append({
                "segment":       int(seg),
                "n":             int(len(sub)),
                "elasticity":    round(float(coef), 4),
                "p_value":       round(float(pval), 4),
                "r2":            round(float(ols.rsquared), 4),
                "conf_int_low":  round(float(ci[0]), 4),
                "conf_int_high": round(float(ci[1]), 4),
            })
        except Exception as e:
            print(f"    Segment {seg} OLS failed: {e}")

    print(f"  OLS elasticity: {len(results)} segments fitted")
    return results


def run():
    t0 = time.monotonic()
    MODELS.mkdir(parents=True, exist_ok=True)
    MANIFESTS.mkdir(parents=True, exist_ok=True)

    conn = duckdb.connect(str(DB_PATH))
    conn.execute("PRAGMA threads=4")

    df = build_features(conn)
    model, preds_all, xgb_metrics = train_xgboost(df)

    score_stats = {}
    if model is not None and preds_all is not None:
        score_stats = compute_leakage_scores(df, preds_all, conn)

        # Save model
        model.save_model(str(MODELS / "xgb_price_response.json"))
        with open(MODELS / "xgb_price_response.pkl", "wb") as f:
            pickle.dump(model, f)
        print("  Model saved: xgb_price_response.json + .pkl")
    else:
        # No model — use simple percentile rank of total_leakage_pct as fallback
        print("  Using fallback leakage scoring (no XGBoost)…")
        rows = conn.execute(
            "SELECT order_id, total_leakage_pct FROM main.waterfall_fact WHERE total_leakage_pct IS NOT NULL"
        ).df()
        rows["leakage_score"] = rows["total_leakage_pct"].rank(pct=True) * 100
        rows["leakage_score"] = rows["leakage_score"].round(1)
        conn.execute("DROP TABLE IF EXISTS temp_scores")
        conn.execute("CREATE TABLE temp_scores AS SELECT order_id, leakage_score FROM rows")
        conn.execute("""
            UPDATE main.waterfall_fact AS wf
            SET leakage_score = ts.leakage_score
            FROM temp_scores ts WHERE wf.order_id = ts.order_id
        """)
        conn.execute("DROP TABLE IF EXISTS temp_scores")
        score_stats = {
            "mean": round(float(rows["leakage_score"].mean()), 2),
            "p50":  50.0, "p90": 90.0, "p99": 99.0
        }
        print("  Fallback leakage scores written")

    ols_results = ols_elasticity(df)

    conn.close()

    manifest = {
        "xgb":                 xgb_metrics if xgb_metrics else {"note": "xgboost not available"},
        "leakage_score_stats": score_stats,
        "ols_segments":        ols_results,
        "elapsed_s":           round(time.monotonic() - t0, 2),
    }
    (MANIFESTS / "model_metrics.json").write_text(json.dumps(manifest, indent=2))
    print(f"  Model metrics manifest written — elapsed {manifest['elapsed_s']}s")


if __name__ == "__main__":
    run()
