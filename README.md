# PriceIQ — B2B Pricing Analytics Dashboard

A deployable web application for the multi-agent pricing analytics pipeline.
FastAPI backend + React frontend with live pipeline control, waterfall analysis,
leakage scoring, model metrics, and AI-generated insights.

---

## Quick start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Your `pricing-analytics/` project directory (with `scripts/`, `data/`, etc.)
- An Anthropic API key

### 1. Clone / copy this folder

```bash
cd priceiq
cp .env.template .env
```

### 2. Edit `.env`

```bash
ANTHROPIC_API_KEY=sk-ant-your-key-here
PIPELINE_BASE_DIR=/absolute/path/to/pricing-analytics
```

### 3. Run in dev mode (recommended for first run)

```bash
chmod +x start.sh
./start.sh --dev
```

Opens:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000/docs

### 4. Upload your CSV and run the pipeline

1. Go to the **Pipeline** page in the app
2. Drop your CSV file in the upload zone (or use the one already in `data/raw/`)
3. Click **Run pipeline** — watch stages complete live
4. Explore results across Overview, Waterfall, Leakage Scores, Model Metrics, Insights
5. Download PPTX decks from the Outputs page

---

## Docker deployment (for team use)

```bash
./start.sh --docker
```

Starts two containers:
- `priceiq-backend` on port 8000
- `priceiq-frontend` on port 3000

```bash
docker compose logs -f          # live logs
./start.sh --stop               # stop containers
docker compose down -v          # stop + remove volumes
```

---

## Project structure

```
priceiq/
├── backend/
│   ├── main.py           # FastAPI app — all API endpoints
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.js        # routing + sidebar
│   │   ├── index.css     # global styles (DM Sans, navy/teal theme)
│   │   ├── hooks/
│   │   │   └── useApi.js # data fetching hook
│   │   └── pages/
│   │       ├── Overview.js      # KPIs, waterfall chart, segments
│   │       ├── Pipeline.js      # run control, stage tracker, CSV upload
│   │       ├── Waterfall.js     # full waterfall breakdown
│   │       ├── LeakageScores.js # per-order score table
│   │       ├── ModelMetrics.js  # XGBoost R², SHAP, OLS elasticity
│   │       ├── Insights.js      # AI-narrated findings
│   │       └── Outputs.js       # download PPTX, charts, models
│   ├── public/index.html
│   ├── package.json
│   ├── Dockerfile
│   └── nginx.conf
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
| GET | `/api/health` | Health check |
| GET | `/api/kpis` | Top-level KPI metrics |
| GET | `/api/waterfall` | Waterfall bucket averages and totals |
| GET | `/api/leakage/top?limit=N` | Top N highest leakage score orders |
| GET | `/api/leakage/by-segment` | Leakage breakdown by customer segment |
| GET | `/api/leakage/by-payment-terms` | Leakage by payment terms |
| GET | `/api/products/top-leakage?limit=N` | Top leaking products |
| GET | `/api/insights` | AI-narrated executive insights |
| GET | `/api/model/metrics` | XGBoost and OLS model metrics |
| GET | `/api/outputs` | List all output files |
| GET | `/api/outputs/download/{cat}/{file}` | Download an output file |
| POST | `/api/pipeline/run` | Start pipeline (body: `{start_stage}`) |
| POST | `/api/pipeline/reset` | Clear all outputs and reset |
| GET | `/api/pipeline/status` | Live stage status + log |
| POST | `/api/upload-csv` | Upload a CSV file to data/raw/ |

Full interactive docs at: http://localhost:8000/docs

---

## Connecting to an existing pipeline run

If you've already run the pipeline and have a `pricing.duckdb` populated, just
point `PIPELINE_BASE_DIR` at that directory. The app reads the database and
manifest files directly — no need to re-run.

---

## Team access

For LAN access, change the frontend proxy in `docker-compose.yml` or expose
the backend port. For internet access, put both services behind a reverse proxy
(nginx / Caddy) with HTTPS. The app has no built-in authentication — add
HTTP basic auth at the proxy layer for team use.
