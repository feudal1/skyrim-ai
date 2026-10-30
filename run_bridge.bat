@echo off
rem Mantella GPT-SoVITS TTS bridge: listens on 127.0.0.1:8792
rem (8790 ptools bridge / 8791 gsv-lite are taken; do not change ports)
rem Requires the python-tools repo next to this repo:
rem ptools/tts/gsv.py engine + reference audio + finetuned ckpts
rem NOTE: keep this file ASCII-only, cmd.exe mis-parses UTF-8 Chinese under GBK codepage
setlocal
set "PT=%~dp0..\python-tools"
if not exist "%PT%\ptools\tts\gsv.py" (
  echo [mantella-tts] python-tools repo not found: %PT%
  exit /b 1
)
set "PYTHONPATH=%PT%;%PYTHONPATH%"
py -3.12 "%~dp0mantella_tts_bridge.py" %*
