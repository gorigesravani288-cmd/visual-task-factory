# Submission checklist (Prototype Submissions module closes 6 Dec 2026, 11:55 PM IST)

- [ ] Run a real vision model and regenerate findings:
      `python -m vtf analyze --data out --models prior,random,ollama:llava`  (add `anthropic:<model>` / `openai:<model>` with event credits)
- [ ] Open `out/FINDINGS.md`; copy 3 strengths and 3 weaknesses into the deck and the technical explanation ("Models evaluated")
- [ ] Fill team name, leader, links in the idea deck (slides 1 and 11) or copy the slides into the official template
- [ ] Push to a PUBLIC GitHub repo (`out/` is git-ignored; `examples/` is included)
- [ ] Record the 3 to 5 minute video (DEMO_SCRIPT.md): `python -m vtf demo`, then show `python -m vtf all` finishing
- [ ] Test every link in a private browser window; submit; screenshot the confirmation
- [ ] Finalists present live on 20 December
