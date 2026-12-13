"""捕获本次 Tk 工作台和原生菜单窗口，按实际屏幕坐标组合，完成后退出菜单。"""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import sys
import time
from PIL import ImageGrab

# 辅助进程必须与主程序采用同样 DPI 感知，否则 Win32 矩形会被虚拟化。
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.ui.ui_widgets import enable_windows_dpi
enable_windows_dpi()

class Info(ctypes.Structure):
    _fields_=[("cbSize",wintypes.DWORD),("flags",wintypes.DWORD),
              ("hwndActive",wintypes.HWND),("hwndFocus",wintypes.HWND),
              ("hwndCapture",wintypes.HWND),("hwndMenuOwner",wintypes.HWND),
              ("hwndMoveSize",wintypes.HWND),("hwndCaret",wintypes.HWND),("rcCaret",wintypes.RECT)]

def main():
    payload=json.loads(sys.argv[1])
    user=ctypes.windll.user32
    user.GetGUIThreadInfo.argtypes=[wintypes.DWORD,ctypes.POINTER(Info)]
    user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    user.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    callbacks=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.EnumWindows.argtypes=[callbacks,wintypes.LPARAM]
    info=Info();info.cbSize=ctypes.sizeof(info)
    try:
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            if user.GetGUIThreadInfo(payload["thread"],ctypes.byref(info)) and info.hwndMenuOwner: break
            time.sleep(.05)
        assert info.hwndMenuOwner,"Native menu owner missing"
        time.sleep(.3)
        windows=[]
        def visit(hwnd,param):
            name=ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd,name,256)
            thread=user.GetWindowThreadProcessId(hwnd,None)
            if name.value=="#32768" and thread==payload["thread"] and user.IsWindowVisible(hwnd):
                windows.append(hwnd)
            return True
        user.EnumWindows(callbacks(visit),0)
        assert windows, "Native popup window not found"
        # 当前远程桌面禁止整屏 BitBlt；窗口捕获均来自真实 HWND，未重绘菜单内容。
        base=ImageGrab.grab(window=payload["root"])
        pieces=[]
        for hwnd in windows:
            rect=wintypes.RECT()
            assert user.GetWindowRect(hwnd,ctypes.byref(rect))
            menu=ImageGrab.grab(window=hwnd)
            offset=(rect.left-payload["bounds"][0],rect.top-payload["bounds"][1])
            base.paste(menu,offset)
            pieces.append({"hwnd":hwnd,"rect":[rect.left,rect.top,rect.right,rect.bottom],
                           "offset":list(offset),"size":list(menu.size)})
        base.save(payload["image"])
        Path(payload["image"]).with_suffix(".json").write_text(
            json.dumps({"method":"actual native HWND captures composited at actual screen coordinates",
                        "root_size":list(base.size),"pieces":pieces},indent=2),encoding="utf-8")
    finally:
        # 仅向本次线程的菜单 owner 发送取消，不抢占其他应用的键鼠焦点。
        if info.hwndMenuOwner:
            user.PostMessageW(info.hwndMenuOwner,0x001F,0,0)
            user.PostMessageW(info.hwndActive,0x0100,0x1B,0)
            user.PostMessageW(info.hwndActive,0x0101,0x1B,0)

if __name__=="__main__":main()
