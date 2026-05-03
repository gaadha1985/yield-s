"""
Stage 7: narrate.py
Calls the Anthropic API (Claude Opus) to generate 6 executive
insights grounded in the actual leakage numbers from the pipeline.
Writes artifacts/narration/insights.json.
"""
import json
import os
import time
from pathlib import Path

BASE_DIR  = Path(os.getenv("PIPELINE_BASE_DIR", Path(__file__).parent.parent)).resolve()
MANIFESTS = BASE_DIR / "artifacts" / "manifests"
NARRATION = BASE_DIR / "artifacts" / "narration"

INSIGHT_TOPICS = [
    "overall_leakage",
    "customer_segment",
    "product_category",
    "discount_pattern",
    "payment_terms",
    "freight",
]


def load_context() -> dict:
    """Pull key numbers from the leakage summary and model metrics manifests."""
    ctx = {}

    leak_path = MANIFESTS / "leakage_summary.json"
    if leak_path.exists():
        ctx["leakage"] = json.loads(leak_path.read_text())

    model_path = MANIFESTS / "model_metrics.json"
    if model_path.exists():
        ctx["model"] = json.loads(model_path.read_text())

    profile_path = MANIFESTS / "data_profile.json"
    if profile_path.exists():
        ctx["data"] = json.loads(profile_path.read_text())

    return ctx


def build_prompt(ctx: dict) -> str:
    leak  = ctx.get("leakage", {})
    model = ctx.get("model", {})
    data  = ctx.get("data",  {})

    return f"""You are a senior B2B pricing strategy consultant.
Based on the following pipeline analytics, generate exactly 6 executive insights.

=== DATA SUMMARY ===
Invoice rows: {data.get('row_count', 'N/A'):,}
CSV file: {data.get('csv_file', 'N/A')}

=== WATERFALL METRICS ===
Average list price:      ${leak.get('avg_list_price', 0):.2f}
Average pocket price %:  {leak.get('avg_pocket_pct', 0):.1f}%
Average leakage %:       {leak.get('avg_leakage_pct', 0):.1f}%
Total list revenue:      ${leak.get('total_list_M', 0):.1f}M
Total pocket revenue:    ${leak.get('total_pocket_M', 0):.1f}M
Total discount leakage:  ${leak.get('total_disc_M', 0):.1f}M
Total freight leakage:   ${leak.get('total_freight_M', 0):.1f}M
Total terms leakage:     ${leak.get('total_terms_M', 0):.1f}M

=== MODEL METRICS ===
XGBoost R² (test):  {model.get('xgb', {}).get('r2_test', 'N/A')}
XGBoost RMSE:       {model.get('xgb', {}).get('rmse_test', 'N/A')}
Leakage score P90:  {model.get('leakage_score_stats', {}).get('p90', 'N/A')}

=== INSTRUCTIONS ===
Generate exactly 6 insights, one per topic: {INSIGHT_TOPICS}

Respond ONLY with valid JSON in this exact format:
{{
  "insights": [
    {{
      "id": "INS-001",
      "topic": "overall_leakage",
      "headline": "Short punchy headline (max 12 words)",
      "body": "Two sentences of insight grounded in the numbers above. Be specific with dollar amounts and percentages."
    }},
    ...6 total...
  ]
}}

Rules:
- Use the actual numbers from the pipeline data above
- Each headline must be under 12 words
- Each body must be exactly 2 sentences
- Prioritise actionable insights over observations
- Do not make up numbers not present above
"""


def run():
    t0 = time.monotonic()
    NARRATION.mkdir(parents=True, exist_ok=True)

    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("  WARNING: ANTHROPIC_API_KEY not set — writing placeholder insights")
        _write_placeholder()
        return

    try:
        import anthropic
    except ImportError:
        print("  anthropic package not installed — writing placeholder insights")
        _write_placeholder()
        return

    ctx    = load_context()
    prompt = build_prompt(ctx)

    print("  Calling Claude Opus for executive insights…")
    client = anthropic.Anthropic(api_key=api_key)

    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip().rstrip("```").strip()

    data = json.loads(raw)

    out_path = NARRATION / "insights.json"
    out_path.write_text(json.dumps(data, indent=2))

    n = len(data.get("insights", []))
    print(f"  {n} insights written → artifacts/narration/insights.json")
    print(f"  Elapsed {round(time.monotonic()-t0, 1)}s")


def _write_placeholder():
    """Write placeholder insights when API key is not available."""
    placeholders = {
        "insights": [
            {
                "id":       "INS-001",
                "topic":    "overall_leakage",
                "headline": "Pipeline complete — add API key for AI insights",
                "body":     "Set ANTHROPIC_API_KEY in your .env file and re-run the narrate stage. All other pipeline data is available in the dashboard."
            }
        ]
    }
    (NARRATION / "insights.json").write_text(json.dumps(placeholders, indent=2))
    print("  Placeholder insights written")


if __name__ == "__main__":
    run()
