@echo off
setlocal
cd /d "%~dp0"
set "QWENCH_PROFILE=gguf"
echo Qwench will publish aggregate reports to the configured GitHub repository.
echo Start your GGUF server first. Press Ctrl+C to stop.
python lab.py --probe
if errorlevel 1 goto finish
python lab.py --rounds 3 --push
if errorlevel 1 goto finish
python audit.py
:finish
pause
