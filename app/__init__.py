"""Original SAPI 4 voices for Docker and modern Windows."""

from app.speech.synthesis import synthesize
from app.voices.catalog import VOICES, ReplayError
from app.voices.packages import fetch

__version__ = "0.3.0"
__all__ = ["VOICES", "ReplayError", "fetch", "synthesize"]
