"""
screenshot_anchor.py — Captures and verifies screen region anchors using Pillow/pyautogui.
"""
import os
from pathlib import Path
from typing import Optional, Tuple

import pyautogui
from PIL import Image, ImageGrab

ANCHORS_DIR = Path.home() / ".autoclick_studio" / "anchors"


def _ensure_dir() -> None:
    ANCHORS_DIR.mkdir(parents=True, exist_ok=True)


def capture_anchor(
    x: int,
    y: int,
    step_index: int,
    scenario_id: int,
    radius: int = 50,
) -> str:
    """Capture a region around (x, y) and save as a PNG anchor image.

    Returns the absolute path of the saved file.
    """
    _ensure_dir()
    # Grab entire screen then crop — works across multiple monitors.
    screenshot = ImageGrab.grab(all_screens=True)
    sw, sh = screenshot.size

    left   = max(0, x - radius)
    top    = max(0, y - radius)
    right  = min(sw, x + radius)
    bottom = min(sh, y + radius)

    region = screenshot.crop((left, top, right, bottom))
    filename = f"anchor_s{scenario_id}_step{step_index}.png"
    path = ANCHORS_DIR / filename
    region.save(str(path))
    return str(path)


def check_anchor(anchor_path: str, confidence: float = 0.85) -> bool:
    """Return True if the anchor image is found on the current screen.

    Falls back to an exact-match search if opencv is unavailable.
    Always returns True when anchor_path is empty/missing.
    """
    if not anchor_path or not os.path.exists(anchor_path):
        return True
    try:
        location = pyautogui.locateOnScreen(anchor_path, confidence=confidence)
        return location is not None
    except Exception:
        # opencv not installed — fall back to exact pixel match
        try:
            location = pyautogui.locateOnScreen(anchor_path)
            return location is not None
        except Exception:
            return True  # Pass-through if all checks fail


def get_anchor_thumbnail(
    anchor_path: str,
    size: Tuple[int, int] = (64, 64),
) -> Optional[Image.Image]:
    """Load and resize an anchor image for preview display."""
    if not anchor_path or not os.path.exists(anchor_path):
        return None
    try:
        img = Image.open(anchor_path)
        img.thumbnail(size, Image.LANCZOS)
        return img
    except Exception:
        return None
