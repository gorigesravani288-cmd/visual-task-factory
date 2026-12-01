"""CLI:  python -m vtf run | verify | report | eval | demo"""
from __future__ import annotations

import argparse
import json
import sys

from .pipeline import build_dataset, reverify


def run_all(a) -> int:
    import os
    import subprocess

    from .analyze import run as analyze_run
    from .mutate import run as mutate_run
    from .report import write_report

    ev = os.path.join(a.out, "evidence")
    os.makedirs(ev, exist_ok=True)
    print("[1/6] generating + verifying samples ...", flush=True)
    stats = build_dataset(a.n, a.seed, a.out)
    print(f"      kept {stats['kept']}/{stats['requested']}  rejects={stats['rejects']}", flush=True)
    print("[2/6] validation report ...", flush=True)
    m = write_report(a.out)
    print("[3/6] independent audit of every saved PNG ...", flush=True)
    audit = reverify(a.out)
    with open(os.path.join(ev, "audit.json"), "w") as f:
        json.dump(audit, f, indent=2)
    print("[4/6] mutation testing of the validation gate ...", flush=True)
    mut = mutate_run(a.out, limit=min(120, a.n))
    print("[5/6] model analysis ...", flush=True)
    analyze_run(a.out, [x for x in a.models.split(",") if x])
    if a.with_tests:
        print("[6/6] unit tests ...", flush=True)
        with open(os.path.join(ev, "unit_tests.log"), "w") as f:
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], stdout=f, stderr=subprocess.STDOUT)
    summary = [
        "# Evidence summary", "",
        f"- Samples kept: {stats['kept']} / {stats['requested']} (seed {a.seed}); rejected during generation: {stats['rejects']}",
        f"- Independent pixel audit: {audit['passed']} passed, {audit['failed']} failed",
        f"- Mutation testing: label mutants rejected {mut['label_kill_rate_pct']}%, image mutants rejected "
        f"{mut['image_kill_rate_pct']}% (n={mut['image_mutants']}), verifier fidelity {mut['verifier_fidelity_pct']}%",
        f"- Duplicates: images {m['variation']['duplicate_images']}, questions {m['variation']['duplicate_questions']}",
        f"- Min decision margin (px): {m['validity']['min_decision_margin_px']}",
        "", "Files: `../REPORT.md`, `../metrics.json`, `mutation_report.md`, `audit.json`, `../ANALYSIS.txt`, `../FINDINGS.md`, `../results/`",
    ]
    with open(os.path.join(ev, "SUMMARY.md"), "w") as f:
        f.write("\n".join(summary) + "\n")
    print("\n".join(summary))
    return 0 if audit["failed"] == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vtf", description="Visual Task Factory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="generate + verify + report in one command")
    r.add_argument("--n", type=int, default=300)
    r.add_argument("--seed", type=int, default=42)
    r.add_argument("--out", default="out")
    r.add_argument("--families", default="bars,lines,pies,shapes")
    r.add_argument("--levels", default="", help="comma list to force, e.g. easy,hard (default: weighted mix)")
    r.add_argument("--no-report", action="store_true")
    v = sub.add_parser("verify", help="re-verify every image of an existing dataset")
    v.add_argument("--data", default="out")
    p = sub.add_parser("report", help="(re)build REPORT.md / metrics.json / gallery.html")
    p.add_argument("--data", default="out")
    e = sub.add_parser("eval", help="benchmark a model: oracle | random | prior | ollama:<model>")
    e.add_argument("--data", default="out")
    e.add_argument("--model", default="prior")
    e.add_argument("--limit", type=int, default=None)
    an = sub.add_parser("analyze", help="composition + accuracy tables for one or more models")
    an.add_argument("--data", default="out")
    an.add_argument("--models", default="prior,random", help="comma list: oracle,random,prior,ollama:<m>,openai:<m>,anthropic:<m>")
    an.add_argument("--limit", type=int, default=None, help="score only the first N samples (cheap trial runs)")
    al = sub.add_parser("all", help="END-TO-END: generate -> verify -> report -> audit -> mutation test -> model analysis -> evidence/")
    al.add_argument("--n", type=int, default=150)
    al.add_argument("--seed", type=int, default=42)
    al.add_argument("--out", default="out")
    al.add_argument("--models", default="prior,random,oracle", help="extra models are appended, e.g. ollama:llava")
    al.add_argument("--with-tests", action="store_true", help="also run the unit tests into evidence/unit_tests.log")
    pr = sub.add_parser("probe", help="try a model on 3 questions and print its RAW replies (1-2 minutes; do this first)")
    pr.add_argument("--data", default="out")
    pr.add_argument("--model", required=True, help="e.g. ollama:gemma3:4b")
    pr.add_argument("--n", type=int, default=3)
    mu = sub.add_parser("mutate", help="mutation-test the validation gate (wrong labels / edited images must be caught)")
    mu.add_argument("--data", default="out")
    mu.add_argument("--limit", type=int, default=120)
    dm = sub.add_parser("demo", help="launch the live demo in your browser")
    dm.add_argument("--port", type=int, default=8000)
    dm.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "run":
        levels = tuple(x for x in a.levels.split(",") if x) or None
        stats = build_dataset(a.n, a.seed, a.out, tuple(a.families.split(",")), levels)
        print(json.dumps(stats, indent=2))
        if not a.no_report:
            from .report import write_report
            m = write_report(a.out)
            print(f"verification pass rate: {m['validity']['independent_pixel_verification_pass_rate']*100:.1f}%")
            print(f"report: {a.out}/REPORT.md   gallery: {a.out}/gallery.html")
    elif a.cmd == "verify":
        res = reverify(a.data)
        print(json.dumps(res, indent=2))
        return 0 if res["failed"] == 0 else 1
    elif a.cmd == "report":
        from .report import write_report
        write_report(a.data)
        print(f"wrote {a.data}/REPORT.md")
    elif a.cmd == "all":
        return run_all(a)
    elif a.cmd == "probe":
        import os
        import time

        from .common import normalise_answer
        from .evaluate import is_correct, make_answerer
        from .pipeline import load_dataset
        recs = load_dataset(a.data)
        pick = [next(r for r in recs if r["family"] == f and r["difficulty"] == "easy") for f in ("bars", "pies", "shapes", "lines")][:a.n]
        ans = make_answerer(a.model, recs)
        usable = 0
        for r in pick:
            t0 = time.perf_counter()
            try:
                pred = str(ans(r, os.path.join(a.data, r["image"])))
            except Exception as e:  # noqa: BLE001
                pred = f"<ERROR {type(e).__name__}: {e}>"
            dt = time.perf_counter() - t0
            ok = is_correct(r, pred)
            usable += bool(pred.strip()) and not pred.startswith("<ERROR")
            print(f"\nQ: {r['question']}\n   truth: {r['answer']}\n   model said: {pred!r}\n   {'CORRECT' if ok else 'wrong'}   ({dt:.0f}s)")
        print(f"\n{usable}/{len(pick)} replies were non-empty. " + ("Looks usable: go ahead with `analyze`." if usable == len(pick) else "Model gave empty/failed replies: try a different model before running `analyze`."))
    elif a.cmd == "mutate":
        from .mutate import run
        print(json.dumps(run(a.data, a.limit), indent=2))
    elif a.cmd == "analyze":
        from .analyze import run
        print(run(a.data, [m for m in a.models.split(",") if m], a.limit))
    elif a.cmd == "demo":
        from .demo.server import serve
        serve(a.port, not a.no_browser)
    elif a.cmd == "eval":
        from .evaluate import evaluate
        print(json.dumps(evaluate(a.data, a.model, a.limit), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
