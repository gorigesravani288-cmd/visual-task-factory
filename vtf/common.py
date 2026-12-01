"""Shared helpers: deterministic RNG, fonts, difficulty levels, answer normalisation."""
from __future__ import annotations

import functools
import hashlib
import re
from typing import Sequence

import numpy as np
from PIL import ImageFont

LEVELS = ("easy", "medium", "hard")
LEVEL_WEIGHTS = (0.25, 0.40, 0.35)


def sample_rng(seed: int, index: int) -> np.random.Generator:
    """Independent stream per sample: sample i is identical regardless of dataset size."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), int(index)]))


import os

_BUNDLED_FONT = os.path.join(os.path.dirname(__file__), "assets", "DejaVuSans.ttf")


@functools.lru_cache(maxsize=32)
def get_font(size: int):
    """Bundled DejaVu Sans first, so text renders identically on Windows, macOS, Linux and Docker."""
    try:
        return ImageFont.truetype(_BUNDLED_FONT, size)
    except OSError:
        pass
    for name in ("DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        import os

        import matplotlib  # optional: ships DejaVu

        p = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans.ttf")
        return ImageFont.truetype(p, size)
    except Exception:
        pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_NUM_WORDS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split()
    )
}


def normalise_answer(text: str, options: Sequence[str] | None = None, numeric: bool = False) -> str:
    """Map free-form model output to a canonical answer string."""
    t = str(text).strip().lower()
    t = re.sub(r"[\*\"'`]", "", t)
    if numeric:
        m = re.search(r"-?\d+(?:\.\d+)?", t)
        if m:
            v = float(m.group())
            return str(int(round(v))) if abs(v - round(v)) < 1e-9 else str(v)
        for w, i in _NUM_WORDS.items():
            if re.search(rf"\b{w}\b", t):
                return str(i)
        return t
    t = t.strip(" .!\n")
    if options and set(options) == {"yes", "no"}:
        if re.match(r"^(yes|true)\b", t):
            return "yes"
        if re.match(r"^(no|false)\b", t):
            return "no"
    if options:
        low = [o.lower() for o in options]
        if t in low:
            return t
        hits = [o for o in low if re.search(rf"\b{re.escape(o)}\b", t)]
        if len(hits) == 1:
            return hits[0]
    return t


class VerificationError(Exception):
    """Raised when an image does not contain enough evidence to answer the question."""
