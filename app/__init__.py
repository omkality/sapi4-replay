"""Original SAPI 4 voices for Docker and modern Windows."""

import sys
from pathlib import Path

from app.speech.synthesis import synthesize
from app.voices.catalog import VOICES, ReplayError
from app.voices.packages import fetch

__version__ = (
    Path(__file__).with_name("desktop-version.txt").read_text(encoding="ascii")
    if getattr(sys, "frozen", False)
    else "0.4.1"
)
__all__ = ["VOICES", "ReplayError", "fetch", "synthesize"]
