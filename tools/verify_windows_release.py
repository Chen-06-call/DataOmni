"""对最终 EXE 进行隔离启动；可选在草稿中安装/运行/卸载实际安装包。"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
from src.version import __version__


def process_parents():
    """只识别本次启动的进程树，避免关闭用户其他窗口。"""
    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]
    kernel = ctypes.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateToolhelp32Snapshot(2, 0)
    result = {}
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(entry)
        ok = kernel.Process32FirstW(handle, ctypes.byref(entry))
        while ok:
            result[entry.th32ProcessID] = entry.th32ParentProcessID
            ok = kernel.Process32NextW(handle, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(handle)
    return result


def own_windows(parent_pid):
    parents = process_parents()
    result = []
    user = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    def callback(hwnd, _):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        ancestor = pid.value
        seen = set()
        while ancestor and ancestor not in seen:
            seen.add(ancestor)
            if ancestor == parent_pid:
                title = ctypes.create_unicode_buffer(1024)
                user.GetWindowTextW(hwnd, title, len(title))
                if title.value:
                    result.append((hwnd, pid.value, title.value))
                break
            ancestor = parents.get(ancestor, 0)
        return True
    user.EnumWindows(callback_type(callback), 0)
    return result


def normal_startup(exe, output, *, capture=False):
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
        env.pop(key, None)
    env["PATH"] = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32")
    env["APPDATA"] = str(output / "appdata")
    env["MPLCONFIGDIR"] = str(output / "matplotlib")
    process = subprocess.Popen([str(exe)], cwd=output, env=env)
    found = None
    try:
        deadline = time.monotonic() + 90
        while process.poll() is None and time.monotonic() < deadline:
            for window in own_windows(process.pid):
                if f"DataOmni {__version__}" in window[2] and "数据分析工作台" in window[2]:
                    found = window
                    break
            if found:
                break
            time.sleep(.1)
        if found is None:
            raise RuntimeError(f"未发现本次 EXE 主窗口；退出码 {process.poll()}")
        # 更新检查启动后仍保持正常，随后通过该进程自己的 WM_CLOSE 退出。
        time.sleep(3)
        if process.poll() is not None:
            raise RuntimeError("主窗口提前退出。")
        visual = {}
        if capture:
            from PIL import ImageGrab
            user = ctypes.windll.user32
            user.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user.SendMessageW.restype = wintypes.LPARAM
            # WM_GETICON 只读取本次 EXE 窗口的图标；截图也限于该窗口句柄。
            icon = user.SendMessageW(found[0], 0x7F, 1, 0) or user.SendMessageW(found[0], 0x7F, 0, 0)
            icon_source = "window"
            if not icon:
                # Tk 的 iconbitmap(default=...) 可把图标放在窗口类上，WM_GETICON 会返回 0。
                # 按 Windows 标准回退顺序读取类图标，避免把继承图标误判为缺失。
                get_class_icon = getattr(user, "GetClassLongPtrW", user.GetClassLongW)
                get_class_icon.argtypes = [wintypes.HWND, ctypes.c_int]
                get_class_icon.restype = ctypes.c_size_t
                icon = get_class_icon(found[0], -14) or get_class_icon(found[0], -34)
                icon_source = "window_class"
            if not icon:
                raise RuntimeError("主窗口未返回图标句柄。")
            screenshot = output / "startup.png"
            image = ImageGrab.grab(window=found[0])
            image.save(screenshot)
            visual = {"window_icon_present": True, "icon_source": icon_source,
                      "screenshot": str(screenshot), "image_size": list(image.size)}
        ctypes.windll.user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        ctypes.windll.user32.PostMessageW(found[0], 0x10, 0, 0)
        exit_code = process.wait(timeout=30)
        if exit_code:
            raise RuntimeError(f"关闭退出码 {exit_code}")
        return {"title": found[2], "exit_code": exit_code, "isolated_python_path": True, **visual}
    finally:
        if process.poll() is None:
            for hwnd, _, _ in own_windows(process.pid):
                ctypes.windll.user32.PostMessageW(hwnd, 0x10, 0, 0)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


def install_smoke(output):
    import winreg
    uninstall_key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall_key):
            raise RuntimeError("已有 DataOmni 安装注册信息，为保留用户状态停止安装烟测。")
    except FileNotFoundError:
        pass
    install_dir = output / "installed"
    if install_dir.exists():
        raise RuntimeError("安装验收目录已存在，请使用新的 --output 目录。")
    subprocess.run([str(ROOT / "release" / "DataOmni-Setup.exe"), "/S", f"/D={install_dir}"],
                   check=True, timeout=180)
    exe = install_dir / "DataOmni.exe"
    try:
        if build.sha256(exe) != build.sha256(ROOT / "release" / "DataOmni.exe"):
            raise RuntimeError("安装后的 EXE 哈希不一致。")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall_key) as key:
            assert winreg.QueryValueEx(key, "DisplayVersion")[0] == __version__
        frozen = build.smoke_exe(exe, output / "installed-self-test")
        startup = normal_startup(exe, output / "installed-startup")
    finally:
        uninstaller = install_dir / "Uninstall.exe"
        if uninstaller.exists():
            # _?= 让卸载器原地运行，父进程可以等待真实卸载完成。
            subprocess.run([str(uninstaller), "/S", f"_?={install_dir}"], check=True, timeout=60)
    if exe.exists():
        raise RuntimeError("卸载后程序仍存在。")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall_key):
            raise RuntimeError("卸载注册信息未清除。")
    except FileNotFoundError:
        pass
    return {"payload_hash_match": True, "frozen": frozen, "startup": startup,
            "uninstall_removed_app_and_registry": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-smoke", action="store_true")
    parser.add_argument("--capture", action="store_true", help="读取主窗口图标并保存该 EXE 的窗口截图")
    parser.add_argument("--output", type=Path, default=ROOT / "草稿" / "release-validation" / "windows")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    evidence = {"version": __version__, "status": "failed"}
    try:
        build.validate_release(ROOT / "release")
        evidence["frozen"] = build.smoke_exe(ROOT / "release" / "DataOmni.exe", output / "exe-self-test")
        evidence["startup"] = normal_startup(ROOT / "release" / "DataOmni.exe", output / "exe-startup", capture=args.capture)
        if args.install_smoke:
            evidence["installer"] = install_smoke(output)
        evidence["status"] = "ok"
    finally:
        (output / "windows-result.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
