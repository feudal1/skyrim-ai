# 老滚5「发送文字进游戏」：把文本送进 Mantella 对话输入框。
# 流程：文本写剪贴板 → 聚焦天际窗口 → 模拟 H 打开输入菜单（UIExtensions）→ Ctrl+V 粘贴 → 回车。
# 依赖：SkyrimInputMethod 插件（让游戏输入框支持粘贴）。
# 用法：send_to_skyrim.ps1 -TextFile <utf8 文本文件路径>   （文本走文件避免引号转义问题）
# 输出：SENT=ok / NO_WINDOW / NO_TEXT
param(
    [Parameter(Mandatory = $true)][string]$TextFile
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $TextFile)) { Write-Output "NO_TEXT"; exit 1 }
$Text = (Get-Content -Raw -Encoding UTF8 $TextFile).Trim()
if (-not $Text) { Write-Output "NO_TEXT"; exit 1 }

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class SkyrimSend {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll", SetLastError = true)] public static extern uint SendInput(uint n, INPUT[] inputs, int size);

    [StructLayout(LayoutKind.Sequential)]
    public struct KEYBDINPUT {
        public ushort vk;
        public ushort scan;
        public uint flags;
        public uint time;
        public IntPtr extra;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct INPUT {
        public uint type;
        public KEYBDINPUT ki;
        public ulong pad; // 补齐到 40 字节（x64 SendInput 要求）
    }

    // vkMode=false：scan 为扫描码（游戏认）；vkMode=true：scan 传 VK 码
    public static void Key(ushort code, bool up, bool vkMode) {
        INPUT[] inputs = new INPUT[1];
        inputs[0].type = 1;
        inputs[0].ki.vk = vkMode ? code : (ushort)0;
        inputs[0].ki.scan = vkMode ? (ushort)0 : code;
        inputs[0].ki.flags = (uint)((up ? 2 : 0) | (vkMode ? 0 : 8));
        SendInput(1, inputs, Marshal.SizeOf(typeof(INPUT)));
    }
    public static void Tap(ushort code, bool vkMode) {
        Key(code, false, vkMode);
        System.Threading.Thread.Sleep(35);
        Key(code, true, vkMode);
    }
    public static void Paste() { // Ctrl+V
        Key(0x11, false, true);
        System.Threading.Thread.Sleep(40);
        Tap(0x2F, false);
        System.Threading.Thread.Sleep(40);
        Key(0x11, true, true);
    }
}
"@

Set-Clipboard -Value $Text

$proc = Get-Process SkyrimSE -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $proc) {
    $proc = Get-Process Skyrim -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
}
if (-not $proc) { Write-Output "NO_WINDOW"; exit 1 }

$handle = $proc.MainWindowHandle
[SkyrimSend]::ShowWindow($handle, 9) | Out-Null   # SW_RESTORE：最小化时恢复
[SkyrimSend]::SetForegroundWindow($handle)
Start-Sleep -Milliseconds 300

[SkyrimSend]::Tap(0x23, $false)                    # H：打开 Mantella 输入菜单（扫描码）
Start-Sleep -Milliseconds 550
[SkyrimSend]::Paste()                              # Ctrl+V 粘贴（SkyrimInputMethod 支持游戏内粘贴）
Start-Sleep -Milliseconds 250
[SkyrimSend]::Tap(0x1C, $false)                    # 回车提交

Start-Sleep -Milliseconds 200
Write-Output "SENT=ok"
