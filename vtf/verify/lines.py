"""Independent perception for line charts (pixels only).

Public inputs: PNG, x-axis labels (left to right), printed axis tick step, colour-name swatches.
Method: nearest-named-colour classification -> morphological opening (5x5 removes the 2px polylines,
keeps the 13px markers) -> connected-component centroids -> gridline calibration -> values.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from ..common import VerificationError
from ..palette import NAMES, classify
from .axis import calibrate
from .bars import _cluster_centres


def measure(image, categories: list[str], tick_step: int) -> dict:
    if isinstance(image, str):
        image = Image.open(image)
    arr = np.asarray(image.convert("RGB") if isinstance(image, Image.Image) else image)
    n = len(categories)
    idx, valid = classify(arr)
    found: dict[str, list[tuple[float, float]]] = {}
    for k, name in enumerate(NAMES):
        mask = (idx == k) & valid
        if mask.sum() < 40:
            continue
        opened = ndimage.binary_opening(mask, structure=np.ones((5, 5), bool))
        lab, m = ndimage.label(opened)
        if m == 0:
            continue
        cents = []
        for i in range(1, m + 1):
            if (lab == i).sum() >= 40:
                cy, cx = ndimage.center_of_mass(lab == i)
                cents.append((float(cx), float(cy)))
        if not cents:
            continue
        if len(cents) != n:
            raise VerificationError(f"{name}: expected {n} markers, found {len(cents)}")
        found[name] = sorted(cents)
    if not found:
        raise VerificationError("no series detected")

    x_left = min(c[0][0] for c in found.values()) - 6
    a16 = arr.astype(np.int16)
    strip = a16[:, int(x_left) - 16:int(x_left) - 6, :].mean(axis=1)
    bright, ssat = strip.mean(1), strip.max(1) - strip.min(1)
    step_px, y0 = calibrate(_cluster_centres((bright < 236) & (bright > 150) & (ssat < 25)))
    ppu = step_px / tick_step
    series = {nm: [int(round((y0 - cy) / ppu)) for _, cy in pts] for nm, pts in found.items()}
    return dict(categories=list(categories), series=series, tick_step=tick_step, ppu=ppu, quantum=1,
                debug=dict(points={nm: pts for nm, pts in found.items()}, y0=y0))


def measure_public(image, scene):
    return measure(image, scene["categories"], scene["tick_step"])
