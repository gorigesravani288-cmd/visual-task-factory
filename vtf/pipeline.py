"""End-to-end pipeline: sample scene -> question (with margin gate) -> render -> PIXEL VERIFY -> keep.

Every kept sample has been re-answered from its saved PNG by an independent verifier.
Samples that fail any gate are resampled; rejection reasons are counted and reported.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter

from PIL import Image

from . import __version__
from .common import LEVELS, LEVEL_WEIGHTS, VerificationError, sample_rng, sha256_file
from .families import DEFAULT_FAMILIES, FAMILIES, try_once, verify_image

MAX_ATTEMPTS = 80


def _try_sample(family, template, level, rng):
    return try_once(family, template, level, rng)


def _verify(family: str, path: str, scene: dict, q: dict):
    return verify_image(family, path, scene, q["template"], q["params"])


def build_dataset(n: int, seed: int, out: str, families=DEFAULT_FAMILIES, levels=None, quiet=False) -> dict:
    t0 = time.time()
    os.makedirs(os.path.join(out, "images"), exist_ok=True)
    templates = {f: list(FAMILIES[f]["qa"].TEMPLATES) for f in families}
    rejects: Counter = Counter()
    records = []
    for i in range(n):
        family = families[i % len(families)]
        tmpl = templates[family][(i // len(families)) % len(templates[family])]  # balanced round-robin
        rng = sample_rng(seed, i)
        level = levels[i % len(levels)] if levels else str(rng.choice(LEVELS, p=LEVEL_WEIGHTS))
        rec = None
        for attempt in range(MAX_ATTEMPTS):
            res, why = _try_sample(family, tmpl, level, rng)
            if res is None:
                rejects[why] += 1
                continue
            scene, q = res
            img = FAMILIES[family]["render"].render(scene, rng)
            rel = f"images/{family}_{i:05d}.png"
            path = os.path.join(out, rel)
            img.save(path, optimize=False)
            try:
                v_ans, measured = _verify(family, path, scene, q)
            except (VerificationError, ValueError) as e:
                rejects["verifier_error"] += 1
                continue
            if str(v_ans) != str(q["answer"]):
                rejects["verifier_disagrees"] += 1
                continue
            rec = dict(
                id=f"{family}_{i:05d}", family=family, image=rel, question=q["text"], answer=str(q["answer"]),
                answer_type=q["answer_type"], options=q["options"], template=q["template"], skills=q["skills"],
                reasoning_depth=q["depth"], difficulty=level, params=q["params"],
                tolerance=0, margin_px=q["margin_px"], seed=seed, index=i, attempts=attempt + 1,
                image_sha256=sha256_file(path),
                verification=dict(method="pixel-v1", independent_answer=str(v_ans), agrees=True,
                                  n_detected=len(measured.get("objects", measured.get("values", measured.get("series", []))))),
                scene=scene,
            )
            break
        if rec is None:
            rejects["gave_up"] += 1
            continue
        records.append(rec)
        if not quiet and (i + 1) % 50 == 0:
            print(f"  generated {i + 1}/{n}")
    with open(os.path.join(out, "dataset.jsonl"), "w") as f:
        for r in records:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    stats = dict(version=__version__, seed=seed, requested=n, kept=len(records), rejects=dict(rejects),
                 seconds=round(time.time() - t0, 1), families=list(families))
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(stats, f, indent=2)
    return stats


def load_dataset(out: str) -> list[dict]:
    with open(os.path.join(out, "dataset.jsonl")) as f:
        return [json.loads(line) for line in f if line.strip()]


def reverify(out: str) -> dict:
    """Re-run the independent verifier on every saved image (auditing step)."""
    ok, bad = 0, []
    for r in load_dataset(out):
        path = os.path.join(out, r["image"])
        try:
            if sha256_file(path) != r["image_sha256"]:
                raise VerificationError("image hash mismatch")
            ans, _ = _verify(r["family"], path, r["scene"], dict(template=r["template"], params=r["params"]))
            if str(ans) != r["answer"]:
                raise VerificationError(f"{ans} != {r['answer']}")
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad.append((r["id"], str(e)))
    return dict(passed=ok, failed=len(bad), failures=bad[:10])
