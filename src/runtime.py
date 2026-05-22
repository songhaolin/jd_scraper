# -*- coding: utf-8 -*-

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import MutableMapping


class _NullStream:
    def write(self, *_args, **_kwargs):
        return 0

    def flush(self):
        return None


def configure_playwright_browsers_path(
    base_dir: Path,
    frozen: bool,
    env: MutableMapping[str, str] = os.environ,
) -> None:
    """Point packaged builds at the bundled Playwright browsers."""
    if not frozen or env.get("PLAYWRIGHT_BROWSERS_PATH"):
        return

    browsers_dir = Path(base_dir) / "ms-playwright"
    if browsers_dir.exists():
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers_dir)


def ensure_stdio() -> None:
    """Provide safe stdout/stderr in frozen windowed builds."""
    if getattr(sys, "stdout", None) is None:
        sys.stdout = _NullStream()
    if getattr(sys, "stderr", None) is None:
        sys.stderr = _NullStream()


def default_result_path(base_dir: Path, now: datetime | None = None) -> Path:
    """Build a timestamped default Excel output path."""
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return Path(base_dir) / f"result_{timestamp}.xlsx"
