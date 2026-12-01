"""Robust y-axis calibration from gridline candidates (rows that look like thin grey lines).

Text (titles, tick labels, category labels) can also produce grey rows near the calibration strip, so we do not
trust every candidate: we fit the equally spaced lattice that the *most* candidates agree with and ignore the rest.
"""
from __future__ import annotations

import numpy as np

from ..common import VerificationError


def calibrate(centres: list[float], min_lines: int = 3) -> tuple[float, float]:
    """Return (pixels between gridlines, y of the zero line)."""
    c = sorted(centres)
    if len(c) < min_lines:
        raise VerificationError("could not find gridlines for axis calibration")
    diffs = [b - a for a, b in zip(c, c[1:]) if b - a >= 30]
    if not diffs:
        raise VerificationError("gridline spacing not found")
    step0 = float(np.median(diffs))
    best: list[float] = []
    for a in c:
        members = [x for x in c if abs((x - a) / step0 - round((x - a) / step0)) * step0 <= 1.5]
        if len(members) > len(best):
            best = members
    if len(best) < min_lines:
        raise VerificationError("no consistent gridline lattice")
    members = sorted(best)
    idx = np.array([round((x - members[0]) / step0) for x in members], float)
    step = float(np.polyfit(idx, np.array(members), 1)[0])
    return step, float(max(members))
