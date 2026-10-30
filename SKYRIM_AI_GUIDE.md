# 老滚5 AI 随从指南（Mantella + 自家 LLM 网关 + GPT-SoVITS 津风语音）

目标：在上古卷轴5里养一个 AI 随从——跟着跑、麦克风/打字对话、LLM 走自家 OpenAI 兼容网关、
说话是 GPT-SoVITS 合成的天津风音色，游戏内自动字幕+口型。

```
麦克风(Moonshine本地STT) ─┐
打字(UIExtensions)       ├→ Mantella.exe(Python后端) ─→ LLM(自家网关, OpenAI兼容)
                          │        │
                          │        └→ 台词文本 ─→ 语音桥 127.0.0.1:8792 XTTS 兼容 /tts_to_audio/
                          │                        (本仓库 mantella_tts_bridge.py)
                          │                            └→ GPT-SoVITS 津风(amatsukaze) → WAV
                          └→ 游戏内: 播放+字幕+FonixData生成口型(.lip)
```

## 1. 采购与安装

- Steam 买 **The Elder Scrolls V: Skyrim Special Edition**（App 489830）即可，周年版(AE)升级包非必需。
- **安装库选 G:\SteamLibrary**（和 L4D2 同库）——绝对不要 Program Files，Mantella 要在游戏目录读写文件。
- **Mod Organizer 2**：便携版已解压在 **G:\ModOrganizer2\ModOrganizer.exe**（v2.5.2），后续 mod 全部走 MO2，不要手扔 Data。

Nexus 清单（按装顺序；SE/AE 通用于当前 Steam 版）：

| mod | Nexus ID | 说明 |
|---|---|---|
| SKSE | 30379 | **Nexus 下载**（silverlock 直链已停更）；**当前游戏已回退 1.6.1170，配 SKSE 2.2.6**（官方构建从 GitHub `ianpatt/skse64` releases 下），解压到游戏根目录（MO2 外） |
| Address Library for SKSE Plugins | 32444 | 必装 |
| SkyUI | 12604 | Mantella MCM 菜单 |
| UIExtensions | 17561 | 打字输入对话用（不装就只能麦克风） |
| FonixData (Mod Manager Install) | 40971 | 口型(.lip)生成，必装 |
| Mantella | 98631 | 主角登场 |
| Nether's Follower Framework | 55853 | 把 AI NPC 收成随从（跟跑/战斗/骑马） |
| No NPC Greetings（可选） | 746 | 防原版语音插嘴打断 Mantella |

前置：VC++ 2015-2022 运行库（vc_redist.x64.exe）。之后**必须用 MO2 的 SKSE 启动**，别点 Steam 原版 exe。
桌面快捷方式「老滚5 SKSE (MO2)」= 一键启动器（`mantella_source\launch_skyrim_with_mantella.bat`）：
先起源码版 Mantella 等 4998 就绪 → 拉 `ModOrganizer.exe moshortcut://Skyrim Special Edition:SKSE`
（mod 全量挂载后才拉起游戏；MO2 已开着时转发给现有实例），不用手动开 MO2 点。

## 2. Mantella 配置

配置入口：MO2 里右键 Mantella mod → Open in Explorer，改设置文件（新版本也有设置 GUI）；
API key 放同目录 **GPT_SECRET_KEY.txt**（一行纯 key，别带引号）。

### LLM（自家网关）

- `llm_api`：服务选择框支持自由填写——填自家 OpenAI 兼容网关地址（ts-assistant chat-proxy 8787 或直连网关）。
- `model`：填网关背后的模型名（不在下拉里就手填，勾 Custom Model / 自由编辑）。
- key 写入 GPT_SECRET_KEY.txt。本地 URL 走假 key 即可。
- 语言设置改成 **Chinese/Simplified Chinese**，NPC 会说中文（我们的 TTS 本来就是中文音色）。
- `max_response_sentences_single` 默认 4 句，配合 TTS 速度可调小到 2~3，降低等待。

