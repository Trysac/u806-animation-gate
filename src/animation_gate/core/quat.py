"""Quaternion helpers. Angles come from quaternions, never from Euler angles."""

from __future__ import annotations

import math
from collections.abc import Sequence


def angle_deg(a: Sequence[float], b: Sequence[float]) -> float:
    """Smallest rotation angle in degrees between two ``(w, x, y, z)`` quaternions.

    The sign of each quaternion is corrected: ``q`` and ``-q`` are the same rotation.
    """
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0.0 or nb == 0.0:
        raise ValueError("zero-length quaternion")
    dot = abs(sum(x * y for x, y in zip(a, b, strict=True))) / (na * nb)
    return math.degrees(2.0 * math.acos(min(1.0, dot)))
