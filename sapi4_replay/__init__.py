"""Original SAPI 4 voices for modern Windows."""

from .catalog import VOICES, ReplayError
from .engine import synthesize
from .packages import fetch

__all__ = ["VOICES", "ReplayError", "fetch", "synthesize"]
