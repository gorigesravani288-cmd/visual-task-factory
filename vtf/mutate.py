"""Mutation testing for the validation gate ("do our checks detect deliberately broken data?").

Two mutant families, both applied to *already accepted* samples:

1. LABEL mutants: replace the reference answer with a plausible wrong one (another option, or +/-1 for numbers).
   Expected: the independent verifier's answer on the original image disagrees -> the gate would reject it.
2. IMAGE mutants: edit the scene so the TRUE answer changes (change a value, move 5 % between pie slices,
   delete or recolour a shape...), re-render, keep the OLD label. Expected: the verifier answer on the mutated
   image differs from the stale label (rejected) AND equals the new ground truth (verifier fidelity).
   Mutants that happen not to change the answer are "equivalent" and excluded from the score.
"""
from __future__ import annotations

import copy
import json
import os
from collections import defaultdict

import numpy as np

from .common import VerificationError, sample_rng
from .families import FAMILIES, verify_image
from .pipeline import load_dataset
from .render.shapes import PALETTE as SHAPE_COLORS


def _mut_bars(s, rng):
    q = s["quantum"]
    i = int(rng.integers(len(s["values"])))
    k = s["values"][i] // q
    cand = [x for x in range(3, 49) if abs(x - k) >= 3]
    s["values"][i] = int(rng.choice(cand)) * q
    return s


def _mut_lines(s, rng):
    q, names = s["quantum"], list(s["series"])
    nm = str(rng.choice(names))
    i = int(rng.integers(len(s["categories"])))
    others = [s["series"][o][i] // q for o in names if o != nm]
    cur = s["series"][nm][i] // q
    cand = [x for x in range(3, 49) if abs(x - cur) >= 3 and all(abs(x - o) >= 2 for o in others)]
    if not cand:
        return None
    s["series"][nm][i] = int(rng.choice(cand)) * q
    return s


def _mut_pies(s, rng):
    v = s["values"]
    donors = [i for i, x in enumerate(v) if x >= 10]
    if not donors:
        return None
    i = int(rng.choice(donors))
    j = int(rng.choice([k for k in range(len(v)) if k != i]))
    v[i] -= 5
    v[j] += 5
    return s


def _mut_shapes(s, rng):
    objs = s["objects"]
    if rng.random() < 0.5 and len(objs) > 3:
        objs.pop(int(rng.integers(len(objs))))
    else:
        o = objs[int(rng.integers(len(objs)))]
        o["color"] = str(rng.choice([c for c in SHAPE_COLORS if c != o["color"]]))
    return s


MUTATORS = {"bars": _mut_bars, "lines": _mut_lines, "pies": _mut_pies, "shapes": _mut_shapes}


def _wrong_label(rec, rng):
    a = rec["answer"]
    if rec["answer_type"] == "number":
        return str(int(a) + int(rng.choice([-1, 1]))) if int(a) > 0 else str(int(a) + 1)
    alts = [o for o in rec["options"] if str(o) != a]
    return str(rng.choice(alts)) if alts else None


def run(data: str, limit: int = 120, seed: int = 7) -> dict:
    recs = load_dataset(data)[:limit]
    stat = defaultdict(lambda: defaultdict(int))
    examples = []
    for n, r in enumerate(recs):
        fam = r["family"]
        rng = sample_rng(seed, n)
        st = stat[fam]
        # ---- label mutant
        from PIL import Image
        orig = Image.open(os.path.join(data, r["image"])).convert("RGB")
        wrong = _wrong_label(r, rng)
        if wrong is not None:
            v_ans, _ = verify_image(fam, orig, r["scene"], r["template"], r["params"])
            st["label_mutants"] += 1
            st["label_killed"] += str(v_ans) != wrong
        # ---- image mutant: search (cheaply, without rendering) for an edit that really changes the answer
        scene = truth = None
        for _try in range(25):
            cand = MUTATORS[fam](copy.deepcopy(r["scene"]), rng)
            if cand is None:
                continue
            try:
                t = FAMILIES[fam]["qa"].solve(r["template"], r["params"], cand)
            except (ValueError, KeyError, IndexError):
                continue  # question no longer well-defined on this mutant
            if str(t) == r["answer"]:
                st["equivalent_excluded"] += 1  # edit left the answer unchanged -> not a valid mutant
                continue
            scene, truth = cand, t
            break
        if scene is None:
            continue
        st["image_mutants"] += 1
        img = FAMILIES[fam]["render"].render(scene, rng)
        try:
            v_ans, _ = verify_image(fam, img, scene, r["template"], r["params"])
        except (VerificationError, ValueError, KeyError, IndexError):
            st["image_refused"] += 1  # verifier refuses = also a detection
            st["image_killed"] += 1
            continue
        killed = str(v_ans) != r["answer"]
        st["image_killed"] += killed
        st["verifier_matches_new_truth"] += str(v_ans) == str(truth)
        if not killed and len(examples) < 5:
            examples.append(dict(id=r["id"], template=r["template"], old=r["answer"], new_truth=str(truth), verifier=str(v_ans)))
    tot = defaultdict(int)
    for st in stat.values():
        for k, v in st.items():
            tot[k] += v
    pct = lambda a, b: round(100.0 * a / b, 1) if b else None
    out = dict(
        samples_mutated=len(recs),
        label_mutants=tot["label_mutants"], label_kill_rate_pct=pct(tot["label_killed"], tot["label_mutants"]),
        image_mutants=tot["image_mutants"], image_kill_rate_pct=pct(tot["image_killed"], tot["image_mutants"]),
        verifier_fidelity_pct=pct(tot["verifier_matches_new_truth"], tot["image_mutants"] - tot["image_refused"]),
        verifier_refusals=tot["image_refused"], equivalent_mutants_excluded=tot["equivalent_excluded"],
        per_family={f: dict(label_kill_pct=pct(s["label_killed"], s["label_mutants"]),
                            image_kill_pct=pct(s["image_killed"], s["image_mutants"]),
                            image_mutants=s["image_mutants"]) for f, s in stat.items()},
        survivors=examples,
    )
    os.makedirs(os.path.join(data, "evidence"), exist_ok=True)
    with open(os.path.join(data, "evidence", "mutation_report.json"), "w") as f:
        json.dump(out, f, indent=2)
    lines = [
        "# Mutation testing of the validation gate", "",
        f"- Samples mutated: **{out['samples_mutated']}**",
        f"- Label mutants (wrong reference answer injected): {out['label_mutants']} -> **{out['label_kill_rate_pct']}% rejected**",
        f"- Image mutants (picture edited so the true answer changes, old label kept): {out['image_mutants']} -> "
        f"**{out['image_kill_rate_pct']}% rejected** (verifier refused {out['verifier_refusals']})",
        f"- Verifier fidelity on mutants (its answer equals the NEW ground truth): **{out['verifier_fidelity_pct']}%**",
        f"- Equivalent mutants excluded (edit did not change the answer): {out['equivalent_mutants_excluded']}", "",
        "| family | label mutants killed | image mutants killed | image mutants |", "|---|---|---|---|",
    ] + [f"| {f} | {d['label_kill_pct']}% | {d['image_kill_pct']}% | {d['image_mutants']} |" for f, d in out["per_family"].items()]
    if examples:
        lines += ["", "## Surviving mutants (investigate)", ""] + [f"- {e}" for e in examples]
    with open(os.path.join(data, "evidence", "mutation_report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    return out