**当前在用（2026-10-30）：智谱 ZCode 个人套餐 key 直连**（原网关欠费 429/错误码 1113 后切换）：

- key 与 ts-assistant 模型设置页同一份：`E:\code\ts-assistant\.local\zcode-config.json` 的 `apiKey`。
  **注意 Mantella 的 key 文件有两份、实际读的是 mod 目录那份**（2026-10-30 实战：只改 Documents
  那份导致游戏里一直 429/1113，curl 却通）：
  1. `…\ModOrganizer\Skyrim Special Edition\mods\Mantella\GPT_SECRET_KEY.txt` ← **Mantella 读这份**，
     设置 GUI 保存时也写这份；
  2. `Documents\My Games\Mantella\GPT_SECRET_KEY.txt`（同步写，防两处不一致）。
  改完重启 Mantella.exe 生效。
- `llm_api = https://open.bigmodel.cn/api/coding/paas/v4`（coding 端点；`/api/paas/v4` 实测也通，
  ts-assistant 默认走后者，两边可用同一把 key）。
- `model = glm-5.3-flash`。
- **思考型模型**：默认 `llm_params` 的 max_tokens=250 会被 reasoning 吃光导致 NPC 空响应，
  已提到 **1000**。
- 改 config.ini / key 后要**重启 Mantella.exe（黑窗）**才生效；Mantella 设置 GUI 开着时别点保存，
  会用界面里的旧值覆盖手改的 ini。

### TTS（两步走）

1. **先用 Piper 跑通**（默认离线免费，零配置）：`tts_service = Piper`，进游戏确认对话/口型全链路 OK。
2. **切津风语音**（桥提供 XTTS 兼容端点）：`tts_service = XTTS`，`xtts_url = http://127.0.0.1:8792`，
   其余 xtts_* 设置保持默认（`xtts_default_model = main` 时 Mantella 不再拉模型列表，最省事）。
   - Mantella v0.14（当前最新 release）的 TTS 实装只有 Piper/XTTS/xVASynth，指南早期写的
     `OpenAI-Compatible`（`src/tts/openai_compatible.py`）还在 master 没发版，**v0.14 配了也不认**。
   - 所以桥按 v0.14 `src/tts/xtts.py` 契约做了 XTTS 兼容垫片：`GET /`（探活）、
     `GET /speakers_list`（报全量原版语音类型，键 `zh-cn`/`en`）、`POST /tts_to_audio/`
     （text+speaker_wav → WAV 字节，Mantella 自己转 16bit）、`/switch_model` `/set_tts_settings`
     `/get_models_list` 应答 200 保平安。
   - NPC 语音类型 → 音色映射仍由桥做（`config.yaml` 的 `mantella_voice_map`）；语音类型不在
     speakers 名单里 Mantella 会「could not identify voice model」然后静音（2026-10-30 实战：
     法仁加 `MaleEvenTonedAccented` 不在手工名单里就没声）。桥现在内置 **147 种全量名单**，
     生成自 Mantella 自带 `data/Skyrim/skyrim_characters.csv` 的 `voice_model` 列（含 mod NPC
     专属语音），重生成：读该 CSV 去重即可。
   - OpenAI 兼容 `/v1/audio/speech` 仍在（Mantella 以后发版可直接切），`openai_tts_url = http://127.0.0.1:8792`。

## 3. 语音桥（skyrim-ai 本仓库，已就绪）

```bash
E:\code\skyrim-ai\run_bridge.bat        # 监听 127.0.0.1:8792（= py -3.12 mantella_tts_bridge.py）
```

- 端口约定：8790 ptools 命令桥 / 8791 gsv-lite / **8792 本桥**，别挪。
- 协议：XTTS 兼容（Mantella v0.14 在用）+ OpenAI 兼容（备用），见 §2 TTS。
- 引擎依赖同机 **python-tools** 仓库（`ptools/tts/gsv.py` + 参考音频 + 微调权重都在那边），
  `run_bridge.bat` 已自动把它加进 PYTHONPATH；`gsv_tts` 装在 **Python312 全局**（`.venv` 里没有），
  换环境要先 `pip install gsv-tts-lite==0.4.3`。
