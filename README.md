# Visual Task Factory

**An automated pipeline that generates synthetic images, questions about them, and reference answers that are
verified independently of any AI model.** Built for the Innodata AI Hackathon, Track 2.
100% free: Python + NumPy/Pillow/SciPy. No GPU, no API keys, no network.

```bash
pip install -r requirements.txt
python -m vtf all --n 240 --seed 42 --out out --with-tests   # EVERYTHING: generate, verify, audit, mutation test, analysis, evidence/
python -m vtf demo                                 # LIVE DEMO in your browser (see DEMO_SCRIPT.md)
python -m vtf run --n 300 --seed 42 --out out     # ~80 s on a laptop CPU
python -m vtf verify --data out                    # audit: re-answer every PNG from pixels
python -m vtf analyze --data out --models prior,random # tables + chart: family x difficulty, hardest templates
python -m vtf probe --data out --model ollama:gemma3:4b  # FIRST: 3 questions, raw replies, 1-2 min
python -m vtf eval --data out --model ollama:llava # benchmark a local vision model (optional)
python -m unittest discover -s tests -v            # 12 tests
```
Outputs in `out/`: `images/*.png`, `dataset.jsonl`, `manifest.json`, `metrics.json`, `REPORT.md`, `gallery.html`.

## Docker (how judges can run it)
```bash
docker build -t vtf .
docker run --rm -v "$PWD/out:/data/out" vtf          # full pipeline + tests; results in ./out (REPORT.md, evidence/, FINDINGS.md)
```
The live demo is run locally (`python -m vtf demo`), not in Docker. No network is needed at run time. Model evaluation of real VLMs is optional (`--models ollama:llava`, `anthropic:<model>`, `openai:<model>`;
keys are read from `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`, never stored).

## No Docker on your machine? Three ways to get the same reproducibility
1. **Clean virtualenv (works offline, what we recommend locally):** `run.bat` (Windows) or `./run.sh` (macOS/Linux/Git Bash).
   Creates `.venv`, installs `requirements.txt`, runs the same `python -m vtf all` the Docker image runs.
2. **GitHub Actions (free cloud Docker):** push the repo; `.github/workflows/ci.yml` builds the Docker image and runs the
   pipeline inside it. The green check and the uploaded `docker-run-output` artifact are your proof that the image works.
3. **GitHub Codespaces (free tier):** open the repo in a Codespace; `.devcontainer/` builds the Docker image for you
   and you can run `python -m vtf all` there.
Text is rendered with a bundled font (`vtf/assets/DejaVuSans.ttf`), so images look the same on Windows, macOS, Linux and Docker.
Tested dependency versions: `requirements-tested.txt`.

## Why the reference answers can be trusted

1. **Correct by construction.** Scenes are sampled from a symbolic spec, so the true answer is known before drawing.
2. **Independent pixel verification.** A separate verifier (`vtf/verify/`) re-derives every answer *from the saved PNG only*
   (colour segmentation, connected components, gridline calibration). It never sees generator values. A sample is kept
   only if both agree. It shares no code with the renderer, only the question solver, which it feeds with *measured* scenes.
3. **Decision margins.** Every question carries `margin_px`, the smallest pixel difference its answer hinges on
   (>= 5 px for charts, >= 24 px for spatial relations). Ambiguous scenes are rejected, not shipped.
4. **Image sufficiency.** Objects never overlap; shapes never straddle the box/line they are counted against.
5. **Negative controls.** The verifier must *refuse* blank and noise images, and answers must change when the
   image is swapped. Reported in `REPORT.md`.
6. **No answering without the image.** Per-template answer balance and a question-only "prior" baseline are reported.

## Meaningful variation (not just renamed labels)

| Family | Visual relationship | Templates |
|---|---|---|
| Bar charts | quantitative reading, ranking, arithmetic, reference-line comparison | max, min, rank, compare, value, diff, sum, count-above-line, above-mean |
| Line charts (1-3 series) | trends, peaks, cross-series comparison, crossings | peak, trough, value, rise, count-up, higher-at, crossings |
| Pie / donut charts | proportion and area estimation | largest, smallest, rank, compare, value, sum, over-threshold, count-over |
| Spatial scenes | counting, attribute binding, left/right/above/below, metric distance, containment | count (colour/shape/both), most-common colour, extreme, relation, nearest, in-box count, side-of-line count |

Reasoning depth 1-3 and difficulty easy/medium/hard change *structure*: object count, value gaps, noise,
clutter, colour palette size, single-hue bars (no colour key), unlabeled bars. Each record lists its `skills`.

## Evidence (Track 2 deliverables)
`out/evidence/` holds `SUMMARY.md`, `audit.json`, `mutation_report.md`, `unit_tests.log`; `out/FINDINGS.md` has model strengths/weaknesses;
`TECHNICAL_EXPLANATION.md` documents design decisions, assumptions, variation strategy and declared tools. Small samples: `examples/`.

## Live demo
`python -m vtf demo` opens a local web app: get an image, answer it yourself, then see the generator's answer, the
verifier's answer and an **X-ray overlay** of what the verifier measured from pixels. Buttons tamper with the image
(blank / noise / erase) to show the verifier refusing, and a batch button verifies 24 fresh samples live.
Script and judge Q&A: `DEMO_SCRIPT.md`.

## Adding another chart type
Create `render/<fam>.py` (`sample_for`, `render`), `qa/<fam>.py` (`TEMPLATES`, `solve`, `make_question`),
`verify/<fam>.py` (`measure_public`), and register it in `vtf/families.py`. The stress test and report pick it up automatically.

## Repeatability
`sample_rng(seed, i)` gives every sample an independent stream: same seed -> byte-identical PNGs, and sample *i* is
unchanged whatever `--n` is (both tested). Dockerfile and CI workflow included.

## Benchmarking real models
`python -m vtf eval --model ollama:<any local vision model>` (llava, qwen2.5vl, llama3.2-vision). Results are broken down
by family, difficulty, template and reasoning depth. Hard + depth-3 slices are where frontier models degrade.

## Honest limitations / extension ideas
- Synthetic, clean renderings: great for controlled capability probing, not a substitute for natural-image benchmarks.
- Shapes are axis-aligned and non-overlapping by design (needed for provable sufficiency); occlusion, rotation, and
  line/scatter/pie chart families are natural next families; the `render/qa/verify` triple is a plug-in pattern.
