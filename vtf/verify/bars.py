"""Independent perception for bar charts: reads values from PIXELS ONLY.

Inputs the verifier is allowed to use (what a human reader sees printed on the chart):
  * the PNG itself,
  * the left-to-right category labels,
  * the axis tick step (the spacing printed on the y axis).
It does NOT see generator values, colours, y_max or the threshold value.

Method: saturation segmentation -> bar columns; gridline rows from the empty strip left of the first bar
-> pixel/unit calibration + zero baseline; contiguous-run scan -> bar heights; red-dominant rows -> threshold.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from ..common import VerificationError
from .axis import calibrate

SAT_T = 60


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def _cluster_centres(rows: np.ndarray) -> list[float]:
    return [(a + b) / 2.0 for a, b in _runs(rows)]


def measure(image: str | Image.Image | np.ndarray, categories: list[str], tick_step: int) -> dict:
    if isinstance(image, str):
        image = Image.open(image)
    arr = np.asarray(image.convert("RGB") if isinstance(image, Image.Image) else image).astype(np.int16)
    sat = arr.max(2) - arr.min(2)
    colcount = (sat > SAT_T).sum(0)
    bars = [r for r in _runs(colcount >= 8) if r[1] - r[0] + 1 >= 8]
    if len(bars) != len(categories):
        raise VerificationError(f"expected {len(categories)} bars, found {len(bars)}")

    left = bars[0][0]
    if left < 20:
        raise VerificationError("no calibration strip left of first bar")
    strip = arr[:, left - 16:left - 6, :].mean(axis=1)  # (H,3)
    bright = strip.mean(1)
    ssat = strip.max(1) - strip.min(1)
    grid_rows = (bright < 236) & (bright > 150) & (ssat < 25)
    step_px, y0 = calibrate(_cluster_centres(grid_rows))
    ppu = step_px / tick_step

    red_rows = (ssat > 60) & ((strip[:, 0] - strip[:, 1]) > 60)
    red = _cluster_centres(red_rows)
    threshold = None
    if len(red) == 1:
        threshold = int(round((y0 - red[0] - 0.5) / ppu))
    elif len(red) > 1:
        raise VerificationError("multiple reference lines detected")

    values, tops = [], []
    for a, b in bars:
        c = (a + b) // 2
        hs = []
        for x in range(c - 2, c + 3):
            col = sat[:int(y0), x] > SAT_T
            h = 0
            for y in range(int(y0) - 1, -1, -1):
                if col[y]:
                    h += 1
                else:
                    break
            hs.append(h)
        values.append(int(round(float(np.median(hs)) / ppu)))
        tops.append((float(c), float(y0 - np.median(hs))))
    return dict(categories=list(categories), values=values, threshold=threshold,
                tick_step=tick_step, ppu=ppu, quantum=1,
                debug=dict(tops=tops, y0=float(y0), threshold_y=(red[0] if red else None)))


def measure_public(image, scene):
    return measure(image, scene["categories"], scene["tick_step"])
