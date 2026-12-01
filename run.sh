#!/usr/bin/env bash
# Docker-free, clean-room run (macOS / Linux / WSL / Git Bash): isolated virtualenv + the same command the Docker image runs.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
if [ ! -d .venv ]; then "$PY" -m venv .venv; fi
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
python -m vtf all --n "${N:-150}" --seed "${SEED:-42}" --out "${OUT:-out}" --with-tests "$@"
echo
echo "Done. Open ${OUT:-out}/REPORT.md, ${OUT:-out}/evidence/SUMMARY.md and ${OUT:-out}/gallery.html"
