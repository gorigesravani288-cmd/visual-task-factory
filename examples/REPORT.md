# Visual Task Factory - Validation Report

- Samples: **240**  |  seed `42`  |  families: bars, lines, pies, shapes
- Build time: 58.8 s on CPU, no network, no paid services

## 1. Validity

- **Independent pixel verification pass rate: 100.0%** (240/240 re-answered from the saved PNG by a verifier that never sees generator data)
- Minimum decision margin (px): {'bars': 5.1, 'lines': 7.2, 'pies': 59.7, 'shapes': 11.0}  (measurement error < 1 px)
- First-attempt acceptance: 95.4%  |  rejections: {'insufficient_margin_or_ambiguous': 13}
- Evidence-removal controls (verifier must refuse): {'blank': '60/60', 'random_noise': '60/60'}
- Image-swap control (answer must change when pixels change): 60/60

## 2. Variation

- 33 question templates, 23 distinct visual skills, template entropy 0.998, difficulty entropy 0.99 (1.0 = uniform)
- Duplicate images: 0  |  duplicate questions: 0
- Difficulty mix: {'hard': 82, 'medium': 93, 'easy': 65}  |  reasoning depth: {'1': 100, '2': 113, '3': 27}

## 3. Shortcut resistance (question-only baselines)

- yes/no balance: {'no': 7, 'yes': 7}
- Accuracy - oracle: 1.000  |  random: 0.179  |  **question-only prior: 0.100** (low = image is required)

### Per-template answer balance (normalised entropy)

| template | entropy |
|---|---|
| bar_above_mean | 0.921 |
| bar_compare | 1.0 |
| bar_count_above | 0.959 |
| bar_diff | 1.0 |
| bar_max | 1.0 |
| bar_min | 1.0 |
| bar_rank | 1.0 |
| bar_sum | 1.0 |
| bar_value | 1.0 |
| ln_count_up | 0.985 |
| ln_crossings | 0.906 |
| ln_higher_at | 0.928 |
| ln_peak | 0.971 |
| ln_rise | 0.971 |
| ln_trough | 1.0 |
| ln_value | 1.0 |
| pie_compare | 1.0 |
| pie_count_over | 0.985 |
| pie_largest | 1.0 |
| pie_over_threshold | 0.985 |
| pie_rank | 1.0 |
| pie_smallest | 0.98 |
| pie_sum | 0.976 |
| pie_value | 0.963 |
| sh_count_color | 0.87 |
| sh_count_color_shape | 0.985 |
| sh_count_shape | 0.921 |
| sh_extreme | 0.921 |
| sh_most_common_color | 0.921 |
| sh_nearest | 1.0 |
| sh_region_count | 1.0 |
| sh_relation | 0.985 |
| sh_side_count | 0.959 |
