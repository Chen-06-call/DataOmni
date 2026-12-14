"""真实 Tk 0.3.0 截图与布局证据；Iris 公开数据，不写用户主题配置。"""
from pathlib import Path
import json
import sys
import time
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import tkinter as tk
from PIL import ImageGrab
from sklearn.datasets import load_iris
from src.ui.main_gui import DataOmniApp


def main():
    out = ROOT / "草稿" / "release-0.3.0" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *args: errors.append(str(args))
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    data = load_iris(as_frame=True).frame.rename(columns={"sepal length (cm)": "length", "sepal width (cm)": "width",
                                                        "petal length (cm)": "height", "petal width (cm)": "size", "target": "category"})
    data["category"] = data.category.map({0: "山鸢尾", 1: "变色鸢尾", 2: "维吉尼亚鸢尾"})
    shots = []
    def capture(name):
        for _ in range(4): root.update(); time.sleep(.1)
        image = ImageGrab.grab(window=root.winfo_id())
        assert image.size == (1440, 900), image.size
        image.save(out/name); shots.append(str(out/name))
    def assert_inside(widget):
        assert widget.winfo_rootx()+widget.winfo_width() <= root.winfo_rootx()+root.winfo_width(), str(widget)
        assert widget.winfo_rooty()+widget.winfo_height() <= root.winfo_rooty()+root.winfo_height(), str(widget)
    try:
        root.geometry("1440x900+15+15")
        app._loaded(data, "公开 Iris 字段交互演示")
        app._change_headers(lambda: app.session.rename_headers({"age": "年龄", "income": "收入", "population": "人口", "category": "种类"}))
        root.update()
        capture("01_preview_headers_1440x900.png")
        assert all(str(app.data_tree.column(f"c{i}", "anchor")) == "e" for i in range(4))
        assert str(app.data_tree.column("c4", "anchor")) == "w"
        app.tabs.select(app.model_tab)
        app.model_panel.target_var.set(data.columns[-1] if data.columns[-1] in app.session.current else app.session.current.columns[-1])
        app.model_panel._select_all(); root.update()
        capture("02_model_checkboxes_1440x900.png")
        assert app.model_panel.features.buttons[-1].instate(["disabled"])
        app.tabs.select(app.preview_tab); app.left_notebook.select(app.viz_tab)
        app.kind_var.set("饼图"); root.update()
        app.x_combo.open(); root.update()
        capture("03_disabled_fields_1440x900.png")
        # 独立字段弹出列表有自己的 HWND，窗口截图不会把它合成进主窗口。
        # 额外保存该真实窗口，明确展示逐字段置灰，避免伪造主窗口截图。
        ImageGrab.grab(window=app.x_combo.popup.winfo_id()).save(out/"03_disabled_field_popup.png")
        app.x_combo.close()
        columns = list(app.session.current.columns)
        for name, filename in (("相关性热力图", "04_heatmap_1440x900.png"),
                               ("散点矩阵图", "05_pairplot_1440x900.png"),
                               ("树状图", "06_treemap_1440x900.png"),
                               ("雷达图", "07_radar_1440x900.png")):
            app.kind_var.set(name)
            app.hue_var.set(columns[-1] if name in {"雷达图", "散点矩阵图"} else "")
            if name == "树状图":
                app.x_var.set(columns[-1]); app.y_var.set(columns[0]); app.aggregation_var.set("sum")
            app.chart_palette_var.set("Set2" if name == "树状图" else "Blues")
            app.draw_chart(); root.update()
            capture(filename)
            assert app.figure is not None
        for geometry in ("1040x700", "1120x760", "1440x900", "1920x1080"):
            app.tabs.select(app.preview_tab); app.preview_tabs.select(app.preview_data_tab)
            root.geometry(geometry); root.update()
            for widget in (app.left_notebook, app.tabs, app.data_tree): assert_inside(widget)
            if geometry == "1040x700":
                for widget in (app.custom_header_button, app.restore_header_button, app.report_button):
                    assert_inside(widget)
            root.geometry("1440x900"); root.update()
        assert not errors, errors
        (out.parent/"screenshots.json").write_text(json.dumps({"images": shots, "source": "sklearn Iris, labels mapped for display", "callback_errors": errors,
                                                            "numeric_right_text_left": True, "checkbox_target_disabled": True,
                                                            "width_checks": [1040,1120,1440,1920]}, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        app.close()


if __name__ == "__main__": main()
