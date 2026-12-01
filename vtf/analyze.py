"""Analysis: dataset composition, model accuracy cross-tabs, skill-level strengths/weaknesses, error types, findings.

Model answers are cached per sample in <data>/results/<model>.jsonl, so an interrupted run resumes, a failed API call
never crashes the run (it is recorded as an error and scored wrong), and results are inspectable evidence.
"""
from __future__ import annotations

import json
import os
import re
import time
from collections import Counter, defaultdict

from .common import normalise_answer
from .evaluate import is_correct, make_answerer
from .pipeline import load_dataset

BASELINES = ("prior", "random", "oracle")


def _table(title: str, rows: list[list], header: list[str]) -> str:
    cols = list(zip(*([header] + [[str(c) for c in r] for r in rows])))
    w = [max(len(c) for c in col) for col in cols]
    line = lambda r: "  ".join(str(c).ljust(w[i]) for i, c in enumerate(r))
    return "\n".join([f"\n== {title} ==", line(header), "  ".join("-" * x for x in w)] + [line(r) for r in rows])


def composition(recs: list[dict]) -> str:
    out = []
    for key in ("family", "difficulty", "reasoning_depth"):
        c = Counter(r[key] for r in recs)
        out.append(_table(f"samples by {key}", [[k, v, f"{100 * v / len(recs):.0f}%"] for k, v in sorted(c.items())],
                          [key, "n", "share"]))
    sk = Counter(s for r in recs for s in r["skills"])
    out.append(_table("visual skills covered", [[k, v] for k, v in sk.most_common()], ["skill", "n"]))
    return "\n".join(out)


def _safe(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model)


def score(data: str, model: str, recs: list[dict], limit: int | None = None, verbose: bool = False) -> list[dict]:
    """Score `model` on the dataset, resuming from <data>/results/<model>.jsonl."""
    os.makedirs(os.path.join(data, "results"), exist_ok=True)
    path = os.path.join(data, "results", _safe(model) + ".jsonl")
    cache = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    cache[d["id"]] = d
    ans = make_answerer(model, recs)
    rows = recs[:limit] if limit else recs
    keys = ("pred", "correct", "error", "latency_s")
    out = []
    with open(path, "a") as f:
        for i, r in enumerate(rows):
            if r["id"] in cache:
                out.append(dict(r, **{k: cache[r["id"]][k] for k in keys}))
                continue
            t0, err, pred = time.perf_counter(), None, ""
            try:
                pred = str(ans(r, os.path.join(data, r["image"])))
            except Exception as e:  # noqa: BLE001  (an API hiccup must not lose the whole run)
                err = f"{type(e).__name__}: {e}"[:200]
            rec = dict(id=r["id"], pred=pred, correct=bool(err is None and is_correct(r, pred)), error=err,
                       latency_s=round(time.perf_counter() - t0, 2))
            f.write(json.dumps(rec) + "\n")
            f.flush()
            out.append(dict(r, **{k: rec[k] for k in keys}))
            if verbose and (i + 1) % 20 == 0:
                print(f"  [{model}] {i + 1}/{len(rows)}", flush=True)
    return out


def _acc(rows) -> str:
    return f"{100 * sum(x['correct'] for x in rows) / len(rows):.0f}% ({len(rows)})" if rows else "-"


def _pct(rows) -> float:
    return 100.0 * sum(x["correct"] for x in rows) / len(rows) if rows else float("nan")


def error_types(scored: list[dict]) -> Counter:
    c: Counter = Counter()
    for r in scored:
        if r["correct"]:
            continue
        if r.get("error"):
            c["api/runtime error"] += 1
            continue
        if not r["pred"].strip():
            c["empty reply"] += 1
            continue
        if r["answer_type"] == "number":
            m = re.search(r"-?\d+", r["pred"])
            if not m:
                c["no number in reply"] += 1
            elif abs(int(m.group()) - int(r["answer"])) == 1:
                c["off by one"] += 1
            else:
                c["off by more than one"] += 1
        else:
            n = normalise_answer(r["pred"], r["options"])
            opts = [o.lower() for o in r["options"]]
            c["wrong but valid option" if n in opts else "unparseable / not an option"] += 1
    return c


