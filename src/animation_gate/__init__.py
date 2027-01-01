"""Gate for skeletal animation clips: T-pose, loop seams, foot skating, events and coverage."""

from __future__ import annotations

from ._version import __version__
from .check import run_check
from .errors import AnimGateError

__all__ = ["AnimGateError", "__version__", "run_check"]
