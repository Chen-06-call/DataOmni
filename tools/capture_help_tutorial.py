"""记录真实 1440×900 教程和引导工作台，不写真实用户配置。"""
from pathlib import Path
import json
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ui.main_gui import DataOmniApp
import tkinter as tk
from PIL import ImageGrab


def main():
    out = ROOT / "草稿" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(str(value))
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    def fail(exc):
        raise exc
    app.error = fail
    try:
        root.geometry("1440x900+20+20")
        app.toolbar_buttons["help"][0].invoke()
        def capture(name):
            for _ in range(4):
                root.update()
                time.sleep(.12)
            image = ImageGrab.grab(window=root.winfo_id())
            assert image.size == (1440, 900), image.size
            image.save(out / name)
        capture("help_tutorial_1440x900.png")
        # 在指定截图尺寸下，五步骤和 FAQ 都应完整显示，不依赖滚动寻找。
        page = app.help_frame
        assert page.canvas.bbox("all")[3] <= page.canvas.winfo_height(), (page.canvas.bbox("all"), page.canvas.winfo_height())
        for key in ("ibm_dark", "warm_light", "warm_dark"):
            app.set_theme(key)
            capture(f"help_tutorial_{key}_1440x900.png")
        app.set_theme("ibm_light")
        page.demo_button.invoke()
        deadline = time.monotonic()+20
        while app.busy:
            root.update()
            assert time.monotonic() < deadline
            time.sleep(.01)
        capture("help_guided_workbench_1440x900.png")
        assert app.session.current.shape == (150, 5)
        app.draw_chart()
        root.update()
        frame, figure, canvas = app.session.current, app.figure, app.canvas
        app.open_help()
        root.update()
        page.back_button.invoke()
        root.update()
        assert app.session.current is frame and app.figure is figure and app.canvas is canvas
        assert not errors
        record = {"size": [1440, 900], "view": "help", "no_popup": True,
                  "all_steps_visible": True, "four_themes": True, "sample_shape": [150, 5],
                  "example_drawable": True, "data_figure_canvas_retained": True, "callback_errors": errors}
        target = ROOT / "草稿" / "help-tutorial" / "screenshots.json"
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(record, ensure_ascii=False))
    finally:
        app.close()


if __name__ == "__main__":
    main()
