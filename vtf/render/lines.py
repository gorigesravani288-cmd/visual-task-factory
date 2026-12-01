"""Line-chart family (1-3 series). Same axis geometry as bars: 360 px plot, 7.2 px per value quantum."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from ..common import get_font
from ..palette import NAMED, NAMES
from .bars import GRID, INNER_PAD, PLOT_B, PLOT_H, PLOT_L, PLOT_R, PLOT_T, THEMES, W, H

MARK_R = 6
LEVEL_CFG = {
    "easy": dict(n=(5, 6), gap_k=5, series=(1, 1), noise=0.0, labels=True),
    "medium": dict(n=(6, 8), gap_k=3, series=(1, 2), noise=3.0, labels=False),
    "hard": dict(n=(8, 10), gap_k=2, series=(2, 3), noise=6.0, labels=False),
}


def _spaced(rng, n, g, lo=3, hi=48):
    span = hi - lo
    if (n - 1) * g > span:
        g = max(1, span // max(n - 1, 1))
    base = np.sort(rng.choice(span - (n - 1) * (g - 1) + 1, size=n, replace=False))
    ks = base + np.arange(n) * (g - 1) + lo
    rng.shuffle(ks)
    return ks


def sample_scene(rng: np.random.Generator, level: str, min_series: int = 1) -> dict | None:
    cfg = LEVEL_CFG[level]
    n = int(rng.integers(cfg["n"][0], cfg["n"][1] + 1))
    ns = max(int(rng.integers(cfg["series"][0], cfg["series"][1] + 1)), min_series)
    y_max = int(rng.choice([50, 100, 200]))
    q = y_max // 50
    theme = str(rng.choice(list(THEMES)))
    cats = [str(c) for c in rng.choice(THEMES[theme], size=n, replace=False)]
    for _ in range(60):  # series whose markers never touch (>= 2 quanta apart at every x)
        ser = [_spaced(rng, n, cfg["gap_k"]) for _ in range(ns)]
        ok = all(abs(int(a[i]) - int(b[i])) >= 2 for ai, a in enumerate(ser) for b in ser[ai + 1:] for i in range(n))
        if ok:
            break
    else:
        return None
    names = [str(c) for c in rng.choice(NAMES, size=ns, replace=False)]
    return dict(categories=cats, series={nm: [int(k * q) for k in s] for nm, s in zip(names, ser)},
                tick_step=y_max // 5, y_max=y_max, ppu=PLOT_H / y_max, quantum=q, title=theme,
                labels=bool(cfg["labels"]) and ns == 1, noise=float(cfg["noise"]))


def sample_for(rng, level, meta):
    return sample_scene(rng, level, meta.get("series", 1))


def render(scene: dict, rng: np.random.Generator) -> Image.Image:
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    y0, ppu = PLOT_B, scene["ppu"]
    d.text((PLOT_L, 22), scene["title"], fill=(20, 20, 20), font=get_font(24))
    step = PLOT_H // 5
    for j in range(6):
        y = y0 - j * step
        d.line([(PLOT_L, y), (PLOT_R, y)], fill=GRID, width=1)
        d.text((PLOT_L - 10, y), str(j * scene["tick_step"]), fill=(60, 60, 60), font=get_font(14), anchor="rm")
    d.line([(PLOT_L, PLOT_T), (PLOT_L, y0)], fill=(80, 80, 80), width=2)
    n = len(scene["categories"])
    slot = (PLOT_R - PLOT_L - INNER_PAD) / n
    xs = [int(PLOT_L + INNER_PAD + slot * (i + 0.5)) for i in range(n)]
    for i, c in enumerate(scene["categories"]):
        d.text((xs[i], y0 + 16), c, fill=(30, 30, 30), font=get_font(15 if n <= 7 else 12), anchor="mm")
    pts_by = {nm: [(xs[i], y0 - int(round(v * ppu))) for i, v in enumerate(vals)] for nm, vals in scene["series"].items()}
    for name, pts in pts_by.items():  # all polylines first ...
        d.line(pts, fill=NAMED[name], width=2)
    for name, pts in pts_by.items():  # ... then every marker on top, so no marker is ever occluded
        for (x, y), v in zip(pts, scene["series"][name]):
            d.ellipse([x - MARK_R, y - MARK_R, x + MARK_R, y + MARK_R], fill=NAMED[name])
            if scene["labels"]:
                d.text((x, y - 16), str(v), fill=(30, 30, 30), font=get_font(13), anchor="mm")
    arr = np.asarray(img, dtype=np.float32)
    if scene["noise"] > 0:
        arr = arr + rng.normal(0, scene["noise"], arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
