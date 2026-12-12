"""Native Windows folder picker (IFileOpenDialog + FOS_PICKFOLDERS) run in a helper subprocess.

Only for the local UI: the server runs on the same PC as the browser. One dialog at a time; the server's
event loop never blocks (the subprocess is awaited in a worker thread)."""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
import logging
import threading

_LOCK = threading.Lock()

_PS = r'''
param([string]$Initial = "", [string]$Log = "")
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @"
using System; using System.Runtime.InteropServices; using System.Windows.Forms;
public static class CayaFolderPicker {
  [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogCo {}
  [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IShellItem { void BindToHandler(IntPtr a, ref Guid b, ref Guid c, out IntPtr d); void GetParent(out IShellItem p);
    void GetDisplayName(uint sigdn, [MarshalAs(UnmanagedType.LPWStr)] out string name); void GetAttributes(uint m, out uint a); void Compare(IShellItem o, uint h, out int r); }
  [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IFileDialog {
    [PreserveSig] int Show(IntPtr owner); void SetFileTypes(uint c, IntPtr f); void SetFileTypeIndex(uint i); void GetFileTypeIndex(out uint i);
    void Advise(IntPtr p, out uint c); void Unadvise(uint c); void SetOptions(uint fos); void GetOptions(out uint fos);
    void SetDefaultFolder(IShellItem si); void SetFolder(IShellItem si); void GetFolder(out IShellItem si); void GetCurrentSelection(out IShellItem si);
    void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string n); void GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string n);
    void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string t); void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string t);
    void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string t); void GetResult(out IShellItem si); }
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHCreateItemFromParsingName(string path, IntPtr pbc, [MarshalAs(UnmanagedType.LPStruct)] Guid riid, out IShellItem item);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindow(string cls, string title);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
  [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool attach);
  [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, System.Text.StringBuilder sb, int n);
  public static string LogPath = null;
  static void Log(string m) { try { if (LogPath != null) System.IO.File.AppendAllText(LogPath, DateTime.Now.ToString("HH:mm:ss.fff") + " " + m + Environment.NewLine); } catch {} }
  static string FgTitle() { var sb = new System.Text.StringBuilder(256); GetWindowText(GetForegroundWindow(), sb, 256); return sb.ToString(); }
  static void Front(IntPtr h) {
    IntPtr fg = GetForegroundWindow(); uint ft = GetWindowThreadProcessId(fg, IntPtr.Zero), me = GetCurrentThreadId();
    bool att = ft != 0 && ft != me && AttachThreadInput(me, ft, true);
    keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
    BringWindowToTop(h); SetForegroundWindow(h);
    if (att) AttachThreadInput(me, ft, false);
  }
  public static string Pick(string initial) {
    var owner = new Form { TopMost = true, ShowInTaskbar = false, FormBorderStyle = FormBorderStyle.None, Opacity = 0, Width = 1, Height = 1, StartPosition = FormStartPosition.CenterScreen };
    owner.Show(); Front(owner.Handle); owner.Activate();
    Log("owner shown, foreground=" + FgTitle());
    var raise1 = new System.Threading.Timer(delegate { IntPtr d = FindWindow("#32770", "Klasör seç"); if (d != IntPtr.Zero) Front(d); }, null, 350, System.Threading.Timeout.Infinite);
    var probe = new System.Threading.Timer(delegate { IntPtr d = FindWindow("#32770", "Klasör seç"); if (d != IntPtr.Zero && GetForegroundWindow() != d) Front(d); System.Threading.Thread.Sleep(150); Log("dialog visible, foreground=" + FgTitle()); }, null, 900, System.Threading.Timeout.Infinite);
    var dlg = (IFileDialog)new FileOpenDialogCo();
    dlg.SetOptions(0x20 | 0x40 | 0x800); dlg.SetTitle("Klasör seç"); dlg.SetOkButtonLabel("Bu klasörü seç");
    if (!String.IsNullOrEmpty(initial) && System.IO.Directory.Exists(initial)) {
      try { IShellItem f; SHCreateItemFromParsingName(initial, IntPtr.Zero, typeof(IShellItem).GUID, out f); dlg.SetFolder(f); } catch {} }
    int hr = dlg.Show(owner.Handle); string path = null;
    if (hr == 0) { IShellItem r; dlg.GetResult(out r); r.GetDisplayName(0x80058000, out path); }
    owner.Close(); return path;
  }
}
"@
if ($Log) { [CayaFolderPicker]::LogPath = $Log }
$p = [CayaFolderPicker]::Pick($Initial)
if ($p) { Write-Output ("PATH:" + $p) } else { Write-Output "CANCEL" }
'''

