"""Independent perception for spatial scenes: colour segmentation + connected components.

Allowed prior knowledge = what the question text itself tells a reader: the colour vocabulary
(name -> RGB swatch). Nothing else from the generator is used: object count, shape types,
positions, and the dashed box / vertical line are all recovered from pixels.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from ..common import VerificationError

PALETTE = {
    "red": (220, 30, 30), "blue": (30, 80, 220), "green": (30, 160, 60),
    "yellow": (240, 200, 0), "purple": (130, 40, 170), "orange": (255, 130, 0),
}
COLOR_TOL = 55.0
MIN_AREA = 200


def _classify(area: int, w: int, h: int) -> str:
    fill = area / float(w * h)
    if fill > 0.88:
        return "square"
    if fill > 0.62:
        return "circle"
    return "triangle"


def measure(image: str | Image.Image | np.ndarray) -> dict:
    if isinstance(image, str):
        image = Image.open(image)
    arr = np.asarray(image.convert("RGB") if isinstance(image, Image.Image) else image).astype(np.float32)
    objs = []
    for name, rgb in PALETTE.items():
        mask = np.linalg.norm(arr - np.array(rgb, dtype=np.float32), axis=2) < COLOR_TOL
        lab, n = ndimage.label(mask)
        for sl, idx in zip(ndimage.find_objects(lab), range(1, n + 1)):
            area = int((lab[sl] == idx).sum())
            if area < MIN_AREA:
                continue
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            objs.append(dict(color=name, shape=_classify(area, w, h), w=w, h=h,
                             cx=(sl[1].start + sl[1].stop) / 2.0, cy=(sl[0].start + sl[0].stop) / 2.0))
    if not objs:
        raise VerificationError("no shapes detected")

    dark = (arr.max(2) < 90) & ((arr.max(2) - arr.min(2)) < 30)
    ann = None
    ys, xs = np.nonzero(dark)
    if xs.size >= 50:
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        if (x1 - x0) <= 8:
            ann = dict(kind="vline", x=(x0 + x1) / 2.0)
        else:
            ann = dict(kind="box", box=[x0, y0, x1, y1])

    clear = 1e9
    boxes = [(o["cx"], o["cy"]) for o in objs]
    for i, a in enumerate(boxes):  # centre spacing sanity: overlapping blobs would merge into one component
        for b in boxes[i + 1:]:
            clear = min(clear, float(np.hypot(a[0] - b[0], a[1] - b[1])))
    return dict(objects=objs, annotation=ann, min_clearance=clear)


def measure_public(image, scene):
    return measure(image)
