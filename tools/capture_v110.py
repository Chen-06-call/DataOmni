"""1.1.0 真实 Tk 截图与 60000 行性能采样；仅在草稿保存示例数据/临时配置。"""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import gc
import json
import tempfile
import time
from unittest.mock import patch
import tkinter as tk
import numpy as np
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp

def main():
    out = ROOT/"草稿"/"release-1.1.0"
    screens = out/"screenshots"
    screens.mkdir(parents=True, exist_ok=True)
    record = {"data_source": "人工构造的教学数据，不是真实客户记录", "performance": {}, "screenshots": []}
    with tempfile.TemporaryDirectory(dir=out) as temp, patch("src.ui.ui_theme.preference_path", return_value=Path(temp)/"preferences.json"):
        root = tk.Tk()
        app = DataOmniApp(root, ui_scale=1)
        errors=[]
        root.report_callback_exception=lambda *args: errors.append(str(args))
        def wait():
            deadline=time.monotonic()+60
            while app.busy:
                root.update()
                assert time.monotonic()<deadline
                time.sleep(.005)
            root.update()
        def capture(name):
            for _ in range(3):
                root.update()
                time.sleep(.08)
            image=ImageGrab.grab(window=root.winfo_id())
            if root.state()=="normal": assert image.size==(1440,900),image.size
            image.save(screens/name)
            record["screenshots"].append(str(screens/name))
        try:
            root.update()
            record["startup_state"]=root.state()
            assert root.state()=="zoomed"
            capture("01_default_maximized.png")
            root.state("normal")
            root.geometry("1440x900+20+20")
            root.update()
            data=pd.DataFrame({"编号":[101,102,103,104], "客户":["客户甲","客户乙","客户丙","客户丁"],
                               "兴趣标签":["['阅读', '旅行']","['运动', '音乐', '摄影']","['阅读']","['咖啡', '旅行']"],
                               "消费金额":[128.5,399.0,256.0,99.9]})
            app._loaded(data,"多值字段拆分教学样例.csv")
            app.left_notebook.select(app.clean_tab)
            # 清洗页内容局部滚动到新增按钮，工作台数据保留。
            capture("02_multivalue_before_1440x900.png")
            app.multivalue_button.invoke()
            app.split_column_var.set("兴趣标签")
            root.update()
            ImageGrab.grab(window=app.split_window.winfo_id()).save(screens/"03_multivalue_configuration.png")
            app.split_confirm_button.invoke()
            wait()
            assert len(app.session.current)==8
            app.preview_range_var.set("前50行")
            capture("04_multivalue_after_1440x900.png")
            record["split"]={"before":len(data),"after":len(app.session.current),"operation":app.session.operation_records[-1]}
            app.preview_range_var.set("自定义")
            app.preview_custom_var.set("6")
            capture("05_custom_preview_1440x900.png")
            app._focus_search()
            app.search_var.set("旅行")
            app.search_button.invoke()
            wait()
            capture("06_ctrl_f_highlight_1440x900.png")
            assert len(app._search_positions)==2
            record["search"]={"matches":len(app._search_positions),"selection":list(app.data_tree.selection())}
            app.tabs.select(app.optimization_tab)
            root.update()
            wait()
            capture("07_lazy_optimization_1440x900.png")
            large=pd.DataFrame({"age":np.arange(60000)%60+18,"income":np.arange(60000)*1.2,
                                "category":np.where(np.arange(60000)%2,"A","B"),
                                "notes":["教学大表记录"]*59999+["唯一定位目标"]})
            path=out/"performance_60000.csv"
            large.to_csv(path,index=False,encoding="utf-8-sig")
            beats=[]
            timer=[None]
            def beat():
                beats.append(time.monotonic())
                timer[0]=root.after(10,beat)
            def measure(name, action):
                beats.clear()
                started=time.monotonic()
                timer[0]=root.after(10,beat)
                action()
                wait()
                root.after_cancel(timer[0])
                elapsed=time.monotonic()-started
                intervals=np.diff([started,*beats,time.monotonic()])
                record["performance"][name]={"elapsed_seconds":round(elapsed,3),"heartbeat_count":len(beats),
                    "max_heartbeat_gap_seconds":round(float(max(intervals)),3)}
            app.preview_range_var.set("前10行")
            measure("import_60000",lambda:app.load_path(path))
            assert len(app.session.current)==60000
            measure("custom_headers", lambda: app._change_headers(lambda: app.session.rename_headers({"age": "年龄"})))
            assert "年龄" in app.session.current
            measure("restore_headers",app.restore_headers)
            app.preview_range_var.set("全部")
            assert len(app.data_tree.get_children())==1000
            capture("08_large_preview_capped_1440x900.png")
            app.search_var.set("唯一定位目标")
            measure("search_all_60000",app.search_global)
            assert app._search_positions.tolist()==[59999]
            capture("09_search_row_60000_1440x900.png")
            record["large_data"]={"rows":len(large),"csv_bytes":path.stat().st_size,"preview_cap":1000,
                                   "beyond_preview_match":60000}
            for geometry in ("1040x700","1440x900"):
                root.geometry(geometry);root.update()
                for widget in (app.search_entry,app.search_button,app.header_actions,app.data_tree):
                    assert widget.winfo_rootx()+widget.winfo_width()<=root.winfo_rootx()+root.winfo_width()
            record["callback_errors"]=errors
            assert not errors, errors
            (out/"ui-performance-evidence.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
            print(json.dumps(record,ensure_ascii=False,indent=2))
        finally:
            app.close()
            gc.collect()

if __name__=="__main__": main()
