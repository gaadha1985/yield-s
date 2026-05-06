# Yield S — Win on Price. Everytime.

An AI-powered pricing intelligence command center for B2B manufacturers and sales teams.
Diagnose pricing leakage, score risky orders, and act on intelligent recommendations — all
in one fast, single-page app.

FastAPI backend + React 18 / Vite frontend with live pipeline control, waterfall analysis,
leakage scoring, model metrics, AI-generated insights, natural-language queries, and a
conversational setup wizard.

---

## Quick start

### Prerequisites
- **Python 3.10–3.13** (required for SciPy/sklearn binary wheels on macOS; Python 3.14+ may try to compile from source and fail without `gfortran`). On a Mac with only 3.14: `brew install python@3.12` then `export PATH="/opt/homebrew/opt/python@3.12/bin:$PATH"` before `./start.sh --dev`.
- Node.js 18+
- An Anthropic API key (Claude Sonnet 4.6 / Opus 4.7)

### 1. Configure
```bash
cd yield-s
cp .env.template .env
```

Edit `.env`:
```bash
ANTHROPIC_API_KEY=sk-ant-your-key-here
PIPELINE_BASE_DIR=/absolute/path/to/your/pricing-data   # optional; defaults to ./
```

### 2. Run in dev mode
```bash
chmod +x start.sh
./start.sh --dev
```

Opens:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000/docs

### 3. Upload your CSV and run the pipeline
1. Open the **Pipeline** page in the app
2. Drop your invoice CSV in the upload zone
3. Click **Run pipeline** — watch stages complete live
4. Explore results across Overview, Waterfall, Leakage Scores, Model Metrics, Insights
5. Download PPTX decks and Markdown reports from the Outputs page

---

## Docker deployment

```bash
./start.sh --docker
```

Starts two containers:
- `yield-s-backend` on port 8000 (uvicorn, 2 workers)
- `yield-s-frontend` on port 3000 (nginx with gzip + immutable asset cache)

```bash
docker compose logs -f          # live logs
./start.sh --stop               # stop containers
docker compose down -v          # stop + remove volumes
```

---

## Tech stack

| Layer      | Technology                                           |
|------------|------------------------------------------------------|
| Frontend   | React 18 + Vite, React Router v6, Recharts           |
| Styling    | Pure CSS with Yield S design tokens (no Tailwind)    |
| Icons      | Lucide React                                         |
| Backend    | Python FastAPI + Uvicorn                             |
| Database   | DuckDB (single-file OLAP)                            |
| ML/AI      | XGBoost, Scikit-learn, Statsmodels, SHAP             |
| AI Chat    | Anthropic SDK (Claude Sonnet 4.6 / Opus 4.7)         |
| Reports    | python-pptx (PowerPoint generation)                  |
| Infra      | Docker + Docker Compose                              |

---

## Project structure

```
yield-s/
├── backend/
│   ├── main.py              # FastAPI app — all API endpoints
│   ├── scripts/             # pipeline stages (ingest, waterfall, train, narrate, decks)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .dockerignore
├── frontend/
│   ├── public/assets/
│   │   └── yield-s-logo.png # gradient Y-arrow brand mark
│   ├── src/
│   │   ├── App.jsx          # routing + sidebar + topbar
│   │   ├── index.css        # Yield S design tokens (DM Sans, gradient palette)
│   │   ├── hooks/useApi.jsx # SWR-style fetcher with TTL cache + AbortController
│   │   └── pages/
│   │       ├── Overview.jsx       # KPIs, waterfall chart, segments
│   │       ├── Pipeline.jsx       # run control, stage tracker, CSV upload
│   │       ├── Waterfall.jsx      # full waterfall breakdown
│   │       ├── LeakageScores.jsx  # per-order score table + AI recommendations
│   │       ├── ModelMetrics.jsx   # XGBoost R², SHAP, OLS elasticity
│   │       ├── Insights.jsx       # AI-narrated findings (regenerable by focus)
│   │       ├── AIQuery.jsx        # natural-language SQL queries
│   │       ├── ReportWriter.jsx   # custom Markdown report writer
│   │       ├── SetupWizard.jsx    # conversational column-mapping wizard
│   │       └── Outputs.jsx        # download PPTX, charts, models, reports
│   ├── index.html
│   ├── vite.config.js       # manualChunks for recharts vendor split
│   ├── package.json
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .dockerignore
├── docker-compose.yml
├── .env.template
├── .gitignore
├── start.sh
└── README.md
```

---

