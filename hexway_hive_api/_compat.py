"""Compatibility helpers for older Python versions."""

import sys

if sys.version_info >= (3, 11):
    from typing import Self
else:  # pragma: no cover - exercised only on Python < 3.11
    from typing_extensions import Self

__all__ = ['Self']
