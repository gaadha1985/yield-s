"""
Stage 8: build_optimization_deck.py
Builds the 10-slide executive optimization PPTX deck.
Pulls AI-narrated insights from narration/insights.json.
Slides: title, KPI dashboard, 6 insight slides, model confidence, next steps.
"""
import json
import time
from pathlib import Path
try:
    from base_dir import resolve_pipeline_base_dir
except ModuleNotFoundError:
    from scripts.base_dir import resolve_pipeline_base_dir

BASE_DIR  = resolve_pipeline_base_dir(Path(__file__).parent.parent)
MANIFESTS = BASE_DIR / "artifacts" / "manifests"
NARRATION = BASE_DIR / "artifacts" / "narration"
DECKS     = BASE_DIR / "artifacts" / "decks"

NAVY  = "1F4E79"
TEAL  = "0FA87A"
RED   = "DE4A4A"
AMBER = "EFA020"
WHITE = "FFFFFF"
LGREY = "F5F5F5"
MGREY = "E0E0E0"

TOPIC_COLORS = {
    "overall_leakage":  "1F4E79",
    "customer_segment": "0FA87A",
    "product_category": "EFA020",
    "discount_pattern": "DE4A4A",
    "payment_terms":    "8B5CF6",
    "freight":          "F97316",
}


def emu(inches): return int(inches * 914400)


def add_slide(prs, layout_idx=6):
    return prs.slides.add_slide(prs.slide_layouts[layout_idx])


def set_bg(slide, hex_color):
    from pptx.dml.color import RGBColor
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = RGBColor.from_string(hex_color)


def add_text(slide, text, left, top, width, height,
             font_size=16, bold=False, color=WHITE, align="left"):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN

    tb = slide.shapes.add_textbox(emu(left), emu(top), emu(width), emu(height))
    tf = tb.text_frame
    tf.word_wrap = True
    p  = tf.paragraphs[0]
    p.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER,
                   "right": PP_ALIGN.RIGHT}.get(align, PP_ALIGN.LEFT)
    run = p.add_run()
    run.text = text
    run.font.size  = Pt(font_size)
    run.font.bold  = bold
    run.font.color.rgb = RGBColor.from_string(color)
    return tb