## API reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET    | `/api/health` | Health check |
| GET    | `/api/kpis` | Top-level KPI metrics (cached, 20s) |
| GET    | `/api/waterfall` | Waterfall bucket averages and totals (cached) |
| GET    | `/api/leakage/top?limit=N` | Top N highest leakage score orders |
| GET    | `/api/leakage/by-segment` | Leakage breakdown by customer segment (cached) |
| GET    | `/api/leakage/by-payment-terms` | Leakage by payment terms (cached) |
| GET    | `/api/products/top-leakage?limit=N` | Top leaking products (cached) |
| GET    | `/api/insights` | AI-narrated executive insights |
| GET    | `/api/model/metrics` | XGBoost and OLS model metrics (cached) |
| GET    | `/api/outputs` | List all output files |
| GET    | `/api/outputs/download/{cat}/{file}` | Download an output file |
| POST   | `/api/pipeline/run` | Start pipeline (body: `{start_stage}`) |
| POST   | `/api/pipeline/reset` | Clear all outputs and reset |
| GET    | `/api/pipeline/status` | Live stage status + log |
| POST   | `/api/pipeline/fix-stage` | Stream AI-driven fix for a failed stage |
| POST   | `/api/upload-csv` | Upload a CSV file to data/raw/ |
| POST   | `/api/query/nl` | Translate natural-language → DuckDB SQL → results |
| POST   | `/api/explain` | Plain-English commentary for a chart |
| POST   | `/api/insights/regenerate` | Regenerate insights with a focus theme |
| POST   | `/api/outputs/generate-report` | Audience-tailored Markdown report |
| POST   | `/api/leakage/recommend/{order_id}` | AI commercial recommendation for an order |
| POST   | `/api/setup/wizard/start` | Start a column-mapping wizard session |
| POST   | `/api/setup/wizard/chat` | Continue the wizard conversation |

Full interactive docs at: http://localhost:8000/docs

All read endpoints return `Cache-Control` + `ETag` headers and an `X-Response-Time-ms`
header for at-a-glance latency observability.

---

## Design system

Yield S uses a single palette of CSS custom properties exposed in
[`frontend/src/index.css`](frontend/src/index.css):

| Token | Value | Usage |
|-------|-------|-------|
| `--ys-teal` | `#0FA87A` | Primary CTA, positive indicators, success |
| `--ys-blue` | `#3B6FD4` | Links, highlights, logo gradient |
| `--ys-navy` | `#0D1F3C` | Sidebar, headers, deep backgrounds |
| `--ys-navy-mid` | `#133058` | Card borders, nav hover |
| `--ys-risk-red` | `#DE4A4A` | Leakage, score bars, alerts |
| `--ys-warn-amber` | `#EFA020` | Freight adjustments, neutral risk |
| `--ys-bg` | `#F4F6FB` | Page background |
| `--ys-surface` | `#FFFFFF` | Card surface |
| `--ys-border` | `#E2E8F4` | Card / table borders |
| `--ys-text` | `#1A2B45` | Primary text |
| `--ys-muted` | `#7A8AA0` | Secondary text |
| `--ys-grad-brand` | `linear-gradient(135deg, #0FA87A 0%, #3B6FD4 100%)` | Sidebar header, primary buttons |
| `--ys-grad-card` | `linear-gradient(180deg, #FFFFFF 0%, #F8FAFF 100%)` | KPI + content cards |

Typography: **DM Sans** (UI) + **DM Mono** (codes, IDs, timestamps).

---

## Performance

This build ships with several non-functional performance optimizations on top of the
feature set:

**Frontend**
- Route-level code splitting (`React.lazy` + `Suspense`) — initial bundle stays small
- Vite `manualChunks` splits `recharts`, `react-vendor`, and `lucide` into stable cacheable chunks
- `useApi` hook implements SWR-style TTL cache with `AbortController` cleanup and
  visibility-aware polling (no requests while the tab is backgrounded)
- `React.memo` / `useMemo` on hot lists (LeakageScores rows, Pipeline log)
- `<link rel="preload">` on the brand logo to kill first-paint flash

**Backend**
- `GZipMiddleware` on all responses
- Persistent read-only DuckDB connection (vs. open/close per request)
- 20s `TTLCache` on the seven hot read endpoints, busted on pipeline run/reset
- `asyncio.to_thread` around blocking DuckDB calls inside Anthropic streaming endpoints
- `Cache-Control` + `ETag` (derived from pipeline timestamp) → 304s when nothing changed
- `X-Response-Time-ms` header on every response

**Infra**
- `npm ci` + multi-stage frontend Docker build
- `uvicorn --workers 2` in the backend image
- nginx gzip, 30-day immutable cache on hashed assets, `client_max_body_size 50m` for CSV uploads
- Healthchecks on both services in `docker-compose.yml`

---

## Connecting to an existing pipeline run

If you already have a populated `pricing.duckdb`, point `PIPELINE_BASE_DIR` at that
directory. Yield S reads the database and manifest files directly — no need to re-run.

---

## Team access

For LAN access, expose the frontend port. For internet access, put both services behind
a reverse proxy (nginx / Caddy) with HTTPS. There is no built-in authentication — add
HTTP basic auth at the proxy layer for team use.
