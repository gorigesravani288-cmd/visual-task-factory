# Visual Task Factory

**An automated pipeline that generates images, questions about them, and reference answers that are proven correct,
then uses them to test where AI vision models succeed and fail.**

Built for the Innodata AI Hackathon, **Track 2: Visual Problem & Model Evaluation**.
Author: Sravani Gorige (solo participant)

---

## 1. The problem I chose
Charts and diagrams are everywhere (business reports, dashboards, textbooks), and AI models are increasingly asked to read them.
A model that misreads a bar height, a pie share or a line crossing can give a confident but wrong answer. Most tests for this are
hand-labelled, small, and nobody can prove the labels are right.

**My visual problem:** can a model reliably read charts and simple spatial scenes, and *which specific skills* does it get wrong?

## 2. What I built
A factory that creates fresh test tasks on demand, and checks them before using them:

1. **Generate** an image from a random seed, together with a question and its true answer.
2. **Verify** the answer with a *separate* program that looks only at the finished PNG (colour segmentation, shape detection,
   gridline calibration, pixel areas), the way a person would read it. Only samples where both agree are kept.
3. **Evaluate** any vision model on the kept tasks and report accuracy by chart type, difficulty, skill and error type.

| Image family | What a model must do | Question types |
|---|---|---|
| Bar charts | read values against the axis, rank, do arithmetic, compare to a reference line | max, min, rank, compare, value, difference, sum, count-above-line, above-average |
| Line charts (1 to 3 lines) | follow trends, compare lines, spot crossings | peak, trough, value, rise, count-ups, higher-at, crossings |
| Pie / donut charts | estimate shares from area | largest, smallest, rank, compare, value, sum, over-threshold, count-over |
| Spatial scenes (coloured shapes) | count, bind colour to shape, judge position and distance | counts, most-common colour, extreme, relation, nearest, inside-box, side-of-line |

In total: **4 image families, 33 question templates, 23 tagged visual skills, 3 difficulty levels, reasoning depth 1 to 3.**
Hard mode adds noise, clutter, close values, donut charts, unlabeled single-colour bars and three overlapping lines.

## 3. Why the answers can be trusted
- **Correct by construction.** The scene is drawn from a symbolic description, so the true answer exists before the image does.
- **Independent verification.** `vtf/verify/` re-derives every answer from the saved PNG only. It never sees the generator's values.
- **Ambiguity gate.** Each question records the smallest pixel difference its answer depends on (at least 5 px for charts, 24 px for spatial
  relations). Anything closer is rejected and re-drawn.
- **Fair images.** Shapes never overlap or straddle the box or line they are counted against; line markers never touch; pie shares are
  multiples of 5%.
- **Negative controls.** Blank and random-noise images are refused by the verifier, and swapping the image changes the answer.
- **Mutation testing.** I deliberately inject wrong answers and edit images so the true answer changes. The validation gate rejected
  **100% of 120 wrong-label mutants and 100% of 98 edited-image mutants**, and the verifier's answer matched the new truth every time.
- **No shortcut by guessing.** A question-only baseline (leave-one-out, so it cannot memorise) scores about **10%** on 240 samples.

## 4. Results so far
| Check | Result |
|---|---|
| Samples generated and verified from pixels | 240 / 240 (seed 42) |
| Independent audit of every saved PNG | 240 passed, 0 failed |
| Duplicate images / questions | 0 / 0 |
| Unit tests | 20 passing |
| Question-only baseline / random baseline / oracle | about 10% / about 18% / 100% |

**Model findings (preliminary).** I ran `gemma3:4b` locally through Ollama on a laptop CPU (about 2 minutes per question). On the first
21 questions it scored **38%**, against **10%** for both guessing baselines, and it did better on easy questions (57%) than hard (25%).
That sample is too small for firm conclusions, so treat it as a first look. See `results/FINDINGS.md` and `results/model_answers/`.
All findings are produced by code from the saved answers, not written by hand.

## 5. Quick start
Needs Python 3.10 or newer. Nothing paid, no GPU, no internet needed to generate and verify.

**Windows:** double-click `run.bat`. **macOS / Linux:** `./run.sh`.
Both create a clean virtual environment and run the full pipeline. Or by hand:
```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m vtf all --n 240 --seed 42 --out out --with-tests
```
`all` runs: generate, verify, report, audit, mutation test, baseline analysis, and writes `out/evidence/`.

