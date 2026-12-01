"""Question templates for the spatial-scene family.

Scene = {"objects": [{"color","shape","cx","cy"}], "annotation": None | {"kind":"box","box":[x0,y0,x1,y1]}
         | {"kind":"vline","x":int}, "min_clearance": float}
"""
from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

MIN_GAP_PX = 24.0  # decisive coordinate/distance differences must exceed this

PLURAL = {"circle": "circles", "square": "squares", "triangle": "triangles"}

TEMPLATES: dict[str, dict[str, Any]] = {
    "sh_count_color": dict(skills=["counting", "colour_recognition"], depth=1, answer_type="number", annotation=None),
    "sh_count_shape": dict(skills=["counting", "shape_recognition"], depth=1, answer_type="number", annotation=None),
    "sh_count_color_shape": dict(skills=["counting", "attribute_binding"], depth=2, answer_type="number", annotation=None),
    "sh_most_common_color": dict(skills=["counting", "aggregation"], depth=2, answer_type="category", annotation=None),
    "sh_extreme": dict(skills=["spatial_extremum", "attribute_binding"], depth=2, answer_type="category", annotation=None),
    "sh_relation": dict(skills=["spatial_relation", "attribute_binding"], depth=2, answer_type="yes_no", annotation=None),
    "sh_nearest": dict(skills=["metric_distance", "attribute_binding"], depth=3, answer_type="category", annotation=None),
    "sh_region_count": dict(skills=["counting", "containment"], depth=2, answer_type="number", annotation="box"),
    "sh_side_count": dict(skills=["counting", "spatial_reference_line"], depth=2, answer_type="number", annotation="vline"),
}


def _name(o) -> str:
    return f"{o['color']} {o['shape']}"


def _where(objs, color=None, shape=None):
    return [o for o in objs if (color is None or o["color"] == color) and (shape is None or o["shape"] == shape)]


def _inside(o, ann) -> bool:
    x0, y0, x1, y1 = ann["box"]
    return x0 < o["cx"] < x1 and y0 < o["cy"] < y1


def solve(template: str, p: dict, scene: dict):
    objs, ann = scene["objects"], scene.get("annotation")
    if template == "sh_count_color":
        return len(_where(objs, color=p["color"]))
    if template == "sh_count_shape":
        return len(_where(objs, shape=p["shape"]))
    if template == "sh_count_color_shape":
        return len(_where(objs, p["color"], p["shape"]))
    if template == "sh_most_common_color":
        c = Counter(o["color"] for o in objs).most_common()
        if len(c) > 1 and c[0][1] == c[1][1]:
            raise ValueError("tie in most-common colour")
        return c[0][0]
    if template == "sh_extreme":
        cand = _where(objs, shape=p["shape"])
        key = {"left": lambda o: o["cx"], "right": lambda o: -o["cx"],
               "top": lambda o: o["cy"], "bottom": lambda o: -o["cy"]}[p["dir"]]
        return min(cand, key=key)["color"]
    if template == "sh_relation":
        a = _where(objs, p["a"][0], p["a"][1])
        b = _where(objs, p["b"][0], p["b"][1])
        if len(a) != 1 or len(b) != 1:
            raise ValueError("referent not unique")
        a, b = a[0], b[0]
        ok = {"left": a["cx"] < b["cx"], "right": a["cx"] > b["cx"],
              "above": a["cy"] < b["cy"], "below": a["cy"] > b["cy"]}[p["rel"]]
        return "yes" if ok else "no"
    if template == "sh_nearest":
        ref = _where(objs, p["ref"][0], p["ref"][1])
        if len(ref) != 1:
            raise ValueError("reference not unique")
        ref = ref[0]
        others = [o for o in objs if o is not ref]
        best = min(others, key=lambda o: np.hypot(o["cx"] - ref["cx"], o["cy"] - ref["cy"]))
        return _name(best)
    if template == "sh_region_count":
        if not ann or ann["kind"] != "box":
            raise ValueError("no box annotation")
        return sum(_inside(o, ann) and (p["color"] is None or o["color"] == p["color"]) for o in objs)
    if template == "sh_side_count":
        if not ann or ann["kind"] != "vline":
            raise ValueError("no vline annotation")
        side = (lambda o: o["cx"] < ann["x"]) if p["side"] == "left" else (lambda o: o["cx"] > ann["x"])
        return sum(side(o) and (p["color"] is None or o["color"] == p["color"]) for o in objs)
    raise KeyError(template)


def _unique_pairs(objs):
    cnt = Counter((o["color"], o["shape"]) for o in objs)
    return [o for o in objs if cnt[(o["color"], o["shape"])] == 1]


