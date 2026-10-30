# 老滚5输入桥：全局热键 Ctrl+Alt+M 唤出独立输入窗（不抢游戏画面），打中文回车后
# 自动把文字送进 Mantella 对话：聚焦天际窗口 → 模拟 H 打开输入菜单 → Ctrl+V 粘贴 → 回车。
# 依赖：SkyrimInputMethod（SKSE 插件，粘贴已在游戏输入框可用）；本机无麦，这是主要输入通道。
# 启动：`pythonw input_bridge.py`（chat-proxy 会 detached 拉起并巡检 8798），也可 run_input_bridge.bat。
import ctypes
import http.server
import queue
import threading
import time
import tkinter as tk
from ctypes import wintypes

HEALTH_PORT = 8798  # chat-proxy 巡检口（8790/8791/8792/8796 已占用）
HOTKEY_ID = 0xB00B
MOD_ALT, MOD_CONTROL = 0x0001, 0x0002
VK_M = 0x4D
SKYRIM_TITLES = ("Skyrim Special Edition", "Skyrim")
H_SCAN, V_SCAN, ENTER_SCAN = 0x23, 0x2F, 0x1C  # H / V / 回车 扫描码
KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0002, 0x0008

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    try:
        print(line, flush=True)
    except OSError:
        pass


# —— 键盘模拟（SendInput，扫描码方式，游戏才认） ——
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_ubyte * 32)]

    _anonymous_ = ("i",)
    _fields_ = [("type", wintypes.DWORD), ("i", _I)]


def send_key(scan: int, up: bool = False) -> None:
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    item = INPUT(type=0)
    item.ki = KEYBDINPUT(0, scan, flags, 0, None)
    user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))


def tap(scan: int, delay: float = 0.03) -> None:
    send_key(scan)
    time.sleep(delay)
    send_key(scan, up=True)


def set_clipboard(text: str) -> None:
    CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
    # 64 位下必须声明真实返回类型，否则 HGLOBAL/HWND 被截断成 32 位 → 空指针崩溃
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HGLOBAL)
    buf = ctypes.create_unicode_buffer(text)
    if not user32.OpenClipboard(None):
        raise OSError("OpenClipboard 失败（剪贴板被占用）")
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, ctypes.sizeof(buf))
        if not h:
            raise OSError("GlobalAlloc 失败")
        p = kernel32.GlobalLock(h)
        if not p:
            raise OSError("GlobalLock 失败")
        ctypes.memmove(p, buf, ctypes.sizeof(buf))
        kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
            kernel32.GlobalFree(h)
            raise OSError("SetClipboardData 失败")
    finally:
        user32.CloseClipboard()


def find_skyrim() -> int:
    user32.FindWindowW.restype = wintypes.HWND
    user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
    for title in SKYRIM_TITLES:
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            return hwnd
    return 0


def focus_skyrim() -> bool:
    user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    hwnd = find_skyrim()
    if not hwnd:
        return False
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    return bool(find_skyrim())


def deliver(text: str) -> str:
    """聚焦天际 → H 开菜单 → 粘贴 → 回车。返回状态描述。"""
    if not focus_skyrim():
        return "没找到天际窗口（游戏没在跑？）"
    time.sleep(0.15)
    set_clipboard(text)
    tap(H_SCAN)
    time.sleep(0.45)  # 等 UIExtensions 输入菜单弹出
    user32.keybd_event(0x11, 0, 0, 0)  # Ctrl down
    tap(V_SCAN)
    user32.keybd_event(0x11, 0, 2, 0)  # Ctrl up
    time.sleep(0.2)
    tap(ENTER_SCAN)
    return f"已发送：{text}"


# —— 热键线程（game-buddy 同款 RegisterHotKey 模式） ——
def hotkey_loop(ui: "queue.Queue") -> None:
    user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT, VK_M)
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == 0x0312:  # WM_HOTKEY
            ui.put(("show", None))


# —— 健康口 + 发送口（chat-proxy 巡检 8798；/api/skyrim/send 转发到 /send） ——
def health_server() -> None:
    import json as _json

    class H(http.server.BaseHTTPRequestHandler):
        def _json(self, code: int, obj: dict) -> None:
            body = _json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path.split("?")[0] == "/health":
                self._json(200, {"ok": True, "app": "skyrim-input-bridge"})
                return
            self._json(404, {"ok": False})

        def do_POST(self):  # noqa: N802
            if self.path.split("?")[0] != "/send":
                self._json(404, {"ok": False})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                body = _json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                text = str(body.get("text") or "").strip()
                if not text or len(text) > 300:
                    self._json(400, {"ok": False, "message": "text 需为 1~300 字"})
                    return
                result = deliver(text)
                self._json(200, {"success": result.startswith("已发送"), "message": result})
            except Exception as e:  # 防御：桥不能崩
                self._json(200, {"success": False, "message": f"{type(e).__name__}: {e}"})

        def log_message(self, *a):  # 静默
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", HEALTH_PORT), H)
    srv.serve_forever()


class InputWindow:
    def __init__(self, ui: "queue.Queue") -> None:
        self.ui = ui
        self.root = tk.Tk()
        self.root.title("老滚5输入桥 (Ctrl+Alt+M)")
        self.root.withdraw()
        self.root.attributes("-topmost", True)
        self.root.geometry("460x110+560+680")
        self.root.bind("<Return>", lambda e: self.submit())
        self.root.bind("<Escape>", lambda e: self.hide())
        self.entry = tk.Entry(self.root, font=("Microsoft YaHei UI", 14))
        self.entry.pack(fill="x", padx=10, pady=(10, 4))
        self.entry.focus_set()
        self.status = tk.Label(
            self.root,
            text="回车发送到游戏内对话（自动 H → 粘贴 → 回车）· Esc 关闭",
            fg="#666",
            font=("Microsoft YaHei UI", 9),
        )
        self.status.pack(fill="x", padx=10, pady=(0, 8))

    def show(self) -> None:
        self.entry.delete(0, "end")
        self.status.config(text="回车发送到游戏内对话（自动 H → 粘贴 → 回车）· Esc 关闭", fg="#666")
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def hide(self) -> None:
        self.root.withdraw()

    def poll(self) -> None:
        try:
            while True:
                kind, _ = self.ui.get_nowait()
                if kind == "show":
                    self.show()
        except queue.Empty:
            pass
        self.root.after(60, self.poll)

    def submit(self) -> None:
        text = self.entry.get().strip()
        if not text:
            return
        self.hide()
        self.status.config(text="发送中…", fg="#3b6fe0")
        result = deliver(text)
        log(result)
        self.entry.delete(0, "end")


def main() -> None:
    threading.Thread(target=health_server, daemon=True).start()
    ui: "queue.Queue" = queue.Queue()
    threading.Thread(target=hotkey_loop, args=(ui,), daemon=True).start()
    win = InputWindow(ui)
    log("输入桥就绪：Ctrl+Alt+M 唤出输入窗")
    win.root.after(60, win.poll)
    win.root.mainloop()


if __name__ == "__main__":
    main()
