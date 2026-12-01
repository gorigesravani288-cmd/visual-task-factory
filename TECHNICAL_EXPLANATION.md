# Technical explanation: Visual Task Factory (Track 2)

## 1. Problem and chosen visual problem
**Practical impact.** Charts, dashboards and diagrams are everywhere in business, science and education, and
multimodal models are increasingly trusted to read them. Failures are subtle (a misread value, a wrong ranking,
a missed crossing) and benchmarks for them are mostly hand-labelled, small and unverifiable.
**Visual capabilities tested:** quantitative reading against an axis, ranking and comparison, proportion/area
estimation, trend and crossing reasoning, counting, attribute binding, spatial relations, metric distance and
containment (23 skills, tagged on every sample).

**Image families:** bar charts, line charts (1-3 series), pie/donut charts, and spatial scenes of coloured shapes.
33 question templates; reasoning depth 1-3; three difficulty levels.

## 2. Pipeline (one command: `python -m vtf all`)
```
seed -> sample_rng(seed, i)          independent stream per sample (sample i never depends on dataset size)
     -> scene sampler (family, level)  symbolic scene: values, colours, positions
     -> question template + margin gate  reject ambiguous scenes (decision margin in pixels)
     -> renderer (PIL/NumPy)           PNG, optional noise / clutter / donut / unlabeled bars
     -> INDEPENDENT pixel verifier     re-answers from the saved PNG only
     -> keep only if generator == verifier; otherwise resample (reasons counted)
     -> dataset.jsonl + manifest + REPORT.md + gallery.html
     -> audit (re-verify every PNG) -> mutation test -> model evaluation -> FINDINGS.md
```

## 3. Why the reference answers are trustworthy (validity)
1. **Correct by construction.** The truth exists before the image is drawn.
2. **Independent verification.** `vtf/verify/*` reads *only pixels* plus what a human reader also sees printed on the
   image (category labels left-to-right, the printed axis tick step, the colour names used in the question, the
   chart's stated 5 % granularity). It uses colour segmentation, connected components, morphological opening,
   gridline-lattice fitting and pixel-area ratios. It never sees generator values.
3. **Shared solver, separate perception.** Both sides use the same pure `solve()` for each template, but the verifier
   feeds it a scene *measured from pixels*, so agreement tests perception and rendering, not the solver.
4. **Decision margins.** Every sample records the smallest pixel difference its answer hinges on (>= 5 px for charts,
   >= 24 px for spatial relations/extremes). Ambiguous scenes are rejected before rendering.
5. **Sufficient evidence.** Shapes never overlap and never straddle the box/line they are counted against; line-chart
   markers are always >= 2 value quanta apart; pie values are multiples of 5 % so reading resolution >> noise.
6. **Negative controls.** Blank and random-noise images are refused; swapping images changes the answer.
7. **Mutation testing** (`python -m vtf mutate`): wrong labels are injected and answer-changing image edits are
   rendered with the *old* label kept. The gate must reject all of them and the verifier's answer must equal the new
   ground truth (see `evidence/mutation_report.md`).

## 4. Variation strategy (meaningful, not cosmetic)
- Different **visual relationships** per family (value reading, ranking, crossings, areas, containment, distance).
- **Reasoning depth** 1-3 (e.g. read -> compare -> count above an unseen mean).
- **Difficulty knobs that change structure:** number of objects/series, gaps between values, noise, clutter, colour
  palette size, single-hue bars (no colour key), unlabeled bars, donut instead of pie, three overlapping lines.
- Round-robin template balancing with entropy and duplicate checks in `REPORT.md`.
- **Shortcut resistance:** per-template answer balance and a question-only "prior" baseline; yes/no balanced by design.

## 5. Model evaluation (Track 2 findings)
`python -m vtf analyze --models prior,random,ollama:<vlm>,anthropic:<model>,openai:<model>`
- Free option: local vision models through Ollama. Event option: provider APIs with keys read from environment
  variables (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, optional `*_BASE_URL`); keys are never written to disk.
- Per-sample results cached in `results/<model>.jsonl` (resumable; an API error is recorded and scored wrong).
- Outputs: accuracy by family x difficulty, by template, by visual skill, by reasoning depth, error types
  (off-by-one vs larger numeric errors, wrong-but-valid option, unparseable), latency, and an auto-written
  `FINDINGS.md` (strengths/weaknesses computed from data, compared with the question-only baseline).

## 6. Reproducibility
Fixed seeds, per-sample RNG streams, byte-identical PNGs (unit-tested), prefix stability (unit-tested),
Dockerfile with a single default command, CI workflow, no network access needed to generate and verify.

## 7. Assumptions and reused components
- Public inputs to the verifier (labels order, axis tick step, colour names, 5 % granularity) mirror what a human sees.
- Synthetic, clean renderings are a deliberate trade-off: provable correctness over photorealism.
- Reused open-source libraries only: Python, NumPy, Pillow, SciPy, PyYAML (generation/verification); matplotlib
  optional for a chart. No ML model is used to create or verify any answer.

## 8. Models and tools declared
- Task creation and verification: **no AI model** (deterministic code).
- Development assistance: an AI assistant (Claude) helped write and review the code; all code was executed and tested.
- Models evaluated: *fill in after your runs* (e.g. llava, qwen2.5vl via Ollama; Claude via the event API).

## 9. Known limitations and next steps
Axis-aligned, non-overlapping shapes; clean backgrounds. Next: scatter plots, occlusion, rotation, real-chart
robustness (JPEG compression, fonts), and a Harbor-format exporter so every sample is also a containerised task.
