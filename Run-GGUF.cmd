@echo off
setlocal
cd /d "%~dp0"
set "QWENCH_PROFILE=gguf"
echo Qwench - full AIME 2025 and GPQA Diamond evaluation
echo Results are published to the configured GitHub repository.
python frontier.py run interactive --push
pause
