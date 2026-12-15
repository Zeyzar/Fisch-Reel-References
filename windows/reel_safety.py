"""Fail-safe state decisions for reel completion.

The screen detector cannot prove that a catch succeeded. A missing minigame
must therefore wait for explicit user confirmation before a recast is allowed.
"""
from __future__ import annotations

NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"


def requires_catch_confirmation(absent_seconds: float, threshold_seconds: float) -> bool:
    """Return True when the minigame has been absent long enough to ask the user."""
    if threshold_seconds <= 0:
        raise ValueError("threshold_seconds must be positive")
    return absent_seconds >= threshold_seconds


def should_recast(state: str, confirmation_received: bool) -> bool:
    """Only allow the recast transition from NEEDS_CONFIRMATION after manual approval."""
    return state == NEEDS_CONFIRMATION and confirmation_received
