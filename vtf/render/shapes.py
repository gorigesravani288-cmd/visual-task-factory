"""Spatial-scene family: coloured shapes on a canvas, optional dashed box or vertical line."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

W, H = 640, 480
SS = 4  # supersampling for smooth edges
PALETTE = {
    "red": (220, 30, 30), "blue": (30, 80, 220), "green": (30, 160, 60),
    "yellow": (240, 200, 0), "purple": (130, 40, 170), "orange": (255, 130, 0),
}
ANN_COLOR = (50, 50, 50)
CLUTTER = (190, 190, 190)
SHAPES = ("circle", "square", "triangle")
CLEAR = 16  # min gap between shape bounding boxes
ANN_MARGIN = 10

LEVEL_CFG = {
    "easy": dict(n=(4, 5), n_colors=3, n_shapes=2, noise=0.0, clutter=0),
    "medium": dict(n=(7, 9), n_colors=4, n_shapes=3, noise=3.0, clutter=6),
    "hard": dict(n=(11, 14), n_colors=6, n_shapes=3, noise=6.0, clutter=18),
}


def _gap(a, b) -> float:
    dx = max(b[0] - a[2], a[0] - b[2], 0)
    dy = max(b[1] - a[3], a[1] - b[3], 0)
    return float(np.hypot(dx, dy)) if (dx and dy) else float(max(dx, dy))


def sample_scene(rng: np.random.Generator, level: str, annotation: str | None = None) -> dict | None:
    cfg = LEVEL_CFG[level]
    n = int(rng.integers(cfg["n"][0], cfg["n"][1] + 1))
    colors = [str(c) for c in rng.choice(list(PALETTE), size=cfg["n_colors"], replace=False)]
    shapes = [str(s) for s in rng.choice(SHAPES, size=cfg["n_shapes"], replace=False)]
    ann = None
    if annotation == "box":
        w, h = int(rng.integers(190, 300)), int(rng.integers(150, 250))
        x0, y0 = int(rng.integers(30, W - 30 - w)), int(rng.integers(30, H - 30 - h))
        ann = dict(kind="box", box=[x0, y0, x0 + w, y0 + h])
    elif annotation == "vline":
        ann = dict(kind="vline", x=int(rng.integers(220, W - 220)))

    boxes, objs = [], []
    tries = 0
    while len(objs) < n and tries < 6000:
        tries += 1
        s = int(rng.integers(38, 58))
        cx = int(rng.integers(s // 2 + 14, W - s // 2 - 14))
        cy = int(rng.integers(s // 2 + 14, H - s // 2 - 14))
        bb = (cx - s // 2, cy - s // 2, cx - s // 2 + s, cy - s // 2 + s)
        if any(_gap(bb, o) < CLEAR for o in boxes):
            continue
        if ann and ann["kind"] == "box":
            x0, y0, x1, y1 = ann["box"]
            inside = bb[0] > x0 + ANN_MARGIN and bb[1] > y0 + ANN_MARGIN and bb[2] < x1 - ANN_MARGIN and bb[3] < y1 - ANN_MARGIN
            outside = _gap(bb, (x0, y0, x1, y1)) >= ANN_MARGIN and not (
                bb[0] < x1 and bb[2] > x0 and bb[1] < y1 and bb[3] > y0)
            if not (inside or outside):
                continue
        if ann and ann["kind"] == "vline":
            if not (bb[2] < ann["x"] - ANN_MARGIN or bb[0] > ann["x"] + ANN_MARGIN):
                continue
        boxes.append(bb)
        objs.append(dict(color=str(rng.choice(colors)), shape=str(rng.choice(shapes)),
                         cx=bb[0] + s / 2.0, cy=bb[1] + s / 2.0, size=s))
    if len(objs) < n:
        return None
    min_clear = min([_gap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:]] or [CLEAR])
    if ann and ann["kind"] == "box":
        x0, y0, x1, y1 = ann["box"]
        for bb in boxes:  # distance of each shape from the box edges
            inside = bb[0] > x0 and bb[2] < x1 and bb[1] > y0 and bb[3] < y1
            d = min(bb[0] - x0, bb[1] - y0, x1 - bb[2], y1 - bb[3]) if inside else _gap(bb, (x0, y0, x1, y1))
            min_clear = min(min_clear, d)
    if ann and ann["kind"] == "vline":
        min_clear = min(min_clear, min(min(abs(bb[2] - ann["x"]), abs(bb[0] - ann["x"])) for bb in boxes))
    return dict(objects=objs, annotation=ann, min_clearance=float(min_clear),
                noise=float(cfg["noise"]), n_clutter=int(cfg["clutter"]))


def render(scene: dict, rng: np.random.Generator) -> Image.Image:
    img = Image.new("RGB", (W * SS, H * SS), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for _ in range(scene["n_clutter"]):  # grey distractors (never confusable with palette colours)
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        if rng.random() < 0.5:
            d.line([(x * SS, y * SS), ((x + int(rng.integers(-60, 60))) * SS, (y + int(rng.integers(-60, 60))) * SS)],
                   fill=CLUTTER, width=2 * SS)
        else:
            r = int(rng.integers(2, 6)) * SS
            d.ellipse([x * SS - r, y * SS - r, x * SS + r, y * SS + r], fill=CLUTTER)
    for o in scene["objects"]:
        s = o["size"] * SS
        x0, y0 = int((o["cx"] - o["size"] / 2) * SS), int((o["cy"] - o["size"] / 2) * SS)
        col = PALETTE[o["color"]]
        if o["shape"] == "circle":
            d.ellipse([x0, y0, x0 + s - 1, y0 + s - 1], fill=col)
        elif o["shape"] == "square":
            d.rectangle([x0, y0, x0 + s - 1, y0 + s - 1], fill=col)
        else:
            d.polygon([(x0 + s // 2, y0), (x0, y0 + s - 1), (x0 + s - 1, y0 + s - 1)], fill=col)
    ann = scene["annotation"]
    if ann and ann["kind"] == "vline":
        x = ann["x"] * SS
        d.rectangle([x - 1 * SS, 0, x + 1 * SS, H * SS], fill=ANN_COLOR)
    elif ann and ann["kind"] == "box":
        x0, y0, x1, y1 = (v * SS for v in ann["box"])
        t, dash, gapl = 2 * SS, 10 * SS, 6 * SS
        for xs in range(x0, x1, dash + gapl):
            e = min(xs + dash, x1)
            d.rectangle([xs, y0 - t // 2, e, y0 + t // 2], fill=ANN_COLOR)
            d.rectangle([xs, y1 - t // 2, e, y1 + t // 2], fill=ANN_COLOR)
        for ys in range(y0, y1, dash + gapl):
            e = min(ys + dash, y1)
            d.rectangle([x0 - t // 2, ys, x0 + t // 2, e], fill=ANN_COLOR)
            d.rectangle([x1 - t // 2, ys, x1 + t // 2, e], fill=ANN_COLOR)
    img = img.resize((W, H), Image.LANCZOS)
    arr = np.asarray(img, dtype=np.float32)
    if scene["noise"] > 0:
        arr = arr + rng.normal(0, scene["noise"], arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def sample_for(rng, level, meta):
    return sample_scene(rng, level, meta.get("annotation"))