def unusable_rate(scored: list[dict]) -> float:
    """Share of replies that are errors, empty, or not even a parseable answer (setup/format problems, not vision)."""
    if not scored:
        return 0.0
    bad = 0
    for r in scored:
        if r.get("error") or not r["pred"].strip():
            bad += 1
        elif r["answer_type"] == "number":
            bad += re.search(r"-?\d+", r["pred"]) is None
        else:
            opts = [o.lower() for o in r["options"]]
            bad += normalise_answer(r["pred"], r["options"]) not in opts
    return bad / len(scored)


WARN = ("WARNING: {p:.0f}% of this model's replies were empty or not a usable answer. The accuracy below reflects "
        "setup / answer-format problems, NOT vision ability. Run `python -m vtf probe` and fix this before drawing conclusions.")


def accuracy_report(scored: list[dict], model: str) -> str:
    fams = sorted({r["family"] for r in scored})
    levels = ["easy", "medium", "hard"]
    rows = [[f] + [_acc([r for r in scored if r["family"] == f and r["difficulty"] == lv]) for lv in levels]
            + [_acc([r for r in scored if r["family"] == f])] for f in fams]
    rows.append(["ALL"] + [_acc([r for r in scored if r["difficulty"] == lv]) for lv in levels] + [_acc(scored)])
    out = [_table(f"[{model}] accuracy: family x difficulty", rows, ["family"] + levels + ["all"])]
    by_t = defaultdict(list)
    for r in scored:
        by_t[r["template"]].append(r)
    trows = sorted(([t, _acc(v), v[0]["reasoning_depth"], ",".join(v[0]["skills"][:2])] for t, v in by_t.items()),
                   key=lambda x: int(x[1].split("%")[0]))
    out.append(_table(f"[{model}] hardest templates first", trows, ["template", "accuracy", "depth", "skills"]))
    by_s = defaultdict(list)
    for r in scored:
        for s in r["skills"]:
            by_s[s].append(r)
    srows = sorted(([s, _acc(v)] for s, v in by_s.items()), key=lambda x: int(x[1].split("%")[0]))
    out.append(_table(f"[{model}] accuracy by visual skill (weakest first)", srows, ["skill", "accuracy"]))
    out.append(_table(f"[{model}] accuracy by reasoning depth",
                      [[k, _acc([r for r in scored if r["reasoning_depth"] == k])] for k in sorted({r["reasoning_depth"] for r in scored})],
                      ["depth", "accuracy"]))
    et = error_types(scored)
    if et:
        out.append(_table(f"[{model}] error types", [[k, v] for k, v in et.most_common()], ["type", "count"]))
    ur = unusable_rate(scored)
    if ur > 0.5 and model not in BASELINES:
        out.append("\n" + WARN.format(p=100 * ur))
    lat = [r["latency_s"] for r in scored if r.get("latency_s") is not None]
    if lat:
        out.append(f"\n[{model}] mean latency {sum(lat) / len(lat):.2f}s per question, "
                   f"{sum(1 for r in scored if r.get('error'))} errors")
    return "\n".join(out)


