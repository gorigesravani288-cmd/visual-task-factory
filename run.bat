@echo off
REM Docker-free, clean-room run on Windows: isolated virtualenv + the same command the Docker image runs.
cd /d "%~dp0"
if not exist .venv ( py -3 -m venv .venv || python -m venv .venv )
call .venv\Scripts\activate.bat
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
if "%N%"=="" set N=150
python -m vtf all --n %N% --seed 42 --out out --with-tests
echo.
echo Done. Open out\REPORT.md, out\evidence\SUMMARY.md and out\gallery.html
pause