_TK = ("import sys,tkinter as tk\nfrom tkinter import filedialog\nr=tk.Tk();r.withdraw();r.attributes('-topmost',True)\n"
       "p=filedialog.askdirectory(parent=r,initialdir=sys.argv[1] or None,title='Klasör seç',mustexist=True)\n"
       "sys.stdout.buffer.write((('PATH:'+p) if p else 'CANCEL').encode('utf-8'))")


class DialogBusy(Exception):
    pass


def available() -> bool:
    if sys.platform != "win32" or os.environ.get("TILVAR_NO_NATIVE_DIALOG"):
        return False
    try:  # session 0 = service / no desktop
        import ctypes
        sid = ctypes.c_ulong(0)
        if ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid)) and sid.value == 0:
            return False
    except Exception:  # noqa: BLE001
        pass
    return bool(shutil.which("powershell") or shutil.which("powershell.exe"))


def _parse(out: str) -> tuple[bool, str | None]:
    for line in (out or "").splitlines()[::-1]:
        line = line.strip()
        if line.startswith("PATH:"):
            return True, line[5:].strip() or None
        if line == "CANCEL":
            return True, None
    return False, None


_state: dict = {"proc": None, "started": 0.0}
log = logging.getLogger("tilvar.native_dialog")
STALE_SECONDS = 120


def _log_path() -> str:
    import tempfile
    return os.path.join(tempfile.gettempdir(), "caya-picker-debug.log")


def _bring_to_front(pid: int) -> bool:
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(h, _):
            p = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value == pid and u.IsWindowVisible(h):
                found.append(h)
            return True
        u.EnumWindows(cb, 0)
        for h in found:
            u.SetForegroundWindow(h)
        return bool(found)
    except Exception:  # noqa: BLE001
        return False


def _run_blocking(initial: str, timeout: float) -> str | None:
    import tempfile
    import time
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:  # let the helper take the foreground (we are the process that received the user's click)
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    except Exception:  # noqa: BLE001
        pass
    fd, script = tempfile.mkstemp(suffix=".ps1", prefix="caya-picker-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
            f.write(_PS)
        proc = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", script,
                                 "-Initial", initial or "", "-Log", _log_path()],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
        _state.update(proc=proc, started=time.monotonic())
        log.info("native folder dialog helper pid=%s", proc.pid)
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            raise RuntimeError("pencere zaman aşımına uğradı")
        if err:
            log.warning("native dialog stderr: %s", err.decode("utf-8", "replace")[:800])
        ok, path = _parse(out.decode("utf-8", "replace"))
        if ok:
            return path
        tail = (err or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or [f"çıkış kodu {proc.returncode}"]
        log.warning("powershell picker failed (%s); trying tkinter", tail[0])
    finally:
        _state.update(proc=None)
        try:
            os.unlink(script)
        except OSError:
            pass
    r = subprocess.run([sys.executable, "-c", _TK, initial or ""], capture_output=True, timeout=timeout, creationflags=flags)
    ok, path = _parse(r.stdout.decode("utf-8", "replace"))
    if not ok:
        raise RuntimeError("pencere açılamadı")
    return path.replace("/", "\\") if path else None


async def pick_folder(initial: str = "", timeout: float = 300) -> str | None:
    import time
    if not _LOCK.acquire(blocking=False):
        proc = _state.get("proc")
        if proc is not None and proc.poll() is None and time.monotonic() - _state.get("started", 0) > STALE_SECONDS:
            proc.kill()
            raise DialogBusy("Eski Windows klasör penceresi kapatıldı; tekrar deneyin.")
        if proc is not None and proc.poll() is None:
            _bring_to_front(proc.pid)
        raise DialogBusy("Windows klasör penceresi zaten açık; öne getirildi.")
    try:
        return await asyncio.to_thread(_run_blocking, initial, timeout)
    finally:
        _LOCK.release()
