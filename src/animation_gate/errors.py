"""Typed errors."""

from __future__ import annotations


class AnimGateError(Exception):
    """Base error of the library; ``code`` is a stable machine-readable identifier."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message[:200]
        super().__init__(f"{code}: {self.message}")
