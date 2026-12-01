# Visual Task Factory - Validation Report

- Samples: **120**  |  seed `42`  |  families: bars, lines, pies, shapes
- Build time: 48.1 s on CPU, no network, no paid services

## 1. Validity

- **Independent pixel verification pass rate: 100.0%** (120/120 re-answered from the saved PNG by a verifier that never sees generator data)
- Minimum decision margin (px): {'bars': 5.1, 'lines': 7.2, 'pies': 59.7, 'shapes': 11.0}  (measurement error < 1 px)
- First-attempt acceptance: 95.8%  |  rejections: {'insufficient_margin_or_ambiguous': 7}
- Evidence-removal controls (verifier must refuse): {'blank': '60/60', 'random_noise': '60/60'}
- Image-swap control (answer must change when pixels change): 60/60

## 2. Variation

- 33 question templates, 23 distinct visual skills, template entropy 0.996, difficulty entropy 0.983 (1.0 = uniform)
- Duplicate images: 0  |  duplicate questions: 0
- Difficulty mix: {'hard': 35, 'medium': 51, 'easy': 34}  |  reasoning depth: {'1': 52, '2': 55, '3': 13}

## 3. Shortcut resistance (question-only baselines)

- yes/no balance: {'no': 4, 'yes': 2}
- Accuracy - oracle: 1.000  |  random: 0.150  |  **question-only prior: 0.125** (low = image is required)

### Per-template answer balance (normalised entropy)

| template | entropy |
|---|---|
| bar_above_mean | 1.0 |
| bar_compare | 1.0 |
| bar_count_above | 0.918 |
| bar_diff | 1.0 |
| bar_max | 1.0 |
| bar_min | 1.0 |
| bar_rank | 1.0 |
| bar_sum | 1.0 |
| bar_value | 1.0 |
| ln_count_up | 0.811 |
| ln_crossings | 0.946 |
| ln_higher_at | 1.0 |
| ln_peak | 0.96 |
| ln_rise | 1.0 |
| ln_trough | 1.0 |
| ln_value | 1.0 |
| pie_compare | 1.0 |
| pie_count_over | 0.918 |
| pie_largest | 1.0 |
| pie_over_threshold | 0.918 |
| pie_rank | 1.0 |
| pie_smallest | 1.0 |
| pie_sum | 0.946 |
| pie_value | 0.946 |
| sh_count_color | 1.0 |
| sh_count_color_shape | 1.0 |
| sh_count_shape | 0.946 |
| sh_extreme | 1.0 |
| sh_most_common_color | 1.0 |
| sh_nearest | 1.0 |
| sh_region_count | 1.0 |
| sh_relation | 0.918 |
| sh_side_count | 0.918 |
