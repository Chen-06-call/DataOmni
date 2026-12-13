"""1.2.0 真实 Tk 拖拽、原生菜单与导出截图；仅操作本进程窗口，使用临时偏好。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import ctypes
from ctypes import wintypes
import json
import tempfile
import subprocess
import time
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp

class GUIThreadInfo(ctypes.Structure):
    _fields_=[("cbSize",wintypes.DWORD),("flags",wintypes.DWORD),
              ("hwndActive",wintypes.HWND),("hwndFocus",wintypes.HWND),
              ("hwndCapture",wintypes.HWND),("hwndMenuOwner",wintypes.HWND),
              ("hwndMoveSize",wintypes.HWND),("hwndCaret",wintypes.HWND),
              ("rcCaret",wintypes.RECT)]

def main():
    out=ROOT/"草稿/release-1.2.0"
    screens=out/"screenshots"
    screens.mkdir(parents=True,exist_ok=True)
    record={"source":"人工构造教学订单，不是真实客户交易","images":[]}
    with tempfile.TemporaryDirectory(dir=out) as temp, patch("src.ui.ui_theme.preference_path",return_value=Path(temp)/"preferences.json"):
        root=tk.Tk()
        app=DataOmniApp(root,ui_scale=1)
        errors=[]
        root.report_callback_exception=lambda *args: errors.append(str(args))
        root.state("normal")
        root.geometry("1440x900+20+20")
        root.update()
        data=pd.DataFrame({"订单号":[1001,1002,1003,1004,1005,1006],
                           "商品名称":["便携式数据采集终端（专业版）","高精度温湿度传感器","多协议工业数据网关","可视化分析工作站","USB 调试适配器","桌面型实验教学套件"],
                           "分类":["仪器","传感器","网关","工作站","配件","教学"],
                           "数量":[2,6,3,1,8,4],
                           "金额":[1398.0,258.5,998.0,6999.0,59.9,1299.0]},
                          index=[3,3,4,4,5,5])
        def capture(name):
            for _ in range(3): root.update();time.sleep(.08)
            image=ImageGrab.grab(window=root.winfo_id())
            assert image.size==(1440,900),image.size
            image.save(screens/name)
            record["images"].append(str(screens/name))
        def wait():
            deadline=time.monotonic()+45
            while app.busy:
                root.update();time.sleep(.01)
                assert time.monotonic()<deadline
            root.update()
        try:
            app._loaded(data,"预览交互教学样例.csv")
            root.update()
            tree=app.data_tree;ui=app.preview_interactions
            for ident,width in zip(tree["columns"],[145,200,140,125,180]):
                tree.column(ident,width=width,stretch=False)
            root.update()
            capture("01_before_drag_1440x900.png")
            item=tree.get_children()[0]
            x,y,width,height=tree.bbox(item,"c1")
            point=next(((xx,yy) for yy in range(y) for xx in range(x+width-2,x+width+3)
                        if ui.boundary_at(xx,yy)=="c1"),None)
            assert point is not None
            xx,yy=point
            old=tree.column("c1","width")
            tree.event_generate("<Motion>",x=xx,y=yy)
            assert str(tree.cget("cursor"))=="sb_h_double_arrow"
            tree.event_generate("<ButtonPress-1>",x=xx,y=yy)
            tree.event_generate("<B1-Motion>",x=xx+180,y=yy)
            tree.event_generate("<ButtonRelease-1>",x=xx+180,y=yy)
            root.update()
            assert tree.column("c1","width")==old+180
            record["column_width"]={"before":old,"after":tree.column("c1","width")}
            capture("02_after_drag_1440x900.png")
            items=tree.get_children()
            tree.selection_set(items[1],items[3],items[5])
            x,y,width,height=tree.bbox(items[1],"c1")
            with patch.object(ui.menu,"tk_popup"):
                tree.event_generate("<Button-3>",x=x+25,y=y+height//2,
                                rootx=tree.winfo_rootx()+x+25,rooty=tree.winfo_rooty()+y+height//2)
            ui.menu.invoke(0)
            assert root.clipboard_get()==data.iloc[1,1]
            assert "已复制到剪贴板" in app.status_var.get()
            capture("03_copied_status_1440x900.png")
            # Windows 的 TrackPopupMenu 使用原生消息循环；辅助进程仅截取本窗口，
            # 再向本进程的菜单 owner 投递 WM_CANCELMODE，不能用 Tk after 关闭。
            user=ctypes.windll.user32
            user.GetGUIThreadInfo.argtypes=[wintypes.DWORD,ctypes.POINTER(GUIThreadInfo)]
            user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
            main_thread=ctypes.windll.kernel32.GetCurrentThreadId()
            hwnd=root.winfo_id()
            bounds=(root.winfo_rootx(),root.winfo_rooty(),
                    root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())
            helper = ROOT/"tools/capture_v120_native_menu.py"
            payload={"thread":main_thread,"bounds":bounds,"root":hwnd,
                     "image":str(screens/"04_native_menu_and_copied_status_1440x900.png")}
            process=subprocess.Popen([sys.executable,str(helper),json.dumps(payload,ensure_ascii=False)])
            tree.event_generate("<Button-3>",x=x+25,y=y+height//2,
                                rootx=tree.winfo_rootx()+x+25,rooty=tree.winfo_rooty()+y+height//2)
            assert process.wait(timeout=20)==0
            record["native_menu"]={"owner_present":True,"captured_by_helper_process":True,"method":"native workbench/menu windows combined at actual screen coordinates"}
            record["images"].append(str(screens/"04_native_menu_and_copied_status_1440x900.png"))
            assert len(tree.selection())==3
            for ext in ("csv","xlsx"):
                output=out/f"selected_rows.{ext}"
                with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=str(output)):
                    ui.menu.invoke(2);assert app.busy;wait()
                actual=(pd.read_csv if ext=="csv" else pd.read_excel)(output)
                pd.testing.assert_frame_equal(actual,data.iloc[[1,3,5]].reset_index(drop=True),check_dtype=False)
            record["export"]={"selected_positions":[1,3,5],"rows":3,"total":len(data),"csv_xlsx_exact":True}
            capture("05_selected_rows_exported_1440x900.png")
            for key in ("ibm_dark","warm_light","warm_dark","ibm_light"):
                app.set_theme(key);root.update()
                assert str(ui.menu.cget("background"))==app.colors["surface"]
            assert not errors,errors
            record["callback_errors"]=errors
            (out/"interaction-evidence.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
            print(json.dumps(record,ensure_ascii=False,indent=2))
        finally:
            app.close()

if __name__=="__main__":main()
