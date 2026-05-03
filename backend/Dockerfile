FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gcc g++ && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

RUN mkdir -p /pipeline/data/raw \
             /pipeline/artifacts/charts \
             /pipeline/artifacts/decks \
             /pipeline/artifacts/models \
             /pipeline/artifacts/parquet \
             /pipeline/artifacts/narration \
             /pipeline/artifacts/manifests \
             /pipeline/scripts \
             /pipeline/.claude/agents

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