def findings_markdown(all_scored: dict[str, list[dict]]) -> str:
    """Plain-language strengths/weaknesses computed from the results (no hand-written claims)."""
    L = ["# Findings: model strengths and weaknesses", "",
         "Every statement is computed from `results/*.jsonl` by `python -m vtf analyze`; nothing is hand-edited.", ""]
    real = {m: s for m, s in all_scored.items() if m not in BASELINES}
    for m, sc in {**real, **{k: v for k, v in all_scored.items() if k in BASELINES}}.items():
        kind = "baseline" if m in BASELINES else "model"
        L += [f"## {m} ({kind}, n={len(sc)}): overall {_pct(sc):.0f}%", ""]
        if len(sc) < 60 and m not in BASELINES:
            L.append(f"- *Small sample (n={len(sc)}): preliminary. Differences under about 20 points, and any per-chart-type "
                     f"or per-skill number based on a handful of questions, are within noise.*")
        by_f = {f: _pct([r for r in sc if r["family"] == f]) for f in sorted({r["family"] for r in sc})}
        best, worst = max(by_f, key=by_f.get), min(by_f, key=by_f.get)
        L.append(f"- Chart/scene type: strongest **{best}** ({by_f[best]:.0f}%), weakest **{worst}** ({by_f[worst]:.0f}%).")
        lv = {l: _pct([r for r in sc if r["difficulty"] == l]) for l in ("easy", "medium", "hard")}
        L.append(f"- Difficulty: easy {lv['easy']:.0f}%, medium {lv['medium']:.0f}%, hard {lv['hard']:.0f}% "
                 f"(easy to hard: {lv['hard'] - lv['easy']:+.0f} points).")
        dp = {d: _pct([r for r in sc if r["reasoning_depth"] == d]) for d in sorted({r["reasoning_depth"] for r in sc})}
        L.append("- Reasoning depth: " + ", ".join(f"depth {d} {v:.0f}%" for d, v in dp.items()) + ".")
        by_s = defaultdict(list)
        for r in sc:
            for s in r["skills"]:
                by_s[s].append(r)
        ranked = sorted((_pct(v), s, len(v)) for s, v in by_s.items() if len(v) >= 5)
        if ranked:
            L.append("- Weakest skills: " + "; ".join(f"{s.replace('_', ' ')} {p:.0f}% (n={n})" for p, s, n in ranked[:3]) + ".")
            L.append("- Strongest skills: " + "; ".join(f"{s.replace('_', ' ')} {p:.0f}% (n={n})" for p, s, n in ranked[-3:][::-1]) + ".")
        ur = unusable_rate(sc)
        if ur > 0.5 and m not in BASELINES:
            L.append("- **" + WARN.format(p=100 * ur) + "**")
        et = error_types(sc)
        if et:
            L.append(f"- Most common error: {et.most_common(1)[0][0]} ({et.most_common(1)[0][1]} cases).")
        L.append("")
    if real and "prior" in all_scored:
        pr = _pct(all_scored["prior"])
        for m, sc in real.items():
            gap = _pct(sc) - pr
            small = len(sc) < 30
            L.append(f"- **{m}** vs question-only prior baseline ({pr:.0f}%): {gap:+.0f} points, "
                     + ("too few questions to conclude anything." if small else
                        "evidence that it uses the image." if gap > 10 else "little evidence that it uses the image."))
    return "\n".join(L) + "\n"


def chart(all_scored: dict[str, list[dict]], path: str) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False
    levels = ["easy", "medium", "hard"]
    fig, ax = plt.subplots(figsize=(7, 4))
    w = 0.8 / max(len(all_scored), 1)
    for i, (m, sc) in enumerate(all_scored.items()):
        ax.bar([x + i * w for x in range(3)], [_pct([r for r in sc if r["difficulty"] == lv]) for lv in levels], w, label=m)
    ax.set_xticks([x + 0.4 - w / 2 for x in range(3)])
    ax.set_xticklabels(levels)
    ax.set_ylabel("accuracy (%)")
    ax.set_ylim(0, 105)
    ax.set_title("Accuracy by difficulty")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    return True


def run(data: str, models: list[str], limit: int | None = None) -> str:
    recs = load_dataset(data)
    parts = [composition(recs)]
    scored_all = {}
    for m in models:
        sc = score(data, m, recs, limit, verbose=True)
        scored_all[m] = sc
        parts.append(accuracy_report(sc, m))
    if models:
        if chart(scored_all, os.path.join(data, "accuracy_by_difficulty.png")):
            parts.append(f"\nchart saved: {os.path.join(data, 'accuracy_by_difficulty.png')}")
        with open(os.path.join(data, "FINDINGS.md"), "w") as f:
            f.write(findings_markdown(scored_all))
        parts.append(f"findings saved: {os.path.join(data, 'FINDINGS.md')}")
    text = "\n".join(parts)
    with open(os.path.join(data, "ANALYSIS.txt"), "w") as f:
        f.write(text + "\n")
    return text
