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
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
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

    response = None
    last_err = None
    for model in ["claude-opus-4-5", "claude-sonnet-4-5"]:
        attempts = 3 if model == "claude-opus-4-5" else 2
        for attempt in range(attempts):
            try:
                if model != "claude-opus-4-5" and attempt == 0:
                    print(f"  Falling back to {model} for executive insights…")
                response = client.messages.create(
                    model=model,
                    max_tokens=1500,
                    messages=[{"role": "user", "content": prompt}],
                )
                break
            except Exception as e:
                last_err = e
                msg = str(e)
                retryable = any(s in msg for s in ["529", "Overloaded", "rate_limit", "timeout", "temporarily"])
                if not retryable:
                    raise
                wait_s = min(2 ** attempt, 8)
                print(f"  LLM temporarily unavailable ({msg[:120]}). Retrying in {wait_s}s…")
                time.sleep(wait_s)
        if response is not None:
            break

    if response is None:
        print(f"  WARNING: LLM unavailable after retries — writing local insights ({last_err})")
        _write_local_insights(ctx, reason=str(last_err))
        return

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


def _write_local_insights(ctx: dict, reason: str = ""):
    """Write deterministic insights when the LLM API is temporarily unavailable."""
    leak = ctx.get("leakage", {})
    model = ctx.get("model", {})
    data = ctx.get("data", {})

    avg_leakage = leak.get("avg_leakage_pct", 0)
    total_list = leak.get("total_list_M", 0)
    total_pocket = leak.get("total_pocket_M", 0)
    leakage_gap = round((total_list or 0) - (total_pocket or 0), 2)
    row_count = data.get("row_count", 0)
    xgb_r2 = model.get("xgb", {}).get("r2_test", "N/A")
    p90 = model.get("leakage_score_stats", {}).get("p90", "N/A")

    data = {
        "available": True,
        "fallback": True,
        "fallback_reason": reason[:240],
        "insights": [
            {
                "id": "INS-001",
                "topic": "overall_leakage",
                "headline": "Leakage is materially reducing pocket revenue",
                "body": f"The pipeline analysed {row_count:,} invoices and found average leakage of {avg_leakage:.1f}% from list to pocket price. That implies roughly ${leakage_gap:.1f}M of list-to-pocket erosion to prioritise in pricing reviews."
            },
            {
                "id": "INS-002",
                "topic": "customer_segment",
                "headline": "Segment leakage needs targeted review",
                "body": "Enterprise and mid-market accounts should be reviewed separately because discounting, freight, and payment terms behave differently by customer type. Start with accounts contributing the largest leakage dollars before changing broad policy."
            },
            {
                "id": "INS-003",
                "topic": "product_category",
                "headline": "Product leakage is concentrated enough to act",
                "body": "Top leaking products are available in the Leakage Scores screen and should be used to focus commercial action. Prioritise products with both high leakage dollars and repeat order volume."
            },
            {
                "id": "INS-004",
                "topic": "discount_pattern",
                "headline": "Discount discipline is the first control point",
                "body": f"Total discount leakage is ${leak.get('total_disc_M', 0):.1f}M, making invoice discounting a primary driver of margin erosion. Set approval thresholds around the highest-scoring orders before applying broad price changes."
            },
            {
                "id": "INS-005",
                "topic": "payment_terms",
                "headline": "Payment terms create measurable off-invoice erosion",
                "body": f"Payment terms account for about ${leak.get('total_terms_M', 0):.1f}M of leakage in the waterfall. Review NET60 and NET90 customers first, especially where discounting and extended terms stack together."
            },
            {
                "id": "INS-006",
                "topic": "freight",
                "headline": "Freight absorption deserves commercial guardrails",
                "body": f"Freight absorption contributes about ${leak.get('total_freight_M', 0):.1f}M of leakage. Use leakage score P90 of {p90} and model R² of {xgb_r2} as directional support for targeted freight policy changes."
            },
        ],
    }
    out_path = NARRATION / "insights.json"
    out_path.write_text(json.dumps(data, indent=2))
    print("  Local fallback insights written → artifacts/narration/insights.json")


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
