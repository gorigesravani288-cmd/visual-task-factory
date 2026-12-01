"""'X-ray' overlay: draws what the independent verifier measured on top of the image (for live demos)."""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..common import get_font

CYAN = (0, 200, 220)
INK = (0, 70, 90)


def _tag(d, xy, text, size=13):
    f = get_font(size)
    x, y = xy
    w = d.textlength(text, font=f)
    d.rectangle([x - w / 2 - 3, y - 9, x + w / 2 + 3, y + 9], fill=(255, 255, 255), outline=CYAN)
    d.text((x, y), text, fill=INK, font=f, anchor="mm")


def draw_overlay(img: Image.Image, family: str, measured: dict) -> Image.Image:
    out = img.convert("RGB").copy()
    d = ImageDraw.Draw(out)
    dbg = measured.get("debug", {})
    if family == "bars":
        d.line([(100, dbg["y0"]), (800, dbg["y0"])], fill=CYAN, width=1)
        for (cx, top), v in zip(dbg["tops"], measured["values"]):
            d.line([(cx - 28, top), (cx + 28, top)], fill=CYAN, width=2)
            _tag(d, (cx, top - 14), f"read {v}")
        if dbg.get("threshold_y") is not None:
            _tag(d, (770, dbg["threshold_y"] - 14), f"line = {measured['threshold']}")
    elif family == "lines":
        for name, pts in dbg["points"].items():
            for (x, y), v in zip(pts, measured["series"][name]):
                d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=CYAN, width=2)
                _tag(d, (x, y + 22), str(v), 12)
    elif family == "pies":
        for (x, y), raw, v in zip(dbg["centroids"], dbg["pct_raw"], measured["values"]):
            _tag(d, (x, y), f"{raw:.1f}% -> {v}%", 13)
    elif family == "shapes":
        for o in measured["objects"]:
            d.rectangle([o["cx"] - o["w"] / 2, o["cy"] - o["h"] / 2, o["cx"] + o["w"] / 2, o["cy"] + o["h"] / 2],
                        outline=CYAN, width=2)
            _tag(d, (o["cx"], o["cy"] - o["h"] / 2 - 12), f"{o['color']} {o['shape']}", 11)
        ann = measured.get("annotation")
        if ann and ann["kind"] == "box":
            d.rectangle(ann["box"], outline=(255, 0, 140), width=2)
        elif ann and ann["kind"] == "vline":
            d.line([(ann["x"], 0), (ann["x"], out.height)], fill=(255, 0, 140), width=2)
    return out


def summarise(family: str, measured: dict) -> list[str]:
    if family == "bars":
        s = [f"{c}: {v}" for c, v in zip(measured["categories"], measured["values"])]
        if measured.get("threshold") is not None:
            s.append(f"red line at {measured['threshold']}")
        return s
    if family == "lines":
        return [f"{n} line: {v}" for n, v in measured["series"].items()]
    if family == "pies":
        return [f"{c}: {v}%" for c, v in zip(measured["categories"], measured["values"])]
    s = [f"{len(measured['objects'])} shapes found"]
    s += [f"{o['color']} {o['shape']} at ({o['cx']:.0f}, {o['cy']:.0f})" for o in measured["objects"]]
    if measured.get("annotation"):
        s.append(f"annotation: {measured['annotation']['kind']}")
    return s
