"""Pie / donut family. Slices start at 12 o'clock and run clockwise; values are multiples of 5 %."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from ..common import get_font
from ..palette import NAMED, NAMES
from .bars import THEMES

W, H = 840, 540
CX, CY, R = 320, 300, 190
LEGEND_X = 600  # verifier splits the image here: pie to the left, legend swatches to the right
SS = 3
LEVEL_CFG = {
    "easy": dict(n=(3, 4), min_gap=2, noise=0.0, donut=False, labels=True),
    "medium": dict(n=(4, 5), min_gap=1, noise=3.0, donut=False, labels=False),
    "hard": dict(n=(5, 6), min_gap=0, noise=6.0, donut=True, labels=False),
}


def sample_scene(rng: np.random.Generator, level: str) -> dict | None:
    cfg = LEVEL_CFG[level]
    n = int(rng.integers(cfg["n"][0], cfg["n"][1] + 1))
    for _ in range(300):
        w = rng.dirichlet(np.ones(n) * 1.6)
        units = np.maximum(1, np.round(w * 20)).astype(int)
        while units.sum() > 20:
            units[int(np.argmax(units))] -= 1
        while units.sum() < 20:
            units[int(np.argmin(units))] += 1
        if units.min() < 1:
            continue
        srt = np.sort(units)
        if cfg["min_gap"] and np.any(np.diff(srt) < cfg["min_gap"]):
            continue
        break
    else:
        return None
    theme = str(rng.choice(list(THEMES)))
    cats = [str(c) for c in rng.choice(THEMES[theme], size=n, replace=False)]
    colors = [str(c) for c in rng.permutation(NAMES)[:n]]
    return dict(categories=cats, values=[int(u * 5) for u in units], colors=colors, quantum=5, radius=R,
                title=theme.split(" (")[0] + " share (%, 5% steps)", donut=bool(cfg["donut"]),
                labels=bool(cfg["labels"]), noise=float(cfg["noise"]))


def sample_for(rng, level, meta):
    return sample_scene(rng, level)


def render(scene: dict, rng: np.random.Generator) -> Image.Image:
    big = Image.new("RGB", (W * SS, H * SS), (255, 255, 255))
    d = ImageDraw.Draw(big)
    box = [(CX - R) * SS, (CY - R) * SS, (CX + R) * SS, (CY + R) * SS]
    ang = -90.0
    for v, col in zip(scene["values"], scene["colors"]):
        sweep = 360.0 * v / 100.0
        d.pieslice(box, ang, ang + sweep, fill=NAMED[col])
        ang += sweep
    ang = -90.0
    for v in scene["values"]:  # thin white separators
        a = math.radians(ang)
        d.line([(CX * SS, CY * SS), ((CX + R * math.cos(a)) * SS, (CY + R * math.sin(a)) * SS)], fill=(255, 255, 255), width=2 * SS)
        ang += 360.0 * v / 100.0
    if scene["donut"]:
        r2 = int(R * 0.45) * SS
        d.ellipse([CX * SS - r2, CY * SS - r2, CX * SS + r2, CY * SS + r2], fill=(255, 255, 255))
    img = big.resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    d.text((40, 22), scene["title"], fill=(20, 20, 20), font=get_font(24))
    if scene["labels"]:
        ang = -90.0
        for v in scene["values"]:
            mid = math.radians(ang + 360.0 * v / 200.0)
            d.text((CX + 0.62 * R * math.cos(mid), CY + 0.62 * R * math.sin(mid)), f"{v}%", fill=(255, 255, 255),
                   font=get_font(18), anchor="mm")
            ang += 360.0 * v / 100.0
    for i, (c, col) in enumerate(zip(scene["categories"], scene["colors"])):
        y = 150 + i * 40
        d.rectangle([LEGEND_X + 30, y, LEGEND_X + 52, y + 22], fill=NAMED[col])
        d.text((LEGEND_X + 64, y + 11), c, fill=(30, 30, 30), font=get_font(16), anchor="lm")
    arr = np.asarray(img, dtype=np.float32)
    if scene["noise"] > 0:
        arr = arr + rng.normal(0, scene["noise"], arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
