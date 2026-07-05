"""Screen capture — grabs the current screen and encodes it for Claude vision."""

from __future__ import annotations

import base64
import io
from typing import Optional

try:
    import mss
    import mss.tools
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


def capture_screen(monitor_index: int = 1) -> Optional[dict]:
    """
    Capture the screen and return base64-encoded JPEG + metadata.
    Returns None if capture libraries are not available.
    """
    if not MSS_AVAILABLE or not PIL_AVAILABLE:
        return None

    with mss.mss() as sct:
        monitors = sct.monitors
        if monitor_index >= len(monitors):
            monitor_index = 1
        monitor = monitors[monitor_index]
        screenshot = sct.grab(monitor)

        img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

        # Downscale if very large (Claude vision handles up to ~1568px on longest side efficiently)
        max_dim = 1568
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        encoded = base64.standard_b64encode(buf.getvalue()).decode()

        return {
            "base64": encoded,
            "media_type": "image/jpeg",
            "width": img.width,
            "height": img.height,
        }


def screen_to_claude_content(screen_data: dict, prompt: str) -> list[dict]:
    """Build a Claude message content block from screen data."""
    return [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": screen_data["media_type"],
                "data": screen_data["base64"],
            },
        },
        {
            "type": "text",
            "text": prompt,
        },
    ]
