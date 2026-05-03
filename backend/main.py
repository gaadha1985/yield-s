import os, json, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import duckdb
import pandas as pd
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import anthropic

load_dotenv()

app = FastAPI(title="PriceIQ API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

# If PIPELINE_BASE_DIR is set, use it; otherwise use the backend directory
_default_base = Path(__file__).parent
BASE_DIR  = Path(os.getenv("PIPELINE_BASE_DIR", str(_default_base))).resolve()
DB_PATH   = BASE_DIR / "pricing.duckdb"
ARTIFACTS = BASE_DIR / "artifacts"
DATA_DIR  = BASE_DIR / "data" / "raw"
AI_CLIENT = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

pipeline_state = {"status":"idle","current_stage":None,"stages":{},"started_at":None,"elapsed":0,"log":[]}
STAGE_ORDER = ["ingest","waterfall","views","charts","waterfall_deck","train_model","narrate","optimization_deck"]
wizard_sessions: dict = {}

# ── DB helpers ─────────────────────────────────────────────────────
def get_conn():
    if not DB_PATH.exists(): return None
    c = duckdb.connect(str(DB_PATH)); c.execute("PRAGMA threads=4"); return c

def safe_query(sql, params=None):
    c = get_conn()
    if not c: return []
    try:
        r = c.execute(sql, params).fetchall() if params else c.execute(sql).fetchall()
        c.close(); return r
    except: c.close(); return []

def safe_df(sql):
    c = get_conn()
    if not c: return pd.DataFrame()
    try: df = c.execute(sql).df(); c.close(); return df
    except: c.close(); return pd.DataFrame()

def table_exists(t):
    r = safe_query("SELECT COUNT(*) FROM information_schema.tables WHERE table_name=?",[t])
    return bool(r and r[0][0]>0)

def view_exists(v):
    r = safe_query("SELECT COUNT(*) FROM information_schema.views WHERE view_name=?",[v])
    return bool(r and r[0][0]>0)

def load_manifest(name):
    p = ARTIFACTS/"manifests"/f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else {}

def get_db_schema():
    c = get_conn()
    if not c: return "No database."
    try:
        tables = c.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='main'").fetchall()
        parts = []
        for (t,) in tables:
            try:
                cols = c.execute(f"SELECT column_name,data_type FROM information_schema.columns WHERE table_name='{t}' AND table_schema='main'").fetchall()
                cnt  = c.execute(f"SELECT COUNT(*) FROM main.{t}").fetchone()[0]
                parts.append(f"  {t} ({cnt} rows): " + ", ".join(f"{col}({dt})" for col,dt in cols))
            except: pass
        c.close()
        return "Tables:\n" + "\n".join(parts)
    except: c.close(); return "Schema unavailable."

# ── Pipeline runner ────────────────────────────────────────────────
STAGE_SCRIPTS = {
    "ingest":            ["python", str(BASE_DIR/"scripts"/"ingest.py")],
    "waterfall":         ["python", str(BASE_DIR/"scripts"/"waterfall_sql.py")],
    "views":             ["python","-c",f"import sys;sys.path.insert(0,'{BASE_DIR}');from scripts.waterfall_sql import create_views;create_views()"],
    "charts":            ["python", str(BASE_DIR/"scripts"/"charts.py")],
    "waterfall_deck":    ["python", str(BASE_DIR/"scripts"/"build_deck.py")],
    "train_model":       ["python", str(BASE_DIR/"scripts"/"train_model.py")],
    "narrate":           ["python", str(BASE_DIR/"scripts"/"narrate.py")],
    "optimization_deck": ["python", str(BASE_DIR/"scripts"/"build_optimization_deck.py")],
}

def run_pipeline_bg(start_stage="ingest"):
    pipeline_state.update(status="running",started_at=datetime.now(timezone.utc).isoformat(),log=[])
    start_idx = STAGE_ORDER.index(start_stage) if start_stage in STAGE_ORDER else 0
    t0 = time.monotonic()
    for stage in STAGE_ORDER[start_idx:]:
        pipeline_state["current_stage"] = stage
        pipeline_state["stages"][stage]  = {"status":"running","elapsed":0}
        pipeline_state["log"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Starting: {stage}")
        ts = time.monotonic()
        try:
            result = subprocess.run(STAGE_SCRIPTS[stage], capture_output=True, text=True, timeout=1800, cwd=str(BASE_DIR))
            elapsed = round(time.monotonic()-ts, 1)
            if result.returncode == 0:
                pipeline_state["stages"][stage] = {"status":"pass","elapsed":elapsed}
                pipeline_state["log"].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ {stage} ({elapsed}s)")
            else:
                pipeline_state["stages"][stage] = {"status":"fail","elapsed":elapsed,"error":result.stderr[-600:],"stdout":result.stdout[-200:]}
                pipeline_state["log"].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ {stage} FAILED\n{result.stderr[-300:]}")
                pipeline_state.update(status="failed",current_stage=None); return
        except Exception as e:
            pipeline_state["stages"][stage] = {"status":"fail","elapsed":0,"error":str(e)}
            pipeline_state.update(status="failed"); return
        pipeline_state["elapsed"] = round(time.monotonic()-t0, 1)
    pipeline_state.update(status="complete",current_stage=None,elapsed=round(time.monotonic()-t0,1))
    pipeline_state["log"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Pipeline complete")

# ── Standard routes ────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status":"ok","db":DB_PATH.exists(),"ai":bool(os.getenv("ANTHROPIC_API_KEY"))}

@app.get("/api/pipeline/status")
def pipeline_status():
    out = {}
    for s in STAGE_ORDER:
        out[s] = pipeline_state["stages"].get(s) or ({"status":"running","elapsed":0} if pipeline_state["current_stage"]==s else {"status":"pending","elapsed":0})
    return {**pipeline_state,"stages":out,"log":pipeline_state["log"][-40:]}

class RunRequest(BaseModel):
    start_stage: Optional[str] = "ingest"
    narrate_focus: Optional[str] = None

@app.post("/api/pipeline/run")
def run_pipeline(req: RunRequest, background_tasks: BackgroundTasks):
    if pipeline_state["status"] == "running": raise HTTPException(400,"Pipeline already running")
    pipeline_state["stages"] = {}; pipeline_state["log"] = []
    if req.narrate_focus: os.environ["NARRATE_FOCUS"] = req.narrate_focus
    background_tasks.add_task(run_pipeline_bg, req.start_stage)
    return {"message": f"Pipeline started from: {req.start_stage}"}

@app.post("/api/pipeline/reset")
def reset_pipeline():
    if pipeline_state["status"] == "running": raise HTTPException(400,"Cannot reset while running")
    for p in [DB_PATH,*list((ARTIFACTS/"charts").glob("*.png")),*list((ARTIFACTS/"decks").glob("*.pptx")),
              *list((ARTIFACTS/"models").glob("*")),*list((ARTIFACTS/"parquet").glob("*.parquet")),
              *list((ARTIFACTS/"narration").glob("*.json")),*list((ARTIFACTS/"manifests").glob("*.json"))]:
        try: p.unlink()
        except: pass
    pipeline_state.update(status="idle",current_stage=None,stages={},log=[],elapsed=0)
    return {"message":"Pipeline reset"}

@app.get("/api/kpis")
def get_kpis():
    if not table_exists("waterfall_fact"): return {"available":False}
    rows = safe_query("SELECT ROUND(SUM(list_price),2),ROUND(SUM(pocket_price),2),ROUND(AVG(total_leakage_pct)*100,2),COUNT(*),COUNT(DISTINCT customer_id),COUNT(DISTINCT product_id) FROM main.waterfall_fact")
    if not rows: return {"available":False}
    r = rows[0]; mm = load_manifest("model_metrics")
    return {"available":True,"total_list":r[0]or 0,"total_pocket":r[1]or 0,"leakage_dollars":round((r[0]or 0)-(r[1]or 0),2),"avg_leakage_pct":r[2]or 0,"total_orders":r[3]or 0,"customers":r[4]or 0,"products":r[5]or 0,"xgb_r2":mm.get("xgb",{}).get("r2_test"),"xgb_rmse":mm.get("xgb",{}).get("rmse_test")}

@app.get("/api/waterfall")
def get_waterfall():
    if not table_exists("waterfall_fact"): return {"available":False}
    rows = safe_query("SELECT ROUND(AVG(list_price),2),ROUND(AVG(invoice_discount_amt),2),ROUND(AVG(invoice_price),2),ROUND(AVG(freight_absorption_amt),2),ROUND(AVG(payment_terms_adj_amt),2),ROUND(AVG(pocket_price),2),ROUND(AVG(total_leakage_pct)*100,2),ROUND(SUM(list_price),2),ROUND(SUM(pocket_price),2),ROUND(SUM(invoice_discount_amt),2),ROUND(SUM(freight_absorption_amt),2),ROUND(SUM(payment_terms_adj_amt),2) FROM main.waterfall_fact")
    if not rows: return {"available":False}
    r = rows[0]
    return {"available":True,"avg":{"list_price":r[0],"invoice_discount":r[1],"invoice_price":r[2],"freight_absorption":r[3],"terms_adjustment":r[4],"pocket_price":r[5],"leakage_pct":r[6]},"totals":{"list":r[7],"pocket":r[8],"discount":r[9],"freight":r[10],"terms":r[11]}}

@app.get("/api/leakage/top")
def get_top_leakage(limit: int = 20):
    if not table_exists("waterfall_fact"): return {"available":False,"rows":[]}
    rows = safe_query(f"SELECT order_id,customer_id,product_id,payment_terms,ROUND(list_price,2),ROUND(pocket_price_pct*100,1),ROUND(total_leakage_pct*100,1),ROUND(leakage_score,0) FROM main.waterfall_fact WHERE leakage_score IS NOT NULL ORDER BY leakage_score DESC LIMIT {limit}")
    cols = ["order_id","customer_id","product_id","payment_terms","list_price","pocket_pct","leakage_pct","score"]
    return {"available":True,"rows":[dict(zip(cols,r)) for r in rows]}

@app.get("/api/leakage/by-segment")
def leakage_by_segment():
    if not view_exists("vw_customer_segment"): return {"available":False,"rows":[]}
    rows = safe_query("SELECT CASE WHEN customer_id LIKE 'CUST-ENT%' THEN 'Enterprise' WHEN customer_id LIKE 'CUST-MID%' THEN 'Mid-market' ELSE 'Small business' END AS seg,COUNT(*),ROUND(AVG(pocket_price_pct)*100,1),ROUND(AVG(total_leakage_amt/NULLIF(total_list_revenue,0))*100,1),ROUND(SUM(total_leakage_amt)/1e6,2) FROM main.vw_customer_segment GROUP BY 1 ORDER BY 4 DESC")
    cols = ["segment","customers","avg_pocket_pct","leakage_pct","leakage_M"]
    return {"available":True,"rows":[dict(zip(cols,r)) for r in rows]}

@app.get("/api/leakage/by-payment-terms")
def leakage_by_terms():
    if not table_exists("waterfall_fact"): return {"available":False,"rows":[]}
    rows = safe_query("SELECT payment_terms,COUNT(*),ROUND(AVG(pocket_price_pct)*100,1),ROUND(AVG(total_leakage_pct)*100,1),ROUND(AVG(leakage_score),1) FROM main.waterfall_fact WHERE payment_terms IS NOT NULL AND leakage_score IS NOT NULL GROUP BY payment_terms ORDER BY 4 DESC")
    cols = ["payment_terms","orders","avg_pocket_pct","avg_leakage_pct","avg_score"]
    return {"available":True,"rows":[dict(zip(cols,r)) for r in rows]}

@app.get("/api/products/top-leakage")
def top_leakage_products(limit: int = 15):
    if not view_exists("vw_product_margin"): return {"available":False,"rows":[]}
    rows = safe_query(f"SELECT product_id,ROUND(leakage_amt/1e3,1),ROUND(avg_pocket_price_pct*100,1),ROUND(leakage_pct*100,1),order_count FROM main.vw_product_margin ORDER BY leakage_amt DESC LIMIT {limit}")
    cols = ["product_id","leakage_K","pocket_pct","leakage_pct","order_count"]
    return {"available":True,"rows":[dict(zip(cols,r)) for r in rows]}

@app.get("/api/insights")
def get_insights():
    narr = ARTIFACTS/"narration"
    if not narr.exists(): return {"available":False,"versions":[],"current":[]}
    versions = []
    for v in sorted(narr.glob("insights*.json")):
        try:
            d = json.loads(v.read_text())
            versions.append({"file":v.name,"insights":d.get("insights",[]),"focus":d.get("focus","default"),"generated_at":d.get("generated_at","")})
        except: pass
    if not versions: return {"available":False,"versions":[],"current":[]}
    return {"available":True,"versions":versions,"current":versions[-1]["insights"]}

@app.get("/api/model/metrics")
def model_metrics():
    mm = load_manifest("model_metrics")
    return {"available":bool(mm),**mm} if mm else {"available":False}

@app.get("/api/outputs")
def list_outputs():
    files = []
    cats = [("deck",(ARTIFACTS/"decks").glob("*.pptx")),("chart",(ARTIFACTS/"charts").glob("*.png")),
            ("model",(ARTIFACTS/"models").glob("*.json")),("parquet",(ARTIFACTS/"parquet").glob("*.parquet")),
            ("report",((ARTIFACTS/"reports").glob("*.*") if (ARTIFACTS/"reports").exists() else []))]
    for cat, pattern in cats:
        for f in pattern:
            files.append({"name":f.name,"category":cat,"size_kb":round(f.stat().st_size/1024,1),"path":str(f.relative_to(BASE_DIR))})
    return {"files":sorted(files,key=lambda x:x["name"])}

@app.get("/api/outputs/download/{category}/{filename}")
def download_file(category: str, filename: str):
    safe_cats = {"deck":"decks","chart":"charts","model":"models","parquet":"parquet","report":"reports"}
    if category not in safe_cats: raise HTTPException(404,"Category not found")
    path = ARTIFACTS/safe_cats[category]/filename
    if not path.exists(): raise HTTPException(404,"File not found")
    return FileResponse(str(path), filename=filename)

@app.post("/api/upload-csv")
async def upload_csv(file: UploadFile = File(...)):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = DATA_DIR/file.filename; content = await file.read(); dest.write_bytes(content)
    return {"message":f"Uploaded {file.filename} ({len(content)//1024} KB)"}

# ══════════════════════════════════════════════════════════════════
# FEATURE 1 — Live AI Pipeline Repair
# ══════════════════════════════════════════════════════════════════
class FixRequest(BaseModel):
    stage: str

SCRIPT_NAME_MAP = {
    "waterfall":"waterfall_sql","views":"waterfall_sql","waterfall_deck":"build_deck",
    "optimization_deck":"build_optimization_deck","train_model":"train_model",
}

@app.post("/api/pipeline/fix-stage")
async def fix_stage(req: FixRequest):
    stage_info = pipeline_state["stages"].get(req.stage, {})
    if stage_info.get("status") != "fail":
        raise HTTPException(400, f"Stage '{req.stage}' has not failed")
    error_text  = stage_info.get("error","Unknown error")
    script_name = SCRIPT_NAME_MAP.get(req.stage, req.stage)
    script_path = BASE_DIR/"scripts"/f"{script_name}.py"
    script_text = script_path.read_text()[:3000] if script_path.exists() else "Script not found."
    table_sample = ""
    table_map = {"ingest":"raw_invoices","waterfall":"waterfall_fact","train_model":"waterfall_fact","narrate":"waterfall_fact"}
    if req.stage in table_map and table_exists(table_map[req.stage]):
        df = safe_df(f"SELECT * FROM main.{table_map[req.stage]} LIMIT 5")
        if not df.empty: table_sample = f"\nSample data:\n{df.to_string()}"
    prompt = f"""You are an expert Python/DuckDB data engineer fixing a broken pipeline stage.

Stage: {req.stage}
Error:
{error_text}

Script ({script_path.name}):
{script_text}

Database schema:
{get_db_schema()}
{table_sample}

Respond with:
## Diagnosis
2-3 sentences explaining the root cause.

## Fixed Script
```python
[complete fixed script]
```

## What Changed
Brief explanation of changes."""

    async def stream():
        full = ""
        try:
            with AI_CLIENT.messages.stream(model="claude-opus-4-5", max_tokens=4000,
                                            messages=[{"role":"user","content":prompt}]) as s:
                for text in s.text_stream:
                    full += text
                    yield f"data: {json.dumps({'chunk':text})}\n\n"
            if "```python" in full:
                code = full.split("```python")[1].split("```")[0].strip()
                if script_path.exists() and len(code) > 100:
                    script_path.rename(script_path.with_suffix(".py.bak"))
                    script_path.write_text(code)
                    yield f"data: {json.dumps({'chunk':f'\n\n✓ Script saved. Original backed up as .bak'})}\n\n"
            yield f"data: {json.dumps({'done':True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error':str(e)})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

# ══════════════════════════════════════════════════════════════════
# FEATURE 2 — Natural Language Data Queries
# ══════════════════════════════════════════════════════════════════
class NLQueryRequest(BaseModel):
    question: str

@app.post("/api/query/nl")
async def natural_language_query(req: NLQueryRequest):
    if not table_exists("waterfall_fact"):
        raise HTTPException(400,"Run the pipeline first.")
    prompt = f"""You are a DuckDB SQL expert. Translate this question into a DuckDB SQL query.

Schema:
{get_db_schema()}

Key facts:
- pocket_price_pct = pocket retained (0-1), total_leakage_pct = 1 - pocket_price_pct
- leakage_score = 0-100 percentile (100 = worst), discount_pct = decimal (0.1 = 10%)
- customer segments: CUST-ENT = Enterprise, CUST-MID = Mid-market, CUST-SMA = Small
- payment_terms: NET30, NET60, NET90, 2/10NET30, COD

Question: {req.question}

Respond ONLY with JSON (no markdown):
{{"sql":"SELECT ... FROM main.waterfall_fact ... LIMIT 100","explanation":"...","chart_type":"table"|"bar"|"line"|"number"}}"""
    try:
        resp = AI_CLIENT.messages.create(model="claude-sonnet-4-5",max_tokens=800,messages=[{"role":"user","content":prompt}])
        raw = resp.content[0].text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        parsed = json.loads(raw)
        c = get_conn()
        if not c: raise HTTPException(500,"Database not available")
        try:
            df = c.execute(parsed["sql"]).df(); c.close()
        except Exception as e:
            c.close()
            return {"success":False,"error":f"SQL error: {e}","sql":parsed.get("sql",""),"explanation":parsed.get("explanation","")}
        records = df.head(100).to_dict(orient="records")
        for rec in records:
            for k,v in rec.items():
                if hasattr(v,"item"): rec[k] = v.item()
        return {"success":True,"sql":parsed["sql"],"explanation":parsed.get("explanation",""),"chart_type":parsed.get("chart_type","table"),"columns":list(df.columns),"rows":records,"row_count":len(df)}
    except Exception as e:
        return {"success":False,"error":str(e),"sql":""}

# ══════════════════════════════════════════════════════════════════
# FEATURE 3 — AI Chart Commentary
# ══════════════════════════════════════════════════════════════════
class ExplainRequest(BaseModel):
    chart_type: str
    data: dict

@app.post("/api/explain")
async def explain_chart(req: ExplainRequest):
    kpis = get_kpis()
    ctx_map = {
        "waterfall":"Pocket-price waterfall showing list→pocket erosion through discounts, freight, terms.",
        "heatmap":"Customer × product leakage heatmap.",
        "leakage_table":"Highest leakage-scored orders from the XGBoost model.",
        "payment_terms":"Pocket price and leakage by payment terms type.",
        "segments":"Leakage breakdown by customer segment.",
        "model_metrics":"XGBoost and OLS model performance metrics.",
        "products":"Top products by total leakage amount.",
    }
    prompt = f"""You are a B2B pricing expert. Write 2-3 sentences of plain-English commentary for a business executive.

Chart: {ctx_map.get(req.chart_type,req.chart_type)}
Data: {json.dumps(req.data,default=str)[:1500]}
Context: {kpis.get('avg_leakage_pct','?')}% avg leakage across {kpis.get('total_orders','?')} orders.

Rules: Be specific with numbers. End with one action. Don't start with "This chart shows"."""
    try:
        resp = AI_CLIENT.messages.create(model="claude-sonnet-4-5",max_tokens=250,messages=[{"role":"user","content":prompt}])
        return {"commentary":resp.content[0].text.strip()}
    except Exception as e:
        return {"commentary":f"Commentary unavailable: {e}"}

# ══════════════════════════════════════════════════════════════════
# FEATURE 4 — Insight Regeneration
# ══════════════════════════════════════════════════════════════════
NARRATE_FOCUSES = {
    "default":       "Generate balanced executive insights covering the most important leakage drivers.",
    "quick_wins":    "Focus on changes that recover the most margin with least disruption. Prioritise fast wins.",
    "structural":    "Focus on deep structural pricing issues, systemic patterns, and long-term reforms.",
    "top_customers": "Focus on the top 10 highest-value customers — which are over-discounted and what to do.",
    "products":      "Focus on product-level pricing — categories with worst leakage and where to change guardrails.",
    "freight":       "Focus specifically on freight absorption and payment terms as leakage drivers.",
}

class RegenerateRequest(BaseModel):
    focus: str = "default"

@app.post("/api/insights/regenerate")
async def regenerate_insights(req: RegenerateRequest):
    if not table_exists("waterfall_fact"): raise HTTPException(400,"Run pipeline first.")
    rows = safe_query("SELECT ROUND(AVG(total_leakage_pct)*100,2),ROUND(SUM(list_price)/1e6,2),ROUND(SUM(pocket_price)/1e6,2),ROUND(AVG(invoice_discount_amt/NULLIF(list_price,0))*100,2),ROUND(AVG(freight_absorption_amt/NULLIF(list_price,0))*100,2),COUNT(*) FROM main.waterfall_fact")
    if not rows: raise HTTPException(500,"Could not read data")
    r = rows[0]
    seg_rows  = safe_query("SELECT CASE WHEN customer_id LIKE 'CUST-ENT%' THEN 'Enterprise' WHEN customer_id LIKE 'CUST-MID%' THEN 'Mid-market' ELSE 'Small business' END,ROUND(AVG(total_leakage_pct)*100,1),COUNT(*) FROM main.waterfall_fact GROUP BY 1")
    term_rows = safe_query("SELECT payment_terms,ROUND(AVG(total_leakage_pct)*100,1),COUNT(*) FROM main.waterfall_fact WHERE payment_terms IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
    mm = load_manifest("model_metrics")
    summary = {"avg_leakage_pct":r[0],"total_list_M":r[1],"total_pocket_M":r[2],"avg_discount_pct":r[3],"avg_freight_pct":r[4],"total_orders":r[5],"segments":[{"s":s[0],"l":s[1],"n":s[2]} for s in seg_rows],"terms":[{"t":t[0],"l":t[1],"n":t[2]} for t in term_rows],"model_r2":mm.get("xgb",{}).get("r2_test")}
    prompt = f"""{NARRATE_FOCUSES.get(req.focus,NARRATE_FOCUSES["default"])}

Data: {json.dumps(summary,indent=2)}

Generate 6 executive insights grounded in the numbers. Respond ONLY with JSON:
{{"insights":[{{"id":"INS-001","topic":"overall_leakage"|"customer_segment"|"product_category"|"discount_pattern"|"payment_terms"|"freight","headline":"Max 12 words","body":"2 sentences with numbers + one action."}}]}}"""
    try:
        resp = AI_CLIENT.messages.create(model="claude-opus-4-5",max_tokens=2000,messages=[{"role":"user","content":prompt}])
        raw = resp.content[0].text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        result = json.loads(raw)
        result["focus"] = req.focus
        result["generated_at"] = datetime.now(timezone.utc).isoformat()
        (ARTIFACTS/"narration").mkdir(parents=True,exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = ARTIFACTS/"narration"/f"insights_{req.focus}_{ts}.json"
        out.write_text(json.dumps(result,indent=2))
        return {"success":True,"focus":req.focus,"insights":result["insights"],"saved_as":out.name}
    except Exception as e:
        raise HTTPException(500,f"Regeneration failed: {e}")

# ══════════════════════════════════════════════════════════════════
# FEATURE 5 — Custom Report Writer
# ══════════════════════════════════════════════════════════════════
class ReportRequest(BaseModel):
    audience: str = "CFO"
    focus: str = "overview"
    customer_id: Optional[str] = None

@app.post("/api/outputs/generate-report")
async def generate_report(req: ReportRequest):
    if not table_exists("waterfall_fact"): raise HTTPException(400,"Run pipeline first.")
    kpis  = get_kpis()
    segs  = leakage_by_segment()
    terms = leakage_by_terms()
    mm    = model_metrics()
    ins   = get_insights()
    cust  = ""
    if req.customer_id:
        r = safe_query(f"SELECT ROUND(AVG(total_leakage_pct)*100,1),ROUND(AVG(pocket_price_pct)*100,1),COUNT(*),ROUND(SUM(list_price)/1e3,1),MAX(leakage_score) FROM main.waterfall_fact WHERE customer_id='{req.customer_id}'")
        if r and r[0][0] is not None:
            v=r[0]; cust=f"\nCustomer {req.customer_id}: leakage={v[0]}%, pocket={v[1]}%, orders={v[2]}, list=${v[3]}K, max_score={v[4]}"
    aud_inst = {"CFO":"Focus on dollar impact and margin recovery.","Sales team":"Focus on customers/products to prioritise. Be actionable.","Board":"High-level strategic summary, 3-4 points max.","Customer X":f"Focus on {req.customer_id}'s account, be diplomatic."}
    insights_text = "\n".join([f"- {i.get('headline','')}: {i.get('body','')}" for i in ins.get("current",[])[:6]])
    prompt = f"""Write a professional pricing analytics report in Markdown.

Audience: {req.audience} — {aud_inst.get(req.audience,aud_inst["CFO"])}
Focus: {req.focus}

Data:
- List revenue: ${kpis.get('total_list',0)/1e6:.1f}M  |  Pocket: ${kpis.get('total_pocket',0)/1e6:.1f}M
- Avg leakage: {kpis.get('avg_leakage_pct',0)}%  |  Total leakage: ${kpis.get('leakage_dollars',0)/1e6:.1f}M
- Orders: {kpis.get('total_orders',0):,}  |  Model R²: {mm.get('xgb',{}).get('r2_test','N/A')}
- Segments: {json.dumps(segs.get('rows',[]))}
- Terms: {json.dumps(terms.get('rows',[])[:4])}
{cust}

Insights:
{insights_text}

Include: Executive summary bullets, Key findings with numbers, Top 3 recommendations with impact, Next steps with owners."""
    try:
        resp = AI_CLIENT.messages.create(model="claude-opus-4-5",max_tokens=3000,messages=[{"role":"user","content":prompt}])
        report_md = resp.content[0].text.strip()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_dir = ARTIFACTS/"reports"; report_dir.mkdir(parents=True,exist_ok=True)
        safe_aud = req.audience.lower().replace(" ","_")
        report_path = report_dir/f"report_{safe_aud}_{req.focus}_{ts}.md"
        report_path.write_text(report_md)
        return {"success":True,"report":report_md,"saved_as":report_path.name}
    except Exception as e:
        raise HTTPException(500,f"Report generation failed: {e}")

# ══════════════════════════════════════════════════════════════════
# FEATURE 6 — Pricing Recommendation Engine
# ══════════════════════════════════════════════════════════════════
@app.post("/api/leakage/recommend/{order_id}")
async def recommend_for_order(order_id: str):
    rows = safe_query("SELECT wf.customer_id,wf.product_id,wf.payment_terms,ROUND(wf.list_price,2),ROUND(wf.pocket_price_pct*100,1),ROUND(wf.total_leakage_pct*100,1),ROUND(wf.leakage_score,0),ROUND(wf.discount_pct*100,1),ROUND(wf.freight_absorption_amt,2),ROUND(wf.payment_terms_adj_amt,2) FROM main.waterfall_fact wf WHERE wf.order_id=?",[order_id])
    if not rows: raise HTTPException(404,f"Order {order_id} not found")
    r = rows[0]; cid = r[0]
    hist  = safe_query(f"SELECT ROUND(AVG(discount_pct)*100,1),ROUND(AVG(pocket_price_pct)*100,1),COUNT(*),ROUND(SUM(list_price)/1e3,1),ROUND(AVG(total_leakage_pct)*100,1) FROM main.waterfall_fact WHERE customer_id='{cid}'")
    h = hist[0] if hist else [None]*5
    bench = safe_query(f"SELECT ROUND(AVG(pocket_price_pct)*100,1),ROUND(AVG(total_leakage_pct)*100,1) FROM main.waterfall_fact WHERE customer_id LIKE '{cid[:8]}%'")
    b = bench[0] if bench else [None,None]
    prompt = f"""You are a B2B pricing advisor. Provide a concrete commercial recommendation.

Order: {json.dumps({"order_id":order_id,"customer_id":r[0],"product_id":r[1],"payment_terms":r[2],"list_price":r[3],"pocket_pct":r[4],"leakage_pct":r[5],"leakage_score":r[6],"discount_pct":r[7],"freight_absorption":r[8],"terms_adjustment":r[9]})}
Customer history: {json.dumps({"avg_disc":h[0],"avg_pocket":h[1],"orders":h[2],"total_list_K":h[3],"avg_leakage":h[4]})}
Segment benchmark: {json.dumps({"avg_pocket":b[0],"avg_leakage":b[1]})}

Respond ONLY with JSON:
{{"summary":"One sentence on core issue","root_cause":"What drives leakage here","recommendation":"Specific action (e.g. cap at X%)","estimated_recovery":"Annual $ recovery estimate","priority":"high"|"medium"|"low","talking_points":["Point 1","Point 2","Point 3"]}}"""
    try:
        resp = AI_CLIENT.messages.create(model="claude-sonnet-4-5",max_tokens=600,messages=[{"role":"user","content":prompt}])
        raw = resp.content[0].text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        result = json.loads(raw)
        return {"success":True,"order_id":order_id,**result}
    except Exception as e:
        return {"success":False,"error":str(e),"order_id":order_id}

# ══════════════════════════════════════════════════════════════════
# FEATURE 7 — Conversational Setup Wizard
# ══════════════════════════════════════════════════════════════════
class WizardStart(BaseModel):
    csv_filename: str

class WizardMessage(BaseModel):
    session_id: str
    message: str

@app.post("/api/setup/wizard/start")
async def wizard_start(req: WizardStart):
    csv_path = DATA_DIR/req.csv_filename
    if not csv_path.exists(): raise HTTPException(404,f"CSV '{req.csv_filename}' not found in data/raw/")
    try:
        df = pd.read_csv(csv_path, nrows=5)
        headers = list(df.columns); sample = df.head(3).to_dict(orient="records"); dtypes = {c:str(t) for c,t in df.dtypes.items()}
    except Exception as e:
        raise HTTPException(400,f"Could not read CSV: {e}")
    session_id = f"wizard_{int(time.time())}"
    wizard_sessions[session_id] = {"csv_filename":req.csv_filename,"headers":headers,"sample":sample,"dtypes":dtypes,"history":[],"schema_map":{},"confirmed":False}
    system = f"""You are a PriceIQ setup assistant mapping CSV columns to pipeline fields.
CSV columns: {headers}  Sample: {json.dumps(sample)}  Types: {dtypes}
Required fields: order_id, customer_id, product_id, list_price, discount_pct, freight_charge, payment_terms
Make your best guess at the mapping and ask the user to confirm. Be friendly and brief."""
    resp = AI_CLIENT.messages.create(model="claude-sonnet-4-5",max_tokens=600,system=system,messages=[{"role":"user","content":f"I uploaded {req.csv_filename}. Please help me map my columns."}])
    reply = resp.content[0].text
    wizard_sessions[session_id]["history"] = [{"role":"user","content":f"I uploaded {req.csv_filename}. Please help me map my columns."},{"role":"assistant","content":reply}]
    return {"session_id":session_id,"reply":reply,"headers":headers}

@app.post("/api/setup/wizard/chat")
async def wizard_chat(req: WizardMessage):
    session = wizard_sessions.get(req.session_id)
    if not session: raise HTTPException(404,"Session not found. Start a new wizard session.")
    session["history"].append({"role":"user","content":req.message})
    system = f"""You are a PriceIQ setup assistant. CSV: {session['csv_filename']} Columns: {session['headers']}
Required: order_id, customer_id, product_id, list_price, discount_pct, freight_charge, payment_terms
When user confirms mapping, respond with:
<MAPPING_CONFIRMED>
{{"order_id":"col","customer_id":"col","product_id":"col","list_price":"col","discount_pct":"col","discount_is_decimal":true,"freight_charge":"col","payment_terms":"col"}}
</MAPPING_CONFIRMED>"""
    resp = AI_CLIENT.messages.create(model="claude-sonnet-4-5",max_tokens=600,system=system,messages=session["history"])
    reply = resp.content[0].text
    session["history"].append({"role":"assistant","content":reply})
    mapping_confirmed = None
    if "<MAPPING_CONFIRMED>" in reply:
        try:
            mj = reply.split("<MAPPING_CONFIRMED>")[1].split("</MAPPING_CONFIRMED>")[0].strip()
            mapping_confirmed = json.loads(mj)
            session["schema_map"] = mapping_confirmed; session["confirmed"] = True
            (BASE_DIR/"scripts").mkdir(parents=True,exist_ok=True)
            (BASE_DIR/"scripts"/"column_map.json").write_text(json.dumps({"column_map":{v:k for k,v in mapping_confirmed.items() if k!="discount_is_decimal"},"discount_multiplier":1.0 if mapping_confirmed.get("discount_is_decimal",True) else 0.01,"csv_filename":session["csv_filename"]},indent=2))
        except Exception as e:
            mapping_confirmed = {"error":str(e)}
    clean_reply = reply.replace("<MAPPING_CONFIRMED>","").replace("</MAPPING_CONFIRMED>","").strip() if mapping_confirmed else reply
    return {"reply":clean_reply,"mapping_confirmed":mapping_confirmed,"session_id":req.session_id}