| Command | What it does |
|---|---|
| `python -m vtf run --n 120 --seed 42 --out out` | generate and verify a dataset, write `REPORT.md` and `gallery.html` |
| `python -m vtf verify --data out` | re-verify every saved image from its pixels |
| `python -m vtf mutate --data out` | mutation-test the validation gate |
| `python -m vtf probe --data out --model ollama:gemma3:4b` | try a model on 3 questions and print its raw replies (do this first) |
| `python -m vtf analyze --data out --models prior,random,ollama:gemma3:4b --limit 40` | accuracy tables and `FINDINGS.md` (answers are cached, so it resumes) |
| `python -m vtf demo` | live browser demo with a "verifier X-ray" |
| `python -m unittest discover -s tests -v` | run the tests |

### Evaluating a model
- **Free, local:** install [Ollama](https://ollama.com), then `ollama pull gemma3:4b` and use `ollama:gemma3:4b`.
- **API models:** `anthropic:<model>` (key in `ANTHROPIC_API_KEY`) or `openai:<model>` (key in `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`).
  Keys are read from environment variables and never written to disk.
- Run `probe` first. If most replies are empty or not answers, the tool warns you instead of reporting a misleading score.

### Docker, or no Docker
```bash
docker build -t vtf .
docker run --rm -v "$PWD/out:/data/out" vtf        # full pipeline + tests; results in ./out
```
Without Docker, `run.bat` / `run.sh` give an isolated environment. A GitHub Actions workflow (`.github/workflows/ci.yml`) also builds the
image and runs the pipeline inside it. Text is drawn with a bundled font, so images look the same on every operating system.

## 6. The live demo
`python -m vtf demo` opens an "optical bench" in your browser. A glowing signal path shows the pipeline stages (seed, scene, margin gate,
render, pixel check). Draw a specimen (a chart plus a question) with the shutter button, answer it yourself, then press **Inspect**: a scan
beam sweeps across the picture, and you can drag the beam to compare the original with what the independent checker measured from the pixels.
A trust ring and a **Verified** verdict show whether the generator's and the checker's answers agree. The **Stress test** tab damages the
picture (blank, noise, erase the middle) to show the checker refusing or changing its answer, and the **Live proof** tab checks 24 fresh
specimens as a ring of 24 segments fills in. It opens in a dark theme; a button at the top right switches to light (your choice is
remembered). Script and Q&A: `DEMO_SCRIPT.md`.

## 7. Repository layout
```
vtf/
  render/    scene samplers and image renderers (bars, lines, pies, shapes)
  qa/        question templates and the answer solver for each family
  verify/    independent pixel verifiers (never see generator values)
  pipeline.py, families.py   generate -> verify -> keep
  mutate.py                  mutation testing of the validation gate
  evaluate.py, analyze.py    model providers, accuracy tables, findings
  report.py                  validation report and gallery
  demo/                      live browser demo
tests/       20 unit tests (determinism, verifier agreement on every template and level, providers, mutation)
examples/    a few sample images with their questions, and sample reports
results/     my model run: FINDINGS.md and per-question answers
TECHNICAL_EXPLANATION.md     design decisions, assumptions, variation strategy, tools used
DEMO_SCRIPT.md, SUBMISSION_CHECKLIST.md, Dockerfile, run.bat, run.sh
```
To add a new image family: add a `render`, `qa` and `verify` module and register it in `vtf/families.py`.

## 8. Limitations and next steps
- Images are clean synthetic renderings. Shapes are axis-aligned and non-overlapping, which is what makes correctness provable.
- My model run is small (21 questions) because of laptop speed; a larger run, and more than one model, would give stronger findings.
- Next: scatter plots, occlusion and rotation, JPEG-compressed and photographed charts, and an export to containerised task packages.

## 9. Tools and AI assistance (declared)
- **Creating and verifying task answers:** deterministic code only. No AI model produces or checks any answer.
- **Libraries:** Python, NumPy, Pillow, SciPy, PyYAML (open source). Bundled font: DejaVu Sans (see `vtf/assets/LICENSE_DEJAVU.txt`).
- **Models evaluated:** `gemma3:4b` via Ollama (local). [add any others you run]
- **Development assistance:** an AI assistant (Claude, by Anthropic) helped write and review code and documentation. All code was run and tested.