def make_question(template: str, scene: dict, rng: np.random.Generator) -> dict | None:
    meta = TEMPLATES[template]
    objs, ann = scene["objects"], scene.get("annotation")
    colors_present = sorted({o["color"] for o in objs})
    shapes_present = sorted({o["shape"] for o in objs})
    if len(objs) < 3:
        return None
    clear = float(scene.get("min_clearance", 16.0))
    margin = clear
    p: dict = {}
    options: list[str] = []

    if template == "sh_count_color":
        c = str(rng.choice(colors_present))
        p["color"] = c
        text = f"How many {c} shapes are there?"
        options = [str(i) for i in range(len(objs) + 1)]
    elif template == "sh_count_shape":
        s = str(rng.choice(shapes_present))
        p["shape"] = s
        text = f"How many {PLURAL[s]} are there?"
        options = [str(i) for i in range(len(objs) + 1)]
    elif template == "sh_count_color_shape":
        o = objs[int(rng.integers(len(objs)))]
        p.update(color=o["color"], shape=o["shape"])
        text = f"How many {o['color']} {PLURAL[o['shape']]} are there?"
        options = [str(i) for i in range(len(objs) + 1)]
    elif template == "sh_most_common_color":
        c = Counter(o["color"] for o in objs).most_common()
        if len(c) > 1 and c[0][1] == c[1][1]:
            return None
        text = "Which colour appears most often among the shapes?"
        options = colors_present
    elif template == "sh_extreme":
        s = str(rng.choice(shapes_present))
        cand = _where(objs, shape=s)
        if len(cand) < 2:
            return None
        d = str(rng.choice(["left", "right", "top", "bottom"]))
        coord = [o["cx"] if d in ("left", "right") else o["cy"] for o in cand]
        coord = sorted(coord) if d in ("left", "top") else sorted(coord, reverse=True)
        margin = abs(coord[1] - coord[0])
        p.update(shape=s, dir=d)
        word = {"left": "leftmost", "right": "rightmost", "top": "topmost", "bottom": "bottommost"}[d]
        text = f"What colour is the {word} {s}?"
        options = colors_present
    elif template == "sh_relation":
        uniq = _unique_pairs(objs)
        if len(uniq) < 2:
            return None
        i, j = rng.choice(len(uniq), size=2, replace=False)
        a, b = uniq[int(i)], uniq[int(j)]
        horizontal = bool(rng.random() < 0.5)
        rel = str(rng.choice(["left", "right"] if horizontal else ["above", "below"]))
        margin = abs(a["cx"] - b["cx"]) if horizontal else abs(a["cy"] - b["cy"])
        p.update(a=[a["color"], a["shape"]], b=[b["color"], b["shape"]], rel=rel)
        prep = {"left": "to the left of", "right": "to the right of", "above": "above", "below": "below"}[rel]
        text = f"Is the {_name(a)} {prep} the {_name(b)}?"
        options = ["yes", "no"]
    elif template == "sh_nearest":
        uniq = _unique_pairs(objs)
        if not uniq:
            return None
        ref = uniq[int(rng.integers(len(uniq)))]
        ds = sorted((float(np.hypot(o["cx"] - ref["cx"], o["cy"] - ref["cy"])), id(o)) for o in objs if o is not ref)
        if len(ds) < 2:
            return None
        margin = ds[1][0] - ds[0][0]
        p["ref"] = [ref["color"], ref["shape"]]
        text = f"Which shape is closest to the {_name(ref)}? Answer as '<colour> <shape>'."
        options = sorted({_name(o) for o in objs if o is not ref})
    elif template == "sh_region_count":
        if not ann or ann["kind"] != "box":
            return None
        color = str(rng.choice(colors_present)) if rng.random() < 0.5 else None
        p["color"] = color
        text = ("How many shapes are inside the dashed rectangle?" if color is None
                else f"How many {color} shapes are inside the dashed rectangle?")
        options = [str(i) for i in range(len(objs) + 1)]
    elif template == "sh_side_count":
        if not ann or ann["kind"] != "vline":
            return None
        color = str(rng.choice(colors_present)) if rng.random() < 0.5 else None
        side = str(rng.choice(["left", "right"]))
        p.update(color=color, side=side)
        text = (f"How many shapes are to the {side} of the vertical line?" if color is None
                else f"How many {color} shapes are to the {side} of the vertical line?")
        options = [str(i) for i in range(len(objs) + 1)]
    else:
        raise KeyError(template)

    if margin < MIN_GAP_PX and template in ("sh_extreme", "sh_relation", "sh_nearest"):
        return None
    try:
        ans = solve(template, p, scene)
    except ValueError:
        return None
    return dict(
        template=template, family="shapes", params=p, text=text, answer=ans,
        answer_type=meta["answer_type"], options=options, margin_px=round(float(margin), 2),
        skills=meta["skills"], depth=meta["depth"],
    )
