@echo off
rem 老滚5 AI 语音桥：监听 127.0.0.1:8792（8790 ptools 命令桥 / 8791 gsv-lite 已占用，别挪）
rem 依赖同机 python-tools 仓库：ptools/tts/gsv.py 引擎 + 参考音频 + 微调权重
setlocal
set "PT=%~dp0..\python-tools"
if not exist "%PT%\ptools\tts\gsv.py" (
  echo [mantella-tts] 找不到 python-tools 仓库：%PT%
  exit /b 1
)
set "PYTHONPATH=%PT%;%PYTHONPATH%"
py -3.12 "%~dp0mantella_tts_bridge.py" %*
