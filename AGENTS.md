# AGENTS.md（skyrim-ai 老滚5 AI 随从）

本仓库 = 老滚5（Skyrim SE）AI 随从的**语音桥 + 指南 + 配置**。完整玩法和踩坑见
`SKYRIM_AI_GUIDE.md`，动手前先读它。

## 架构与端口

- 链路：Mantella（游戏内 mod 后端）→ 本仓库 `mantella_tts_bridge.py`（127.0.0.1:**8792**，
  XTTS 兼容 `/tts_to_audio/` + OpenAI 兼容 `/v1/audio/speech`，v0.14 走前者）→
  python-tools `ptools/tts/gsv.py` 的 `synth_wav()` → WAV。
- 端口约定：8790 ptools 命令桥 / 8791 gsv-lite / **8792 本桥**，别挪。
- LLM 不归本仓库管：Mantella 直连智谱（ZCode key，见指南 §2「当前在用」）或自家网关。
- `run_bridge.bat` 必须**纯 ASCII**（含注释）：cmd 在 GBK 代码页下会把 UTF-8 中文字节切碎执行。

## 硬依赖（同机）

- **python-tools 仓库**：引擎 `ptools/tts/gsv.py`、参考音频（`ptools/tts/181-*.mp3` 等）、
  微调权重（`ptools/tts/amatsukaze_ckpt/`）。`run_bridge.bat` 把它加进 PYTHONPATH；
  改路径要同步改 bat 和 `SKYRIM_AI_GUIDE.md`。
- **Python312 全局**装 `gsv-tts-lite==0.4.3`（`.venv` 没有）；改依赖记得同步 `requirements.txt`。
- 引擎行为别在本仓库重复实现：合成都走 python-tools 的 `gsv.py`，本仓库只做 HTTP 层和
  voice→preset 映射（`config.yaml` 的 `mantella_voice_map`，键支持包含匹配）。

## 启动与自验

- 启动：`run_bridge.bat`；探活：`curl 127.0.0.1:8792/health` 等 `ready: true` 再进游戏。
- 改动桥/配置后至少自验：`/health` 返回 200 且 `error` 为空；有条件就 POST 一句台词确认
  返回 `audio/wav` 字节。
- 桥没启动时 Mantella 会静默没语音（只在日志 warn），别当 Mantella 的锅修。

## 改完验收 → 自动 git push

- 功能做完且自验通过，或用户说 OK / 可用 / 验收通过 → 立刻主动 git push，不要攒着。
- `git add` 相关改动（不带 `__pycache__`、`*.pyc`、日志、密钥）→ `git commit` →
  远端超前先 `git pull --rebase --autostash` → `git push`。**不要 force-push**。
  推完把 commit hash 告诉用户一句。
