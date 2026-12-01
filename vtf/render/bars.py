"""Bar-chart family: scene sampling + deterministic rendering.

Layout is fixed so value<->pixel mapping is exact:  plot height 360 px, 5 gridline intervals,
`ppu` = 360 / y_max pixels per unit, values are integer multiples of `quantum` = y_max/50
(so one quantum is always 7.2 px -> reading resolution is far above rendering noise).
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from ..common import get_font

W, H = 840, 540
PLOT_L, PLOT_R, PLOT_T, PLOT_B = 100, W - 40, 70, 430
PLOT_H = PLOT_B - PLOT_T  # 360
INNER_PAD = 30
GRID = (205, 205, 205)
THRESH = (150, 0, 0)
BAR_COLORS = [  # all strongly saturated (sat >= 100) and distinct from THRESH
    (31, 119, 180), (255, 127, 14), (44, 160, 44), (120, 70, 190),
    (0, 150, 150), (200, 50, 150), (230, 170, 0), (63, 81, 181),
]

THEMES = {
    "Monthly sales (units)": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "Fruit stock (crates)": ["Apple", "Mango", "Pear", "Grape", "Plum", "Kiwi", "Lemon", "Peach", "Melon", "Cherry", "Fig"],
    "City visitors (thousands)": ["Delhi", "Pune", "Jaipur", "Kochi", "Agra", "Goa", "Surat", "Patna", "Indore", "Nagpur", "Mysuru"],
    "Team headcount": ["Sales", "Legal", "Ops", "Design", "Data", "Admin", "Support", "Finance", "Growth", "QA", "Infra"],
    "Lab samples tested": ["Alpha", "Beta", "Gamma", "Delta", "Sigma", "Omega", "Kappa", "Theta", "Zeta", "Rho", "Tau"],
    "Books borrowed": ["Fiction", "Poetry", "History", "Science", "Travel", "Comics", "Cooking", "Art", "Law", "Maths", "Music"],
}

LEVEL_CFG = {
    "easy": dict(n=(4, 5), gap_k=6, noise=0.0, value_labels=True, single_hue=False, threshold_p=0.5),
    "medium": dict(n=(6, 7), gap_k=3, noise=3.0, value_labels=False, single_hue=False, threshold_p=0.5),
    "hard": dict(n=(8, 9), gap_k=1, noise=6.0, value_labels=False, single_hue=True, threshold_p=0.5),
}


def sample_scene(rng: np.random.Generator, level: str, want_threshold: bool | None = None) -> dict:
    cfg = LEVEL_CFG[level]
    n = int(rng.integers(cfg["n"][0], cfg["n"][1] + 1))
    y_max = int(rng.choice([50, 100, 200]))
    q = y_max // 50
    g = cfg["gap_k"]
    lo, hi = 3, 48  # value range in quanta
    span = hi - lo
    # n distinct values with pairwise gap >= g quanta (stars-and-bars trick)
    base = np.sort(rng.choice(span - (n - 1) * (g - 1) + 1, size=n, replace=False))
    ks = base + np.arange(n) * (g - 1) + lo
    rng.shuffle(ks)
    values = [int(k * q) for k in ks]

    theme = str(rng.choice(list(THEMES)))
    pool = THEMES[theme]
    cats = [str(c) for c in rng.choice(pool, size=n, replace=False)]

    if want_threshold is None:
        want_threshold = bool(rng.random() < cfg["threshold_p"])
    threshold = None
    if want_threshold:
        cand = [k for k in range(lo, hi + 1) if all(abs(k - kk) >= max(2, g) for kk in ks)]
        if cand:
            threshold = int(int(rng.choice(cand)) * q)

    colors = (
        [BAR_COLORS[int(rng.integers(len(BAR_COLORS)))]] * n
        if cfg["single_hue"]
        else [BAR_COLORS[i] for i in rng.permutation(len(BAR_COLORS))[:n]]
    )
    return dict(
        categories=cats, values=values, threshold=threshold, tick_step=y_max // 5, y_max=y_max,
        ppu=PLOT_H / y_max, quantum=q, title=theme, colors=[list(c) for c in colors],
        value_labels=bool(cfg["value_labels"]), noise=float(cfg["noise"]),
    )


def render(scene: dict, rng: np.random.Generator) -> Image.Image:
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    ppu, y0 = scene["ppu"], PLOT_B
    d.text((PLOT_L, 22), scene["title"], fill=(20, 20, 20), font=get_font(24))

    step_px = PLOT_H // 5
    for j in range(6):
        y = y0 - j * step_px
        d.line([(PLOT_L, y), (PLOT_R, y)], fill=GRID, width=1)
        d.text((PLOT_L - 10, y), str(j * scene["tick_step"]), fill=(60, 60, 60), font=get_font(14), anchor="rm")
    d.line([(PLOT_L, PLOT_T), (PLOT_L, y0)], fill=(80, 80, 80), width=2)

    n = len(scene["categories"])
    slot = (PLOT_R - PLOT_L - INNER_PAD) / n
    bw = int(slot * 0.62)
    for i, (c, v) in enumerate(zip(scene["categories"], scene["values"])):
        x0 = int(PLOT_L + INNER_PAD + i * slot + (slot - bw) / 2)
        top = y0 - int(round(v * ppu))
        d.rectangle([x0, top, x0 + bw - 1, y0 - 1], fill=tuple(scene["colors"][i]))
        cx = x0 + bw // 2
        d.text((cx, y0 + 16), c, fill=(30, 30, 30), font=get_font(15 if n <= 7 else 13), anchor="mm")
        if scene["value_labels"]:
            d.text((cx, top - 12), str(v), fill=(30, 30, 30), font=get_font(14), anchor="mm")

    if scene["threshold"] is not None:
        yl = y0 - int(round(scene["threshold"] * ppu))
        d.rectangle([PLOT_L, yl - 1, PLOT_R, yl], fill=THRESH)  # rows yl-1..yl (2px solid line)

    arr = np.asarray(img, dtype=np.float32)
    if scene["noise"] > 0:
        arr = arr + rng.normal(0, scene["noise"], arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def sample_for(rng, level, meta):
    sc = sample_scene(rng, level, want_threshold=True if meta.get("needs_threshold") else None)
    if meta.get("needs_threshold") and sc["threshold"] is None:
        return None
    return sc
