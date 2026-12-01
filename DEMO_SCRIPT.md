# 5-minute live demo script

**Setup (before you present):** `python -m vtf demo` (opens http://127.0.0.1:8000). Keep `out/REPORT.md` and
`out/gallery.html` open in other tabs as backup. Works offline.

## 0:00 - The problem (30 s)
"AI models are tested on pictures, but test sets are often hand-labelled, small, and nobody can prove the answers are
right. We built a *factory*: it draws its own images, asks questions about them, and **proves** every answer is correct
without trusting any AI model."

## 0:30 - Show the image, let the audience answer (60 s)
1. Click **New sample** (leave "Any chart type"). Read the question aloud. Ask the room to answer.
2. Type an answer, click **Check & reveal**.
3. Point at the two badges: *Generator answer* and *Verifier answer*. "Two different programs, same answer."

## 1:30 - Explain why it is trustworthy (60 s)
Click **Verifier X-ray**. "The generator knows the truth because it drew the image. The verifier is a *separate* program
that sees only the pixels, like a person would. The cyan marks are what it measured: bar heights read off the
gridlines, every line-chart marker, pie percentages from pixel areas, each shape's colour and type. A sample is kept
only if both agree."

## 2:30 - Variety (45 s)
Switch **chart type** and **difficulty**, click New sample three or four times (bar, line, pie, spatial scene).
"33 question types across 4 chart families. Hard mode adds noise, clutter, close values, donut charts, three lines."

## 3:15 - Try to break it (45 s)
Press **Blank image** -> "Verifier REFUSED". Press **Random noise** -> refused. Press **Erase the middle** -> answer
changes or it refuses. "No evidence in the image means no answer. The questions cannot be answered without the pixels."

## 4:00 - Scale proof (45 s)
Click **Generate & verify 24 new samples now**. "Fresh random images, verified live: 24 of 24."
Then show `out/REPORT.md`: 240/240 verified, 0 duplicates, question-only guessing about 10% (leave-one-out) vs 100% with the image.

## 4:45 - Close (15 s)
"One command rebuilds the whole benchmark from a seed, byte for byte. Same pipeline can benchmark any vision model:
`python -m vtf eval --model ollama:llava`."

## Likely judge questions
| Question | Answer |
|---|---|
| How do you know the answers are right? | Correct by construction, then an independent pixel verifier re-derives every answer; samples that disagree are discarded. 100% of kept samples pass the audit (`python -m vtf verify`). |
| Could a model guess without the image? | We measure it: a question-only baseline (leave-one-out, so it cannot memorise) scores about 10% overall; answers are balanced per template; blank/noise images are refused. |
| What stops ambiguous questions? | Every question carries a decision margin in pixels (>= 5 px for charts, >= 24 px for spatial relations); anything closer is rejected. |
| Is it reproducible? | Same seed gives byte-identical PNGs; sample *i* never depends on dataset size (both unit-tested). |
| How is it different per sample, not just renamed? | Different visual relationships (value reading, ranking, crossings, areas, containment, distance), reasoning depth 1 to 3, and difficulty knobs that change structure. |
| What are the limits? | Clean synthetic images. Shapes are axis-aligned and non-overlapping so correctness is provable. New families plug in as a render/qa/verify triple. |
| Cost? | Zero: Python, NumPy, Pillow, SciPy. CPU only, no API keys, works offline. |

## If something goes wrong
- Port busy: `python -m vtf demo --port 8010`.
- Browser did not open: visit the printed URL manually.
- Slow laptop: skip the batch button and show `out/REPORT.md` instead.