def run():
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
    except ImportError:
        print("  python-pptx not installed — skipping optimization deck")
        return

    t0 = time.monotonic()
    DECKS.mkdir(parents=True, exist_ok=True)

    # Load data
    leak    = json.loads((MANIFESTS / "leakage_summary.json").read_text()) if (MANIFESTS / "leakage_summary.json").exists() else {}
    model   = json.loads((MANIFESTS / "model_metrics.json").read_text())  if (MANIFESTS / "model_metrics.json").exists() else {}
    ins_raw = json.loads((NARRATION  / "insights.json").read_text())      if (NARRATION  / "insights.json").exists() else {}
    insights = ins_raw.get("insights", [])

    avg_leakage = leak.get("avg_leakage_pct", 0)
    total_list  = leak.get("total_list_M",    0)
    total_pocket= leak.get("total_pocket_M",  0)
    row_count   = leak.get("row_count",       0)
    xgb         = model.get("xgb", {})

    prs = Presentation()
    prs.slide_width  = Inches(13.33)
    prs.slide_height = Inches(7.5)

    # ── Slide 1: Title ─────────────────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, NAVY)
    add_text(sl, "EXECUTIVE PRICING OPTIMISATION", 1.0, 1.4, 11.3, 0.8, 14, False, "9DC3E6", "center")
    add_text(sl, "AI-Generated Findings & Recommendations",
                  0.5, 2.2, 12.3, 1.2, 32, True, WHITE, "center")
    add_text(sl, "Claude Opus · Multi-Agent Pipeline · DuckDB",
                  1.0, 3.8, 11.3, 0.6, 14, False, "9DC3E6", "center")

    # ── Slide 2: KPI Dashboard ─────────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, LGREY)
    add_text(sl, "Pricing Performance Dashboard", 0.4, 0.2, 12.5, 0.7, 26, True, NAVY)
    kpis = [
        ("List Revenue",       f"${total_list:.1f}M",   NAVY),
        ("Pocket Revenue",     f"${total_pocket:.1f}M", TEAL),
        ("Leakage Rate",       f"{avg_leakage:.1f}%",   RED),
        ("Leakage $",          f"${total_list-total_pocket:.1f}M", AMBER),
        ("Invoice Count",      f"{row_count:,}",        "3D7CC9"),
        ("Model R²",           f"{xgb.get('r2_test','—')}", "0F6E56"),
    ]
    for i, (lbl, val, col) in enumerate(kpis):
        col_idx = i % 3
        row_idx = i // 3
        x = 0.5 + col_idx * 4.1
        y = 1.2 + row_idx * 2.2
        # Box
        shape = sl.shapes.add_shape(1, emu(x), emu(y), emu(3.8), emu(1.8))
        shape.fill.solid()
        from pptx.dml.color import RGBColor
        shape.fill.fore_color.rgb = RGBColor.from_string(WHITE)
        shape.line.color.rgb       = RGBColor.from_string("D0D0D0")
        add_text(sl, lbl, x+0.15, y+0.12, 3.5, 0.45, 10, False, "5A6272")
        add_text(sl, val, x+0.15, y+0.55, 3.5, 0.9,  28, True,  col)

    # ── Slides 3–8: Insight slides ─────────────────────────────────
    for i, ins in enumerate(insights[:6]):
        topic_color = TOPIC_COLORS.get(ins.get("topic", ""), NAVY)
        sl = add_slide(prs, 6); set_bg(sl, WHITE)

        # Coloured left accent bar
        bar = sl.shapes.add_shape(1, emu(0), emu(0), emu(0.2), emu(7.5))
        bar.fill.solid()
        from pptx.dml.color import RGBColor
        bar.fill.fore_color.rgb = RGBColor.from_string(topic_color)
        bar.line.fill.background()

        add_text(sl, ins.get("id", f"INS-{i+1:03d}"), 0.4, 0.3, 4.0, 0.4, 11, False, "888780")
        add_text(sl, ins.get("headline", ""),           0.4, 0.7, 12.5, 1.2, 26, True, NAVY)
        add_text(sl, ins.get("body", ""),               0.4, 2.1, 12.5, 3.0, 16, False, "1A1A1A")

        # Topic badge
        add_text(sl, ins.get("topic", "").replace("_", " ").upper(),
                  0.4, 5.8, 4.0, 0.5, 10, True, topic_color)

    # Pad to 6 insight slides if fewer insights available
    for _ in range(max(0, 6 - len(insights))):
        sl = add_slide(prs, 6); set_bg(sl, WHITE)
        add_text(sl, "Run the narrate stage to generate AI insights", 1.0, 3.0, 11.3, 1.0, 18, False, "888780", "center")

    # ── Slide 9: Model Confidence ──────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, LGREY)
    add_text(sl, "Model Confidence & Methodology", 0.4, 0.2, 12.5, 0.7, 26, True, NAVY)

    model_rows = [
        ("XGBoost R² (test set)",    str(xgb.get("r2_test",  "—"))),
        ("XGBoost RMSE (test set)",  str(xgb.get("rmse_test","—"))),
        ("Training split",           "70 / 20 / 10 time-ordered"),
        ("OLS segments fitted",      str(len(model.get("ols_segments", [])))),
        ("Leakage score range",      "0–100 (percentile rank)"),
        ("Score P90",                str(model.get("leakage_score_stats", {}).get("p90", "—"))),
    ]
    for i, (label, val) in enumerate(model_rows):
        y = 1.2 + i * 0.75
        add_text(sl, label, 0.5, y, 6.5, 0.6, 13, False, "5A6272")
        add_text(sl, val,   7.2, y, 5.5, 0.6, 13, True,  NAVY)

    # ── Slide 10: Next Steps ───────────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, NAVY)
    add_text(sl, "Priority Actions", 0.5, 0.4, 12.3, 0.8, 28, True, WHITE)

    next_steps = [
        "Prioritise  →  Review all orders with leakage score ≥ 90 in the dashboard",
        "Commercial  →  Implement discount approval workflow for deals > 25% off list",
        "Contracts   →  Audit freight terms for top-50 Enterprise customers",
        "Finance     →  Migrate highest-leakage NET90 accounts to NET60 terms",
        "Analytics   →  Schedule monthly waterfall review to track improvement",
    ]
    for i, step in enumerate(next_steps):
        add_text(sl, step, 0.8, 1.5 + i * 1.0, 11.7, 0.8, 14, False, "C4DCEF")

    out = DECKS / "optimization_deck.pptx"
    prs.save(str(out))
    print(f"  optimization_deck.pptx saved ({round(out.stat().st_size/1024)}KB) — elapsed {round(time.monotonic()-t0,1)}s")


if __name__ == "__main__":
    run()