- `run_bridge.bat` **必须纯 ASCII**（注释也不行）：cmd 在 GBK 代码页下解析 UTF-8 中文 bat 会把
  字节流切碎、把注释片段当命令执行（2026-10-30 实战踩坑）。
- 音色映射：默认任何 NPC 都出 **amatsukaze（津风）**；想按语音类型区分，改本仓库 `config.yaml`：

```yaml
mantella_default_preset: amatsukaze
mantella_voice_map:
  femaleyoungeager: amatsukaze
  femalecommander: laffey_anan
```

- 实现落点：本仓库 `mantella_tts_bridge.py`（HTTP 层）+ python-tools `ptools/tts/gsv.py` 的
  `synth_wav()`（只合成不外放）。
- 2026-10-29 实测：CPU 两句 3.4s 音频合成 9.65s、模型加载 10s、返回 32kHz/16bit/单声道 WAV。
- 2026-10-30 实测（XTTS 端点）：模型加载 9~25s，首句 3.2s 音频 8.2s 返回（32kHz，soundfile 可读，
  Mantella 侧 `_convert_to_16bit` 兼容）。

## 4. 随从玩法

1. MO2-SKSE 进游戏 → Mantella 窗口自动弹出「Waiting for player to select an NPC...」。
2. 包里多一个 Mantella 法术，对任意 NPC 施放即开对话。**打字（2026-10-30 全链路打通）**：
   游戏重启后开 MCM（系统 → MOD 配置 → Mantella → General）把「Enabled」（麦克风）**关掉** →
   对 NPC 施法 → 左上角出现 Awaiting player input… → 按 **H** 弹出输入框 → 打字回车 →
   NPC 用津风回应；每轮说完再按 H。
   **背景（踩了一下午的坑，别再踩）：**
   - v0.14 的发布 zip 丢了 SkyUI MCM 配置（`MCM/Config/Mantella/config.json`，git 仓库里本来就
     没有），MCM 菜单不出现 → Papyrus 侧 `microphoneEnabled` 永远是默认 true → 按 H 走语音分支
     （没麦=没反应）。已手工补 config.json（sName 四行极简格式，ModName=Mantella），菜单恢复。
   - 麦克风模式（默认）下：NPC 说完开场白，游戏自动发「等语音输入」请求，Mantella 没麦监听
     永远等不到 → **HTTP 服务事件循环被堵死**，网页/H/一切新连接全超时，只有重启 Mantella.exe
     能解。关掉麦克风后走文字模式就没有这个问题。
   - 网页 `http://localhost:4999/ui` 在 0.14 只是**设置页**（Chat 标签被注释掉），不能打字。
   - **实时看对话**：Mantella 已挪到 4998（config.ini `port`），4999 由 ts-assistant 的镜像代理
     （`server/skyrimLiveProxy.mjs`，独立进程、chat-proxy 巡检自愈）占用——游戏流量原样转发，
     同时截下玩家/NPC 台词喂给老滚5随从页的「实时」面板（2 秒刷新）。**4998/4999 分工别动**：
     把 Mantella 改回 4999 会抢代理，游戏对话会断。
   - **中文输入**：游戏内输入框不走 Windows 输入法（中文 IME 不弹出）。已装
     **SkyrimInputMethod** v1.1.3（MO2 mod「SkyrimInputMethod」，SKSE 插件，依赖地址库已装）：
     H 菜单里切中文 IME 打拼音出候选面板，或直接 **Ctrl+V 粘贴中文**（任意复制来源）。
     需要**重启游戏**加载插件；备选方案：SimpleIME（Nexus 140136）。
   - **独立输入窗（推荐）**：`input_bridge.py`（chat-proxy 自动拉起，巡检 8798）——全局热键
     **Ctrl+Alt+M** 唤出输入窗，打中文回车即自动：聚焦天际 → 模拟 H 开菜单 → 粘贴 → 回车，
     全程不碰游戏画面不用切窗；Esc 关闭。手动启动：`pythonw input_bridge.py`。
   - **游戏用窗口模式，别用全屏**：全屏（含无边框全屏）会拦鼠标、把 ts 页面/弹窗压在后面
     （Ctrl+Alt+M 的窗口看不见就是它）。游戏内 ESC → 设置 → 显示 → 取消「全屏」勾选；
     或改 SkyrimPrefs.ini `bFull Screen=0`——注意游戏运行时改 ini 会被回写覆盖，要么游戏里调，
     要么关游戏后改。窗口模式 + 桌面分辨率下，Alt-Tab、页面输入、弹窗全部正常。
   - **打字进游戏（2026-10-30 终版：源码运行 + 文字注入）**：Mantella 现跑魔改源码版
     （`E:\code\mantella_source`，v0.14 + 4 处补丁，补丁文件 `mantella_v014_魔改补丁.patch`）：
     ① 无麦克风时 STT 监听静默跳过（不再崩溃/不再堵死服务）；
     ② HTTP 处理进线程池（服务不再被对话等输入堵死，网页/新连接永远可用）；
     ③ 新增 `POST /mantella_inject`——ts 页面「实时」面板输入框「发送到游戏」的文字直接注入
        为玩家发言，游戏内 NPC 原生回应。**无需 H 键、无需粘贴、无需输入法、无需 MCM**。
     启动：**桌面快捷方式「老滚5 SKSE (MO2)」已集成**——双击先起源码版 Mantella（4998 就绪
     才进游戏）。手动兜底：`run_mantella_source.bat`（忘了走快捷方式流程，SKSE 会拉起旧 exe
     兜底，语音正常但页面发字会提示被拒绝）。Python 3.11.9 在 `E:\code\py311`，venv 在源码
     目录 `.venv`，依赖清华源安装（moonshine/ playsound 两个 git/源码包不需要）。
     **源码版读 key 的位置和 exe 不同**：`E:\code\mantella_source\GPT_SECRET_KEY.txt`
     （启动器每次自动从 Documents 同步；漏了会 401 令牌无效——key 为空时回退到环境变量）。
     备用：旧 exe 照常能跑（SKSE 忘跑源码版时自动拉起它）；游戏内 H+Ctrl+V 也仍可用
     （SkyrimInputMethod 已装）。ts 页面「网页输入」健康点照旧。
