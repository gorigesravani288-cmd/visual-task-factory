# Findings: model strengths and weaknesses

Every statement is computed from `results/*.jsonl` by `python -m vtf analyze`; nothing is hand-edited.

## ollama:gemma3:4b (model, n=21): overall 38%

- *Small sample (n=21): preliminary. Differences under about 20 points, and any per-chart-type or per-skill number based on a handful of questions, are within noise.*
- Chart/scene type: strongest **lines** (60%), weakest **bars** (17%).
- Difficulty: easy 57%, medium 30%, hard 25% (easy to hard: -32 points).
- Reasoning depth: depth 1 38%, depth 2 38%.
- Weakest skills: extremum 33% (n=6); counting 40% (n=5).
- Strongest skills: counting 40% (n=5); extremum 33% (n=6).
- Most common error: wrong but valid option (6 cases).

## prior (baseline, n=21): overall 10%

- Chart/scene type: strongest **lines** (20%), weakest **bars** (0%).
- Difficulty: easy 14%, medium 10%, hard 0% (easy to hard: -14 points).
- Reasoning depth: depth 1 8%, depth 2 12%.
- Weakest skills: extremum 0% (n=6); counting 40% (n=5).
- Strongest skills: counting 40% (n=5); extremum 0% (n=6).
- Most common error: unparseable / not an option (10 cases).

## random (baseline, n=21): overall 10%

- Chart/scene type: strongest **bars** (33%), weakest **lines** (0%).
- Difficulty: easy 0%, medium 10%, hard 25% (easy to hard: +25 points).
- Reasoning depth: depth 1 15%, depth 2 0%.
- Weakest skills: counting 0% (n=5); extremum 17% (n=6).
- Strongest skills: extremum 17% (n=6); counting 0% (n=5).
- Most common error: wrong but valid option (10 cases).

- **ollama:gemma3:4b** vs question-only prior baseline (10%): +29 points, too few questions to conclude anything.
