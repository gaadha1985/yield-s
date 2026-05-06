"""
Shared base-dir resolver for pipeline stage scripts.
"""
from pathlib import Path
import os


TEMPLATE_VALUES = {"", "/path", "/path/to/your/pricing-analytics"}


def resolve_pipeline_base_dir(default_base: Path) -> Path:
    """
    Resolve PIPELINE_BASE_DIR to a writable directory.
    Falls back to default_base for placeholder/invalid/read-only paths.
    """
    raw = (os.getenv("PIPELINE_BASE_DIR") or "").strip()
    if raw in TEMPLATE_VALUES:
        return default_base.resolve()

    try:
        candidate = Path(raw).expanduser().resolve()
    except Exception:
        return default_base.resolve()

    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".yield_s_write_test"
        probe.write_text("ok")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        return default_base.resolve()
