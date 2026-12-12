"""真实 0.4.0 Tk 截图；更新使用本地模拟 HTTP 响应，不访问远端。"""
from pathlib import Path
import sys
import json
import time
from unittest.mock import patch, Mock
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import tkinter as tk
from PIL import ImageGrab
from sklearn.datasets import load_iris, load_diabetes
from src.ui.main_gui import DataOmniApp
from build import manifest


def main():
    out = ROOT/"草稿/release-0.4.0/screenshots"; out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk(); errors = []; images = []
    root.report_callback_exception = lambda *args: errors.append(str(args))
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    def wait(predicate):
        deadline = time.monotonic()+45
        while predicate():
            root.update(); time.sleep(.01); assert time.monotonic()<deadline
        root.update()
    def capture(name):
        for _ in range(4): root.update(); time.sleep(.1)
        image = ImageGrab.grab(window=root.winfo_id()); assert image.size == (1440,900), image.size
        image.save(out/name); images.append(str(out/name))
    def inside(widget):
        assert widget.winfo_ismapped(), str(widget)
        assert widget.winfo_rootx() >= root.winfo_rootx(), str(widget)
        assert widget.winfo_rootx()+widget.winfo_width() <= root.winfo_rootx()+root.winfo_width(), str(widget)
        assert widget.winfo_rooty()+widget.winfo_height() <= root.winfo_rooty()+root.winfo_height(), str(widget)
    try:
        root.geometry("1440x900+15+15")
        app.open_settings()
        response = Mock(); response.__enter__ = Mock(return_value=response); response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(manifest(),ensure_ascii=False).encode()
        with patch("src.core.updater.urlopen", return_value=response):
            app.settings_frame.check_button.invoke(); wait(lambda: app.settings_frame.checking)
        assert app.settings_frame.update_message.get() == "当前已是最新版本 (v0.4.0)"
        capture("01_update_latest_1440x900.png")
        app.settings_frame.back()
        panel = app.model_panel
        data = load_iris(as_frame=True).frame.rename(columns={"sepal length (cm)": "萼片长度", "sepal width (cm)": "萼片宽度",
                                                            "petal length (cm)": "花瓣长度", "petal width (cm)": "花瓣宽度", "target": "品种"})
        app._loaded(data,"公开 Iris 多模型分类")
        app.tabs.select(app.model_tab); panel.target_var.set("品种"); panel._select_all()
        panel.mode_var.set("多模型对比"); root.update()
        panel.start_button.invoke(); wait(lambda: app.busy)
        assert len(panel.result.models)==2
        capture("02_comparison_classification_1440x900.png")
        for geometry in ("1040x700", "1120x760", "1440x900", "1920x1080"):
            root.geometry(geometry); root.update()
            for _ in range(3): root.update(); time.sleep(.1)
            for widget in (panel.mode_combo,panel.algorithm_checks,panel.features,panel.start_button,panel.result_canvas): inside(widget)
            assert panel.features.winfo_height()>=50, (geometry,panel.features.winfo_height())
            assert panel.chart_frame.winfo_height()>=100, (geometry,panel.chart_frame.winfo_height())
            if geometry == "1040x700":
                ImageGrab.grab(window=root.winfo_id()).save(out/"05_comparison_minimum_1040x700.png")
                panel.result_canvas.yview_moveto(1)
                for _ in range(3): root.update(); time.sleep(.1)
                ImageGrab.grab(window=root.winfo_id()).save(out/"06_comparison_minimum_chart_1040x700.png")
                panel.result_canvas.yview_moveto(0)
        root.geometry("1440x900"); root.update()
        app.set_theme("ibm_dark"); root.update(); capture("03_comparison_dark_1440x900.png")
        app.set_theme("ibm_light")
        data = load_diabetes(as_frame=True).frame.rename(columns={"target":"疾病进展"})
        app._loaded(data,"公开 Diabetes 多模型回归")
        panel.task_var.set("回归"); panel.target_var.set("疾病进展"); panel._select_all(); panel.mode_var.set("多模型对比")
        app.tabs.select(app.model_tab); panel.start(); wait(lambda: app.busy)
        capture("04_comparison_regression_1440x900.png")
        assert not errors, errors
        (out.parent/"screenshots.json").write_text(json.dumps({"images":images,"update_source":"local manifest mocked HTTP response; real status parser and UI callbacks",
                                                            "datasets":["sklearn Iris","sklearn Diabetes"],"callback_errors":errors,
                                                            "comparison_mode_widths":[1040,1120,1440,1920]},ensure_ascii=False,indent=2),encoding="utf-8")
    finally: app.close()


if __name__ == "__main__": main()