3. 看中谁（推荐找个女声 NPC，如旅店老板娘/女猎人），用 **NFF** 的「招募」功能收为随从——之后 AI 陪跑全程。
4. 对话历史在 `Documents\My Games\Mantella\Data\Skyrim\conversations\`。**只在对话结束/重载时
   落盘**（源码 `conversation.py` 只有 end/reload 才调 save），聊的过程中 ts-assistant 页面是空的，
   说 goodbye 结束后 ~10 秒内自动出现（结束时会发一次记忆摘要 LLM 请求）。结束关键词默认只有
   英文，中文（再见/拜拜/告辞/我先走了）已加进 config.ini，重启 Mantella 生效。
5. **ts-assistant 有配套页面**（菜单 → 工作流 → 老滚5随从）：可以看这些对话记录（按角色、分段渲染）
   和截游戏画面（手动或定时自动截，独占全屏也能截，走 ffmpeg ddagrab）；详见 ts-assistant
   仓库 AGENTS.md 的「老滚5随从」节。

## 5. 验收清单

- [ ] 打字提问 → NPC 以中文回复 + 游戏内字幕
- [ ] 津风音色（不是 Piper 机械音）
- [ ] 说话时嘴动（.lip 生成正常）
- [ ] NFF 收随从后过图/战斗不丢人
- [ ] Mantella 黑窗全程开着不关

## 6. 已知坑

- **Steam 自动更新会打崩 SKSE**：更新后 MO2-SKSE 启动报错，等 SKSE 出新版或临时回退（Steam 里关自动更新最省心）。
- **2026-10-30 实战：1.7.104 更新打崩 Mantella**：Steam 推送 1.7.104 后 SKSE 2.3.1/地址库 v13 都能跟上，
  但 Mantella 0.14 的 4 个 SKSE DLL（MantellaDialogue/Launcher/Subtitles/SKSE_HTTP）只认 1.6.1170，
  SKSE 弹「plugin failed to load」框且默认退出游戏（主对话循环 93 处调 SKSE_HTTP，点否也没用）。
  **官方修复要等 Mantella 更新**，本机已回退 1.6.1170：
  1. Steam 控制台（Win+R `steam://nav/console`）依次跑三条 download_depot（manifest 见
     Nexus 文章 6536「Steam Manifest List」，1170 = 8442952117333549665 / 8042843504692938467 / 1914580699073641964），
     落地在 `D:\Steam\steamapps\content\app_489830\depot_48983X\`；
  2. 三个 depot 目录整体覆盖到游戏目录（保覆盖不删除，锁暝/汉化等散装文件不受影响）；
  3. 换装 SKSE 2.2.6（GitHub ianpatt/skse64 release，配 1.6.1170），删掉 skse64_1_7_104.dll；
  4. 数据校验点：SkyrimSE.exe 版本应为 1.6.1170.0；skse64.log 四个 Mantella DLL 均 loaded correctly。
  1170 的 depot 备份留在 `D:\Steam\steamapps\content\app_489830\`（15GB，被强制更新时可直接再覆盖）；
  注意别在 Steam 里对游戏做「验证完整性」，会把文件刷回最新版。1.6.1179 是 GOG 专属版本，Steam 没有。
- **CPU 合成延迟**：一句 3~5s 等待。缓解：`max_response_sentences_single` 调小；Mantella 开 `fast_response_mode`；
  根治：给 Python312 装 CUDA 版 torch/gsv-tts-lite 走 GPU。
- **口型（.lip）本机未通**：Mantella 自带的 34MB FaceFXWrapper（内嵌 Creation Kit 构建，在
  `mods\Mantella\Sound\Voice\Processing\`）在本机 Windows 26200 上**静默 exit 1**——沙箱内外、
  无空格路径、WOW64/UCRT/x86 运行库全查过，Defender 无拦截，原因未明（2026-10-30）。
  已按 v0.14 调用契约配好 `facefx_folder`（mod 内 `SKSE\Plugins\MantellaSoftware\facefx\`，
  exe + FonixData.cdf，cdf 取自 FonixData mod）。修好前声音/字幕正常、嘴不动、日志每句报
  `LIP generation failed`。备选：Steam 装 Creation Kit 走 LipGenerator，或从 GitHub 下官方
  FaceFXWrapper 0.41 替换（本机网络当时拉不动 GitHub release 文件）。
- 桥没启动时 Mantella 会静默没有语音（日志里 warn），先进游戏前确认 `curl 127.0.0.1:8792/health` ready。
- mod 全装在 MO2 虚拟目录，卸载=取消勾选；游戏目录本体保持干净。
- 本机没插麦克风/录音设备：Mantella 报 `sounddevice.PortAudioError … MME error 1` 是开不了录音流，
  不是 bug；打字对话（UIExtensions）不受影响，要语音输入先插麦并在声音设置启用。
- 桥进程也可能悄悄挂掉（2026-10-30 实战：Mantella 16:20 启动时桥已死，还连累它去自启不存在的
  本地 XTTS 报 `WinError 267`）。进游戏前 `curl 127.0.0.1:8792/health`，挂了就重跑 `run_bridge.bat`。
- 别对着 Program Files 里的老安装位置硬装，权限+路径双坑。
