# Findings: model strengths and weaknesses

Every statement is computed from `results/*.jsonl` by `python -m vtf analyze`; nothing is hand-edited.

## prior (baseline, n=240): overall 10%

- Chart/scene type: strongest **shapes** (22%), weakest **lines** (0%).
- Difficulty: easy 11%, medium 12%, hard 7% (easy to hard: -3 points).
- Reasoning depth: depth 1 7%, depth 2 9%, depth 3 26%.
- Weakest skills: area comparison 0% (n=32); arithmetic 0% (n=29); axis calibration 0% (n=38).
- Strongest skills: thresholding 57% (n=7); colour recognition 57% (n=7); aggregation 46% (n=13).
- Most common error: unparseable / not an option (85 cases).

## random (baseline, n=240): overall 18%

- Chart/scene type: strongest **bars** (22%), weakest **lines** (10%).
- Difficulty: easy 25%, medium 16%, hard 15% (easy to hard: -10 points).
- Reasoning depth: depth 1 15%, depth 2 20%, depth 3 19%.
- Weakest skills: arithmetic 0% (n=29); axis calibration 0% (n=38); shape recognition 0% (n=7).
- Strongest skills: pairwise comparison 60% (n=15); thresholding 43% (n=7); spatial relation 43% (n=7).
- Most common error: off by more than one (91 cases).

## oracle (baseline, n=240): overall 100%

- Chart/scene type: strongest **bars** (100%), weakest **bars** (100%).
- Difficulty: easy 100%, medium 100%, hard 100% (easy to hard: +0 points).
- Reasoning depth: depth 1 100%, depth 2 100%, depth 3 100%.
- Weakest skills: aggregation 100% (n=13); area comparison 100% (n=32); arithmetic 100% (n=29).
- Strongest skills: visual comparison 100% (n=21); value reading 100% (n=44); trend reading 100% (n=34).

