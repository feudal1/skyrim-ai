"""Mantella（老滚5 AI NPC）的 GPT-SoVITS 语音桥：暴露 OpenAI 兼容 /v1/audio/speech。

Mantella 侧配置（settings：tts_service = OpenAI-Compatible，openai_tts_url = http://127.0.0.1:8792）
→ 台词 POST 到这里（input=台词，voice=游戏内语音类型名，如 femaleyoungeager）
→ voice 映射成 GPT-SoVITS 预设（默认津风 amatsukaze；config.yaml 可加 mantella_voice_map 覆盖）
→ synth_wav 合成 16bit WAV 返回，Mantella 在游戏内播放并生成口型。

  本仓库根目录：python mantella_tts_bridge.py   （或双击 run_bridge.bat）
  引擎在同机 python-tools 仓库：ptools.tts.gsv（PYTHONPATH 由 run_bridge.bat 接好）
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8792  # 8790 ptools 命令桥、8791 gsv-lite 已占用，别挪

_state: dict[str, Any] = {
    "ready": False,
    "error": None,
    "device": None,
    "preset": None,
    "loaded_s": None,
    "last_synth": None,  # {"ok": bool, "preset": str, "voice": str, "s": float, "error": str}
}
_cfg: dict[str, Any] = {}
_infer_lock = threading.Lock()


def _load_cfg() -> dict[str, Any]:
    cfg_path = Path(__file__).resolve().parent / "config.yaml"
    try:
        import yaml

        with open(cfg_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def _preset_for(voice: str) -> str:
    """Mantella 的 voice（游戏内语音类型名，已 lowercase）→ GPT-SoVITS 预设。

    config.yaml 示例：
      mantella_default_preset: amatsukaze
      mantella_voice_map: {"femaleyoungeager": amatsukaze, "femalecommander": laffey_anan}
    映射键支持包含匹配（Mantella 会对 voice 名做清洗，前后可能带修饰）。
    """
    v = (voice or "").strip().lower()
    mapping = {
        str(k).strip().lower(): str(val).strip()
        for k, val in (_cfg.get("mantella_voice_map") or {}).items()
    }
    if v in mapping:
        return mapping[v]
    for key, val in mapping.items():
        if key and key in v:
            return val
    return str(_cfg.get("mantella_default_preset") or "amatsukaze")


def _warmup() -> None:
    from ptools.tts.gsv import warmup_engine

    t0 = time.time()
    try:
        gpt_model = _cfg.get("gsv_gpt_model") or None
        sovits_model = _cfg.get("gsv_sovits_model") or None
        if gpt_model and not os.path.exists(str(gpt_model)):
            print(f"[mantella-tts] 自定义 GPT 权重不存在，用底模：{gpt_model}", flush=True)
            gpt_model = None
        if sovits_model and not os.path.exists(str(sovits_model)):
            print(f"[mantella-tts] 自定义 SoVITS 权重不存在，用底模：{sovits_model}", flush=True)
            sovits_model = None
        device = warmup_engine(
            use_bert=bool(_cfg.get("gsv_use_bert", False)),
            use_flash_attn=bool(_cfg.get("gsv_use_flash_attn", False)),
            auto_bert=bool(_cfg.get("gsv_auto_bert", False)),
            gpt_model=gpt_model,
            sovits_model=sovits_model,
        )
        _state["device"] = device
        _state["ready"] = True
        _state["loaded_s"] = round(time.time() - t0, 1)
        print(
            f"[mantella-tts] 就绪 {_state['loaded_s']}s  device={device}  "
            f"默认预设={_state['preset']}",
            flush=True,
        )
    except Exception as e:
        _state["error"] = f"{type(e).__name__}: {e}"
        print(f"[mantella-tts] 加载失败: {_state['error']}", flush=True)
        traceback.print_exc()


def _synthesize(body: dict[str, Any]) -> bytes:
    from ptools.tts.gsv import synth_wav

    text = str(body.get("input") or body.get("text") or "").strip()
    if not text:
        raise ValueError("empty input text")
    voice = str(body.get("voice") or "")
    preset = _preset_for(voice)
    fmt = str(body.get("response_format") or "wav").lower()
    if fmt not in ("wav", ""):
        print(f"[mantella-tts] 客户端要求 {fmt}，本桥只出 wav，忽略", flush=True)
    t0 = time.time()
    # 引擎单实例，逐条合成（Mantella 一句一请求）
    with _infer_lock:
        wav = synth_wav(
            text,
            preset=preset,
            spk_audio_path=_cfg.get("gsv_spk_audio") or None,
            prompt_audio_path=_cfg.get("gsv_prompt_audio") or None,
            prompt_audio_text=_cfg.get("gsv_prompt_text") or None,
            use_bert=bool(_cfg.get("gsv_use_bert", False)),
            use_flash_attn=bool(_cfg.get("gsv_use_flash_attn", False)),
            auto_bert=bool(_cfg.get("gsv_auto_bert", False)),
            gpt_model=_cfg.get("gsv_gpt_model") or None,
            sovits_model=_cfg.get("gsv_sovits_model") or None,
        )
    elapsed = round(time.time() - t0, 2)
    _state["last_synth"] = {
        "ok": True,
        "preset": preset,
        "voice": voice,
        "s": elapsed,
        "error": "",
    }
    print(f"[mantella-tts] 合成 {elapsed}s  preset={preset}  voice={voice or '(空)'}  {len(wav)}B", flush=True)
    return wav


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("[mantella-tts] " + (fmt % args) + "\n")

    def _send_json(self, code: int, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/health", "/ping"):
            # Mantella 启动时 GET 根路径探活：任何 HTTP 响应都算在线；加载中也 200
            code = 500 if _state["error"] else 200
            self._send_json(
                code,
                {
                    "ok": bool(_state["ready"]),
                    "ready": bool(_state["ready"]),
                    "error": _state["error"],
                    "device": _state["device"],
                    "preset": _state["preset"],
                    "loaded_s": _state["loaded_s"],
                    "last_synth": _state["last_synth"],
                },
            )
            return
        self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        # openai_compatible 客户端：base url 不带 /v1 时打 /v1/audio/speech，带了就打 /audio/speech
        if path not in ("/v1/audio/speech", "/audio/speech"):
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        if not _state["ready"]:
            self._send_json(
                503,
                {"ok": False, "error": _state["error"] or "model loading"},
            )
            return
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(body, dict):
                raise ValueError("json object required")
        except Exception as e:
            self._send_json(400, {"ok": False, "error": f"bad json: {e}"})
            return
        try:
            wav = _synthesize(body)
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        except Exception as e:
            traceback.print_exc()
            _state["last_synth"] = {
                "ok": False,
                "voice": str(body.get("voice") or ""),
                "error": f"{type(e).__name__}: {e}",
            }
            self._send_json(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        # Authorization 本地不校验（Mantella 对本地 URL 发的是假 key）
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(wav)))
        self.end_headers()
        self.wfile.write(wav)


def main(argv: list[str] | None = None) -> int:
    global _cfg
    args = argv if argv is not None else sys.argv[1:]
    host = os.environ.get("MANTELLA_TTS_HOST", DEFAULT_HOST)
    port = DEFAULT_PORT
    for a in args:
        if ":" in a:
            host, _, p = a.rpartition(":")
            port = int(p)
        else:
            port = int(a)

    _cfg = _load_cfg()
    _state["preset"] = str(
        _cfg.get("mantella_default_preset") or _cfg.get("gsv_character") or "amatsukaze"
    )

    # 先侦听，Mantella 探活和 curl 才能等到 ready
    try:
        httpd = ThreadingHTTPServer((host, port), Handler)
    except OSError as e:
        print(f"[mantella-tts] 无法绑定 {host}:{port}: {e}", flush=True)
        return 1

    print(f"[mantella-tts] 监听 http://{host}:{port}  正在加载模型…", flush=True)
    threading.Thread(target=_warmup, name="gsv-warmup", daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("[mantella-tts] 停止", flush=True)
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
