"""在 1440×900 真实窗口记录工作台与设置全视图；不写用户主题配置。"""
from pathlib import Path
import json
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ui.main_gui import DataOmniApp
from PIL import ImageGrab
import tkinter as tk


def main():
    root = tk.Tk()
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(str(value))
    def fail(exc):
        raise exc
    app.error = fail
    try:
        root.geometry("1440x900+20+20")
        app.load_sample()
        deadline = time.monotonic()+20
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(.01)
        assert app.session.current is not None
        app.left_notebook.select(app.viz_tab)
        columns = list(app.session.current.columns)
        app.kind_var.set("气泡图")
        app.x_var.set(columns[0])
        app.y_var.set(columns[2])
        app.size_var.set(columns[3])
        app.hue_var.set(columns[4])
        app.custom_colors_var.set("#0f62fe,#ff832b,#24a148")
        app.chart_title_var.set("鸢尾花 · 萼片、花瓣与品种")
        app.draw_chart()
        root.update()
        figure, canvas, data = app.figure, app.canvas, app.session.current
        output = ROOT / "草稿" / "screenshots"
        output.mkdir(parents=True, exist_ok=True)
        for view in ("workbench", "settings"):
            if view == "settings":
                app.toolbar_buttons["settings"][0].invoke()
            for _ in range(4):
                root.update()
                time.sleep(.12)
            image = ImageGrab.grab(window=root.winfo_id())
            assert image.size == (1440, 900)
            image.save(output / f"refactor_{view}_1440x900.png")
        app.settings_frame.selected.set("ibm_dark")
        app.settings_frame.preview()
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(output / "refactor_settings_dark_1440x900.png")
        app.settings_frame.back_button.invoke()
        root.update()
        assert app.figure is figure and app.canvas is canvas and app.session.current is data
        assert app.theme_key == "ibm_light" and not errors
        evidence = {"size": [1440, 900], "settings_is_toplevel": False, "view": app.current_view,
                    "data_retained": True, "figure_retained": True, "canvas_retained": True,
                    "theme_rollback": True, "errors": errors}
        target = ROOT / "草稿" / "structure-settings" / "screenshots.json"
        target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(evidence, ensure_ascii=False))
    finally:
        app.close()


if __name__ == "__main__":
    main()
