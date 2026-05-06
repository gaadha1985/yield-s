"""
Stage 5: build_deck.py
Builds the 8-slide waterfall analysis PPTX deck using python-pptx.
Slides: title, executive summary, waterfall chart, leakage heatmap,
        customer scatter, product margin, payment terms, next steps.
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
CHARTS    = BASE_DIR / "artifacts" / "charts"
DECKS     = BASE_DIR / "artifacts" / "decks"

NAVY  = "1F4E79"
TEAL  = "0FA87A"
RED   = "DE4A4A"
WHITE = "FFFFFF"
LGREY = "F5F5F5"


def pts(pt): return int(pt * 12700)
def emu(inches): return int(inches * 914400)


def add_slide(prs, layout_idx=6):
    from pptx.util import Inches, Pt
    layout = prs.slide_layouts[layout_idx]
    return prs.slides.add_slide(layout)


def set_bg(slide, hex_color):
    from pptx.util import Inches
    from pptx.dml.color import RGBColor
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = RGBColor.from_string(hex_color)


def add_text(slide, text, left, top, width, height,
             font_size=18, bold=False, color=WHITE,
             align="left", wrap=True):
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN

    tb = slide.shapes.add_textbox(emu(left), emu(top), emu(width), emu(height))
    tf = tb.text_frame
    tf.word_wrap = wrap
    p  = tf.paragraphs[0]
    p.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER,
                   "right": PP_ALIGN.RIGHT}.get(align, PP_ALIGN.LEFT)
    run = p.add_run()
    run.text = text
    run.font.size   = Pt(font_size)
    run.font.bold   = bold
    run.font.color.rgb = RGBColor.from_string(color)
    return tb


def add_image_safe(slide, path, left, top, width, height):
    from pptx.util import Emu
    if Path(path).exists():
        slide.shapes.add_picture(str(path), emu(left), emu(top), emu(width), emu(height))


def run():
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
    except ImportError:
        print("  python-pptx not installed — skipping deck build")
        return

    t0 = time.monotonic()
    DECKS.mkdir(parents=True, exist_ok=True)

    leak = {}
    if (MANIFESTS / "leakage_summary.json").exists():
        leak = json.loads((MANIFESTS / "leakage_summary.json").read_text())

    avg_list    = leak.get("avg_list_price",  0)
    avg_pocket  = leak.get("avg_pocket_pct",  0)
    avg_leakage = leak.get("avg_leakage_pct", 0)
    total_list  = leak.get("total_list_M",    0)
    total_pocket= leak.get("total_pocket_M",  0)

    prs = Presentation()
    prs.slide_width  = Inches(13.33)
    prs.slide_height = Inches(7.5)

    # ── Slide 1: Title ─────────────────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, NAVY)
    add_text(sl, "B2B PRICING ANALYTICS",      0.5, 1.5, 12.3, 1.0, 14, False, "9DC3E6", "center")
    add_text(sl, "Pocket-Price Waterfall Report",1.0, 2.3, 11.3, 1.5, 36, True,  WHITE,   "center")
    add_text(sl, "Multi-Agent AI Pipeline · DuckDB · XGBoost",
                                                1.0, 4.0, 11.3, 0.8, 16, False, "9DC3E6", "center")

    # ── Slide 2: Executive Summary ─────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, LGREY)
    add_text(sl, "Executive Summary", 0.5, 0.3, 12.3, 0.7, 28, True, NAVY)
    kpis = [
        ("Total List Revenue",   f"${total_list:.1f}M"),
        ("Total Pocket Revenue", f"${total_pocket:.1f}M"),
        ("Avg Leakage Rate",     f"{avg_leakage:.1f}%"),
        ("Avg Pocket Price %",   f"{avg_pocket:.1f}%"),
    ]
    for i, (label, val) in enumerate(kpis):
        x = 0.5 + i * 3.2
        add_text(sl, label, x, 1.2, 3.0, 0.4, 11, False, "5A6272")
        add_text(sl, val,   x, 1.6, 3.0, 0.8, 32, True,  NAVY)

    add_text(sl, (
        f"The pipeline analysed {leak.get('row_count', 0):,} invoices. "
        f"Average leakage of {avg_leakage:.1f}% reduces the ${total_list:.1f}M list revenue "
        f"to a pocket revenue of ${total_pocket:.1f}M — a gap of "
        f"${total_list - total_pocket:.1f}M driven by discounts, freight absorption, "
        f"and payment terms adjustments."
    ), 0.5, 2.8, 12.3, 2.5, 14, False, "1A1A1A")

    # ── Slides 3–7: Chart slides ───────────────────────────────────
    chart_slides = [
        ("Pocket-Price Waterfall",            "01_waterfall.png",      "Average per-order breakdown from list to pocket price"),
        ("Leakage Heatmap",                   "02_leakage_heatmap.png","Top 20 customers × top 20 products — darker = higher leakage"),
        ("Customer Scatter",                  "03_customer_scatter.png","Pocket price % vs total list revenue by customer segment"),
        ("Top Products by Leakage",           "04_product_margin.png", "Products ranked by total leakage amount"),
        ("Pocket Price by Payment Terms",     "05_payment_terms_box.png","Distribution of pocket price % across payment term types"),
    ]
    for title, chart_file, subtitle in chart_slides:
        sl = add_slide(prs, 6); set_bg(sl, WHITE)
        add_text(sl, title,    0.4, 0.2, 12.5, 0.6, 22, True,  NAVY)
        add_text(sl, subtitle, 0.4, 0.75, 12.5, 0.4, 12, False, "5A6272")
        add_image_safe(sl, CHARTS / chart_file, 0.5, 1.2, 12.3, 5.9)

    # ── Slide 8: Next Steps ────────────────────────────────────────
    sl = add_slide(prs, 6); set_bg(sl, NAVY)
    add_text(sl, "Recommended Next Steps", 0.5, 0.5, 12.3, 0.8, 28, True, WHITE)
    steps = [
        "1.  Review top-scoring leakage orders in the dashboard and assign ownership",
        "2.  Set discount approval thresholds based on the product-level leakage analysis",
        "3.  Pilot freight minimums for Enterprise customers absorbing above-average costs",
        "4.  Migrate NET90 customers to NET60 terms where contractually feasible",
        "5.  Schedule quarterly waterfall reviews to track leakage trend over time",
    ]
    for i, step in enumerate(steps):
        add_text(sl, step, 0.8, 1.6 + i * 0.9, 11.7, 0.7, 14, False, "C4DCEF")

    out = DECKS / "waterfall_deck.pptx"
    prs.save(str(out))
    print(f"  waterfall_deck.pptx saved ({round(out.stat().st_size/1024)}KB) — elapsed {round(time.monotonic()-t0,1)}s")


if __name__ == "__main__":
    run()
