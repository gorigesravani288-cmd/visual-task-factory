"""Independent perception for pie / donut charts (pixels only).

Public inputs: PNG, legend order (categories top-to-bottom), and the chart's stated granularity (5 % steps,
printed in the title). Method: legend swatches -> colour of each category; pixel-area share of each colour
inside the pie region -> percentage; snap to granularity; consistency check (must sum to 100).
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from ..common import VerificationError
from ..palette import NAMES, classify

SPLIT_X = 580


def measure(image, categories: list[str], quantum: int = 5) -> dict:
    if isinstance(image, str):
        image = Image.open(image)
    arr = np.asarray(image.convert("RGB") if isinstance(image, Image.Image) else image)
    idx, valid = classify(arr)
    swatches = []
    for k in range(len(NAMES)):
        lab, m = ndimage.label((idx == k) & valid & (np.arange(arr.shape[1])[None, :] >= SPLIT_X))
        for i, sl in enumerate(ndimage.find_objects(lab), start=1):
            if (lab[sl] == i).sum() >= 200:
                swatches.append(((sl[0].start + sl[0].stop) / 2.0, k))
    swatches.sort()
    if len(swatches) != len(categories) or len({k for _, k in swatches}) != len(swatches):
        raise VerificationError(f"expected {len(categories)} legend swatches, found {len(swatches)}")
    pie = (idx[:, :SPLIT_X], valid[:, :SPLIT_X])
    areas = [int(((pie[0] == k) & pie[1]).sum()) for _, k in swatches]
    total = sum(areas)
    if total < 20000:
        raise VerificationError("no pie detected")
    pct_raw = [100.0 * a / total for a in areas]
    values = [int(round(p / quantum) * quantum) for p in pct_raw]
    if sum(values) != 100:
        raise VerificationError(f"slice shares do not sum to 100 ({values})")
    centroids = []
    for _, k in swatches:
        ys, xs = np.nonzero((pie[0] == k) & pie[1])
        centroids.append((float(xs.mean()), float(ys.mean())))
    return dict(categories=list(categories), values=values, quantum=quantum,
                debug=dict(pct_raw=pct_raw, centroids=centroids))


def measure_public(image, scene):
    return measure(image, scene["categories"], scene["quantum"])
