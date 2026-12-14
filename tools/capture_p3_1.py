"""P3-1 公开 Iris 的真实 Tk 截图，颜色设置窗口按实际坐标叠放。"""
from pathlib import Path
import json
import sys
import time
import tkinter as tk
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ui.main_gui import DataOmniApp
from PIL import ImageGrab
from sklearn.datasets import load_iris


def capture(scene):
    data = load_iris(as_frame=True)
    frame = data.frame.rename(columns={"target": "species"})
    frame["species"] = frame["species"].map(dict(enumerate(data.target_names)))
    original = frame.copy(deep=True)
    root = tk.Tk()
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    def fail(exc):
        raise exc
    app.error = fail
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(str(value))
    dialog = None
    try:
        root.geometry("1440x900+20+20")
        app._loaded(frame, "Iris · Scikit-learn 本地公开示例")
        app._change_headers(lambda: app.session.rename_headers({"age": "年龄", "income": "收入", "population": "人口", "category": "种类"}))
        renamed = list(app.session.current.columns)
        category = renamed[-1]
        assert frame.equals(original)
        if scene == "headers":
            app.preview_tabs.select(app.preview_data_tab)
        else:
            app.left_notebook.select(app.viz_tab)
            app.kind_var.set("小提琴图" if scene == "violin" else "气泡图")
            app.x_var.set(category if scene == "violin" else renamed[0])
            app.y_var.set(renamed[2])
            app.size_var.set(renamed[3])
            app.hue_var.set(category)
            app.custom_colors_var.set("#0f62fe,#ff832b,#24a148")
            app.chart_title_var.set("各品种花瓣长度分布" if scene == "violin" else "鸢尾花 · 长度、宽度与品种")
            app.draw_chart()
        for _ in range(6):
            root.update()
            time.sleep(.1)
        if scene == "colors":
            app.open_chart_colors()
            dialog = app.chart_colors_dialog
            dialog.single.set("#d75243")
            dialog.use_single.set(True)
            root.update()
        image = ImageGrab.grab(window=root.winfo_id())
        composition = False
        if dialog:
            dialog_image = ImageGrab.grab(window=dialog.win.winfo_id())
            x = dialog.win.winfo_rootx()-root.winfo_rootx()
            y = dialog.win.winfo_rooty()-root.winfo_rooty()
            image.paste(dialog_image, (x, y))
            composition = True
        assert image.size == (1440, 900)
        assert not errors, errors
        output = ROOT / "草稿" / "screenshots" / f"p3_1_{scene}_1440x900.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        image.save(output)
        evidence = {"scene": scene, "size": image.size, "headers": list(app.session.current.columns),
                    "source": "Scikit-learn bundled public Iris, 150 rows",
                    "actual_window_composition": composition, "errors": errors}
        output.with_suffix(".json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        print(output, flush=True)
    finally:
        app.close()


if __name__ == "__main__":
    for scene in ("headers", "bubble", "colors", "violin"):
        capture(scene)
