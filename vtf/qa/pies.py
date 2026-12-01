"""Question templates for the pie / donut family.  Scene = {"categories", "values" (percent, multiples of 5), "quantum", "radius"}"""
from __future__ import annotations

import math

import numpy as np

MIN_MARGIN_PX = 5.0
PX_PER_PCT = 2 * math.pi * 190 / 100.0  # arc length at the rim per 1 percentage point

TEMPLATES = {
    "pie_largest": dict(skills=["extremum", "area_comparison"], depth=1, answer_type="category"),
    "pie_smallest": dict(skills=["extremum", "area_comparison"], depth=1, answer_type="category"),
    "pie_rank": dict(skills=["ranking", "area_comparison"], depth=2, answer_type="category"),
    "pie_compare": dict(skills=["pairwise_comparison", "area_comparison"], depth=1, answer_type="category"),
    "pie_value": dict(skills=["proportion_estimation"], depth=1, answer_type="number"),
    "pie_sum": dict(skills=["proportion_estimation", "arithmetic"], depth=2, answer_type="number"),
    "pie_over_threshold": dict(skills=["proportion_estimation", "thresholding"], depth=2, answer_type="yes_no"),
    "pie_count_over": dict(skills=["proportion_estimation", "counting"], depth=3, answer_type="number"),
}


def solve(t: str, p: dict, scene: dict):
    cats, vals = scene["categories"], [float(v) for v in scene["values"]]
    val = dict(zip(cats, vals))
    if t == "pie_largest":
        return cats[int(np.argmax(vals))]
    if t == "pie_smallest":
        return cats[int(np.argmin(vals))]
    if t == "pie_rank":
        return cats[int(np.argsort(vals)[::-1][p["n"] - 1])]
    if t == "pie_compare":
        return p["a"] if val[p["a"]] > val[p["b"]] else p["b"]
    if t == "pie_value":
        return int(val[p["a"]])
    if t == "pie_sum":
        return int(val[p["a"]] + val[p["b"]])
    if t == "pie_over_threshold":
        return "yes" if val[p["a"]] > p["t"] else "no"
    if t == "pie_count_over":
        return int(sum(v > p["t"] for v in vals))
    raise KeyError(t)


def make_question(t: str, scene: dict, rng: np.random.Generator) -> dict | None:
    meta = TEMPLATES[t]
    cats, vals = scene["categories"], np.array(scene["values"], float)
    n = len(cats)
    s = np.sort(vals)
    p: dict = {}
    options: list[str] = []
    q = scene["quantum"] * PX_PER_PCT
    if t == "pie_largest":
        margin, text, options = (s[-1] - s[-2]) * PX_PER_PCT, "Which slice is the largest?", list(cats)
    elif t == "pie_smallest":
        margin, text, options = (s[1] - s[0]) * PX_PER_PCT, "Which slice is the smallest?", list(cats)
    elif t == "pie_rank":
        p["n"] = 2
        margin = min(s[-2] - s[-3] if n > 2 else 99, s[-1] - s[-2]) * PX_PER_PCT
        text, options = "Which slice is the second largest?", list(cats)
    elif t == "pie_compare":
        a, b = (str(x) for x in rng.choice(cats, size=2, replace=False))
        p.update(a=a, b=b)
        v = dict(zip(cats, vals))
        margin, text, options = abs(v[a] - v[b]) * PX_PER_PCT, f"Which is larger: {a} or {b}?", [a, b]
    elif t == "pie_value":
        a = str(rng.choice(cats))
        p["a"] = a
        margin, text = q, f"What percentage of the chart is {a}?"
    elif t == "pie_sum":
        a, b = (str(x) for x in rng.choice(cats, size=2, replace=False))
        p.update(a=a, b=b)
        margin, text = q, f"What is the combined share (in %) of {a} and {b}?"
    elif t == "pie_over_threshold":
        a = str(rng.choice(cats))
        v = dict(zip(cats, vals))[a]
        thr = int(rng.choice([10, 15, 20, 25, 30, 35, 40]))
        if abs(v - thr) < scene["quantum"]:
            return None
        p.update(a=a, t=thr)
        margin, text, options = abs(v - thr) * PX_PER_PCT, f"Is {a} more than {thr}% of the chart?", ["yes", "no"]
    elif t == "pie_count_over":
        thr = int(rng.choice([10, 15, 20, 25, 30]))
        if np.any(np.abs(vals - thr) < scene["quantum"]):
            return None
        p["t"] = thr
        margin = float(np.min(np.abs(vals - thr)) * PX_PER_PCT)
        text, options = f"How many slices are larger than {thr}%?", [str(k) for k in range(n + 1)]
    else:
        raise KeyError(t)
    if margin < MIN_MARGIN_PX:
        return None
    return dict(template=t, family="pies", params=p, text=text, answer=solve(t, p, scene),
                answer_type=meta["answer_type"], options=options, margin_px=round(float(margin), 2),
                skills=meta["skills"], depth=meta["depth"])
