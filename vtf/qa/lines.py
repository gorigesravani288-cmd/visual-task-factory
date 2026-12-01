"""Question templates for the line-chart family.

Scene = {"categories": [x labels], "series": {colour_name: [int]}, "tick_step", "ppu", "quantum"}
"""
from __future__ import annotations

import numpy as np

MIN_MARGIN_PX = 5.0

TEMPLATES = {
    "ln_peak": dict(skills=["extremum", "trend_reading"], depth=1, answer_type="category", series=1),
    "ln_trough": dict(skills=["extremum", "trend_reading"], depth=1, answer_type="category", series=1),
    "ln_value": dict(skills=["value_reading", "axis_calibration"], depth=1, answer_type="number", series=1),
    "ln_rise": dict(skills=["value_reading", "axis_calibration", "arithmetic"], depth=2, answer_type="number", series=1),
    "ln_count_up": dict(skills=["trend_reading", "counting"], depth=2, answer_type="number", series=1),
    "ln_higher_at": dict(skills=["cross_series_comparison", "spatial_alignment"], depth=2, answer_type="category", series=2),
    "ln_crossings": dict(skills=["cross_series_comparison", "counting", "trend_reading"], depth=3, answer_type="number", series=2),
}


def solve(t: str, p: dict, scene: dict):
    S, cats = scene["series"], scene["categories"]
    if t == "ln_peak":
        return cats[int(np.argmax(S[p["c"]]))]
    if t == "ln_trough":
        return cats[int(np.argmin(S[p["c"]]))]
    if t == "ln_value":
        return int(S[p["c"]][cats.index(p["x"])])
    if t == "ln_rise":
        v = S[p["c"]]
        return int(v[cats.index(p["b"])] - v[cats.index(p["a"])])
    if t == "ln_count_up":
        v = S[p["c"]]
        return int(sum(v[i + 1] > v[i] for i in range(len(v) - 1)))
    if t == "ln_higher_at":
        i = cats.index(p["x"])
        return p["c1"] if S[p["c1"]][i] > S[p["c2"]][i] else p["c2"]
    if t == "ln_crossings":
        d = np.array(S[p["c1"]], float) - np.array(S[p["c2"]], float)
        return int(sum(d[i] * d[i + 1] < 0 for i in range(len(d) - 1)))
    raise KeyError(t)


def make_question(t: str, scene: dict, rng: np.random.Generator) -> dict | None:
    meta = TEMPLATES[t]
    S, cats = scene["series"], scene["categories"]
    names = list(S)
    n = len(cats)
    if len(names) < meta["series"]:
        return None
    ppu, res = scene["ppu"], scene["quantum"] * scene["ppu"]
    single = len(names) == 1
    p: dict = {}
    options: list[str] = []
    c = str(rng.choice(names))
    line = "the line" if single else f"the {c} line"
    if t in ("ln_peak", "ln_trough", "ln_value", "ln_rise", "ln_count_up"):
        p["c"] = c
        v = np.array(S[c], float)
    if t == "ln_peak":
        s = np.sort(v)
        margin, text, options = (s[-1] - s[-2]) * ppu, f"At which label does {line} reach its highest value?", cats
    elif t == "ln_trough":
        s = np.sort(v)
        margin, text, options = (s[1] - s[0]) * ppu, f"At which label does {line} reach its lowest value?", cats
    elif t == "ln_value":
        x = str(rng.choice(cats))
        p["x"] = x
        margin, text = res, f"What is the value of {line} at {x}?"
    elif t == "ln_rise":
        i, j = sorted(int(k) for k in rng.choice(n, size=2, replace=False))
        if v[j] < v[i]:
            i, j = j, i  # make it a rise: from lower point to higher point
        if v[j] == v[i]:
            return None
        p.update(a=cats[i], b=cats[j])
        margin, text = res, f"By how much is {line} higher at {cats[j]} than at {cats[i]}?"
    elif t == "ln_count_up":
        margin = float(np.min(np.abs(np.diff(v))) * ppu)
        text = f"How many times does {line} go up from one label to the next?"
        options = [str(k) for k in range(n)]
    elif t == "ln_higher_at":
        c1, c2 = (str(k) for k in rng.choice(names, size=2, replace=False))
        x = str(rng.choice(cats))
        i = cats.index(x)
        p.update(c1=c1, c2=c2, x=x)
        margin = abs(S[c1][i] - S[c2][i]) * ppu
        text, options = f"Which line is higher at {x}: the {c1} line or the {c2} line?", [c1, c2]
    elif t == "ln_crossings":
        c1, c2 = (str(k) for k in rng.choice(names, size=2, replace=False))
        p.update(c1=c1, c2=c2)
        d = np.abs(np.array(S[c1], float) - np.array(S[c2], float))
        margin = float(d.min() * ppu)
        text = f"How many times do the {c1} and {c2} lines cross each other?"
        options = [str(k) for k in range(n)]
    else:
        raise KeyError(t)
    if margin < MIN_MARGIN_PX:
        return None
    return dict(template=t, family="lines", params=p, text=text, answer=solve(t, p, scene),
                answer_type=meta["answer_type"], options=list(options), margin_px=round(float(margin), 2),
                skills=meta["skills"], depth=meta["depth"])
