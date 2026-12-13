"""捕获本进程实际原生消息框 HWND，与实际工作台按屏幕坐标合成；不重绘提示文字。"""
from pathlib import Path
import sys,json,time,ctypes
from ctypes import wintypes
from PIL import ImageGrab
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.ui.ui_widgets import enable_windows_dpi
enable_windows_dpi()
def main():
    payload=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    user=ctypes.windll.user32
    cbtype=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.EnumWindows.argtypes=[cbtype,wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
    deadline=time.monotonic()+30;found=[]
    def visit(hwnd,param):
        title=ctypes.create_unicode_buffer(512);name=ctypes.create_unicode_buffer(128)
        user.GetWindowTextW(hwnd,title,512);user.GetClassNameW(hwnd,name,128)
        thread=user.GetWindowThreadProcessId(hwnd,None)
        if thread==payload['thread'] and title.value==payload['title'] and name.value=='#32770':found.append(hwnd)
        return True
    while time.monotonic()<deadline and not found:user.EnumWindows(cbtype(visit),0);time.sleep(.05)
    assert found,'native messagebox not found'
    hwnd=found[0]
    try:
        time.sleep(.25)
        rect=wintypes.RECT();user.GetWindowRect(hwnd,ctypes.byref(rect))
        # 系统原生对话框可能按整个桌面居中；将本进程弹窗移动到工作台内以完整展示。
        user.SetWindowPos(hwnd,None,payload['bounds'][0]+(1440-(rect.right-rect.left))//2,
                          payload['bounds'][1]+(900-(rect.bottom-rect.top))//2,0,0,0x15)
        time.sleep(.15)
        user.GetWindowRect(hwnd,ctypes.byref(rect))
        base=ImageGrab.grab(window=payload['root']);dialog=ImageGrab.grab(window=hwnd)
        offset=(rect.left-payload['bounds'][0],rect.top-payload['bounds'][1]);base.paste(dialog,offset)
        base.save(payload['image'])
        Path(payload['image']).with_suffix('.json').write_text(json.dumps({'method':'actual root and native dialog HWND captures at actual screen coordinates','dialog_rect':[rect.left,rect.top,rect.right,rect.bottom],'offset':offset},indent=2),encoding='utf-8')
    finally:user.PostMessageW(hwnd,0x10,0,0)
if __name__=='__main__':main()
