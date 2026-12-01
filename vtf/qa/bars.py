"""Question templates for the bar-chart family.

`solve(template, params, scene)` is a pure function of a *scene*:
    {"categories": [str], "values": [int], "threshold": int|None,
     "tick_step": int, "ppu": float, "quantum": int}
The generator calls it with ground-truth scenes; the verifier calls it with scenes
*measured from pixels*.  Agreement between the two is the validity evidence.
"""
from __future__ import annotations

from typing import Any

import numpy as np

MIN_MARGIN_PX = 5.0  # decisions must hinge on >= 5px differences (measurement error < 1px)

ORD = {1: "highest", 2: "second-highest", 3: "third-highest"}

# template -> (skills, reasoning depth, answer_type, needs_threshold)
TEMPLATES: dict[str, dict[str, Any]] = {
    "bar_max": dict(skills=["extremum", "visual_comparison"], depth=1, answer_type="category"),
    "bar_min": dict(skills=["extremum", "visual_comparison"], depth=1, answer_type="category"),
    "bar_rank": dict(skills=["ranking", "visual_comparison"], depth=2, answer_type="category"),
    "bar_compare": dict(skills=["pairwise_comparison"], depth=1, answer_type="category"),
    "bar_value": dict(skills=["value_reading", "axis_calibration"], depth=1, answer_type="number"),
    "bar_diff": dict(skills=["value_reading", "axis_calibration", "arithmetic"], depth=2, answer_type="number"),
    "bar_sum": dict(skills=["value_reading", "axis_calibration", "arithmetic"], depth=2, answer_type="number"),
    "bar_count_above": dict(skills=["counting", "spatial_reference_line"], depth=2, answer_type="number", needs_threshold=True),
    "bar_above_mean": dict(skills=["value_reading", "aggregation", "counting"], depth=3, answer_type="number"),
}


def solve(template: str, p: dict, scene: dict):
    cats, vals = scene["categories"], [float(v) for v in scene["values"]]
    val = dict(zip(cats, vals))
    if template == "bar_max":
        return cats[int(np.argmax(vals))]
    if template == "bar_min":
        return cats[int(np.argmin(vals))]
    if template == "bar_rank":
        order = np.argsort(vals)[::-1]
        return cats[int(order[p["n"] - 1])]
    if template == "bar_compare":
        a, b = p["a"], p["b"]
        return a if val[a] > val[b] else b
    if template == "bar_value":
        return int(round(val[p["a"]]))
    if template == "bar_diff":
        return int(round(val[p["a"]] - val[p["b"]]))
    if template == "bar_sum":
        return int(round(val[p["a"]] + val[p["b"]]))
    if template == "bar_count_above":
        thr = scene["threshold"]
        if thr is None:
            raise ValueError("scene has no threshold line")
        return int(sum(v > thr for v in vals))
    if template == "bar_above_mean":
        m = float(np.mean(vals))
        return int(sum(v > m for v in vals))
    raise KeyError(template)


def _margin_px(template: str, p: dict, scene: dict) -> float:
    vals = np.array(scene["values"], dtype=float)
    cats = scene["categories"]
    val = dict(zip(cats, vals))
    ppu = scene["ppu"]
    res = scene["quantum"] * ppu  # value-reading resolution
    s = np.sort(vals)
    if template == "bar_max":
        return (s[-1] - s[-2]) * ppu
    if template == "bar_min":
        return (s[1] - s[0]) * ppu
    if template == "bar_rank":
        i = len(s) - p["n"]
        gaps = [abs(s[i] - s[j]) for j in (i - 1, i + 1) if 0 <= j < len(s)]
        return min(gaps) * ppu
    if template == "bar_compare":
        return abs(val[p["a"]] - val[p["b"]]) * ppu
    if template in ("bar_value", "bar_diff", "bar_sum"):
        return res
    if template == "bar_count_above":
        return float(np.min(np.abs(vals - scene["threshold"])) * ppu)
    if template == "bar_above_mean":
        return float(np.min(np.abs(vals - vals.mean())) * ppu)
    raise KeyError(template)


def make_question(template: str, scene: dict, rng: np.random.Generator) -> dict | None:
    """Instantiate `template` on `scene`; return None if the scene cannot support it unambiguously."""
    meta = TEMPLATES[template]
    cats = scene["categories"]
    n = len(cats)
    p: dict = {}
    if template == "bar_rank":
        p["n"] = int(rng.integers(2, 4))
        text = f"Which category has the {ORD[p['n']]} value?"
    elif template == "bar_max":
        text = "Which category has the highest value?"
    elif template == "bar_min":
        text = "Which category has the lowest value?"
    elif template == "bar_compare":
        a, b = rng.choice(cats, size=2, replace=False)
        p.update(a=str(a), b=str(b))
        text = f"Which is larger: {a} or {b}?"
    elif template == "bar_value":
        a = str(rng.choice(cats))
        p["a"] = a
        text = f"What is the value of {a}?"
    elif template in ("bar_diff", "bar_sum"):
        a, b = (str(x) for x in rng.choice(cats, size=2, replace=False))
        if template == "bar_diff":
            val = dict(zip(cats, scene["values"]))
            if val[a] < val[b]:
                a, b = b, a
            text = f"By how much does {a} exceed {b}?"
        else:
            text = f"What is the combined value of {a} and {b}?"
        p.update(a=a, b=b)
    elif template == "bar_count_above":
        if scene.get("threshold") is None:
            return None
        text = "How many categories are above the red horizontal line?"
    elif template == "bar_above_mean":
        text = "How many categories have a value above the average of all categories?"
    else:
        raise KeyError(template)

    margin = _margin_px(template, p, scene)
    if margin < MIN_MARGIN_PX:
        return None
    ans = solve(template, p, scene)
    at = meta["answer_type"]
    options = list(cats) if at == "category" else [str(i) for i in range(0, n + 1)] if template in (
        "bar_count_above", "bar_above_mean") else []
    if template == "bar_compare":
        options = [p["a"], p["b"]]
    return dict(
        template=template, family="bars", params=p, text=text, answer=ans, answer_type=at,
        options=options, margin_px=round(float(margin), 2), skills=meta["skills"], depth=meta["depth"],
    )
