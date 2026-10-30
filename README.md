# skyrim-ai — 老滚5 AI 随从（Mantella + 自家 LLM 网关 + GPT-SoVITS 津风语音）

在上古卷轴5里养一个 AI 随从：对任意 NPC 施放 Mantella 法术开对话，麦克风（本地 STT）/打字提问，
LLM 走自家 OpenAI 兼容网关，回复由 GPT-SoVITS 合成津风（amatsukaze）音色，
游戏内自动字幕 + 口型；再用 Nether's Follower Framework 把 NPC 收成真随从（跟跑/战斗/骑马）。

```
麦克风(Moonshine本地STT) ─┐
打字(UIExtensions)       ├→ Mantella.exe(Python后端) ─→ LLM(自家网关, OpenAI兼容)
                          │        │
                          │        └→ 台词文本 ─→ 语音桥 127.0.0.1:8792 /v1/audio/speech
                          │                        (本仓库 mantella_tts_bridge.py)
                          │                            └→ GPT-SoVITS 津风(amatsukaze) → WAV
                          └→ 游戏内: 播放+字幕+FonixData生成口型(.lip)
```

## 仓库内容

| 文件 | 说明 |
|---|---|
| `SKYRIM_AI_GUIDE.md` | 完整指南：采购/Nexus 清单、Mantella 配置、随从玩法、验收清单、已知坑 |
| `mantella_tts_bridge.py` | 语音桥：OpenAI 兼容 `/v1/audio/speech` → GPT-SoVITS WAV，监听 127.0.0.1:8792 |
| `config.yaml` | 桥配置：音色映射（游戏语音类型 → GSV 预设）、引擎开关、微调权重路径 |
| `run_bridge.bat` | 一键启动（自动把同机 python-tools 加进 PYTHONPATH） |
| `requirements.txt` | Python 依赖（装 Python312 全局） |

## 依赖（同机）

- **python-tools 仓库**（默认 `E:\code\python-tools`）：语音引擎 `ptools/tts/gsv.py`、
  参考音频、天津风微调权重都在那边，本仓库只放桥和配置。
- **Python 3.12 全局**：`py -3.12 -m pip install -r requirements.txt`
  （关键是 `gsv-tts-lite==0.4.3`，`.venv` 里没有）。
- 游戏 + Mantella mod 本体：Nexus 清单见 `SKYRIM_AI_GUIDE.md`。

## 启动

```bat
run_bridge.bat
curl http://127.0.0.1:8792/health   # ready: true 再进游戏
```

然后 MO2-SKSE 进游戏，对 NPC 施放 Mantella 法术开聊。其余步骤见 `SKYRIM_AI_GUIDE.md`。

## 相关仓库

- 做随从身体 mod（PMX → Skyrim nif / BSA 打包）的工具在 **mod-making** 仓库 `ptools/skyrim_mod/`。
- LLM 网关是 **ts-assistant** 的 chat-proxy（8787）或其背后直连的网关。
- GPT-SoVITS 音色训练/试听生态在 **python-tools** `ptools/tts/`。
