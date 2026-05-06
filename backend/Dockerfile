FROM python:3.13-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gcc g++ && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py .
COPY scripts ./scripts

RUN mkdir -p /pipeline/data/raw \
             /pipeline/artifacts/charts \
             /pipeline/artifacts/decks \
             /pipeline/artifacts/models \
             /pipeline/artifacts/parquet \
             /pipeline/artifacts/narration \
             /pipeline/artifacts/manifests \
             /pipeline/artifacts/reports \
             /pipeline/scripts

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
  CMD curl -fsS http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--no-access-log"]
