# Mike X Assistant — built by Lula Coder
"""Rotating signature photos for Mike X Assistant screens."""
import itertools
import os
import random

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "assets", "photos")
PHOTOS = sorted(
    os.path.join(_DIR, f) for f in os.listdir(_DIR)
    if f.lower().endswith((".jpg", ".jpeg", ".png"))
) if os.path.isdir(_DIR) else []

_cycle = itertools.cycle(PHOTOS) if PHOTOS else None


def next_photo() -> str | None:
    """Next photo in rotation (falls back to random / None)."""
    if _cycle:
        return next(_cycle)
    return random.choice(PHOTOS) if PHOTOS else None
