"""保存真实 Tk 窗口并记录布局边界；缩放为布局模拟，不修改系统显示设置。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ui.main_gui import DataOmniApp
import tkinter as tk
from PIL import ImageGrab


def inspect(scale, geometry, output, *, maximize=False, theme="ibm_light", scene="chart"):
    root = tk.Tk()
    app = DataOmniApp(root, ui_scale=scale)
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(str(value))
    # 截图验收遇到业务/界面错误直接失败，不让模态消息框阻塞自动流程。
    def fail(exc):
        raise exc
    app.error = fail
    try:
        app.set_theme(theme)
        root.geometry(geometry)
        if maximize:
            root.state("zoomed")
        app.load_sample()
        deadline = time.monotonic() + 30
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(.01)
        assert app.session.current is not None
        app.left_notebook.select(app.viz_tab)
        columns = list(app.session.current.columns)
        app.kind_var.set("散点图")
        app.x_var.set(columns[0])
        app.y_var.set(columns[2])
        app.chart_title_var.set("鸢尾花 · 萼片与花瓣的关系")
        app.draw_chart()
        for _ in range(5):
            root.update()
            time.sleep(.12)
        app.canvas.draw()
        if scene == "table":
            app.preview_tabs.select(app.schema_tab)
        elif scene == "model":
            app.tabs.select(app.model_tab)
            app.model_panel._select_all()
            app.model_panel.start()
            while app.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(.01)
        root.update()
        image = ImageGrab.grab(window=root.winfo_id())
        output.parent.mkdir(parents=True, exist_ok=True)
        image.save(output)
        def bounds(widget):
            return dict(x=widget.winfo_rootx()-root.winfo_rootx(), y=widget.winfo_rooty()-root.winfo_rooty(),
                        width=widget.winfo_width(), height=widget.winfo_height())
        result = dict(scale=scale, simulated_scale=scale, requested=geometry, maximized=maximize, scene=scene,
                      state=root.state(), actual=[root.winfo_width(), root.winfo_height()],
                      left=bounds(app.left_outer), right=bounds(app.right), canvas=bounds(app.canvas.get_tk_widget()),
                      root_manager=[child.winfo_manager() for child in root.winfo_children()], errors=errors)
        assert not errors, errors
        if scene == "chart":
            assert result["canvas"]["width"] > app.px(450)
            assert result["canvas"]["height"] > app.px(220)
        assert abs(result["left"]["width"] - app.px(344)) < 3
        assert result["right"]["x"]+result["right"]["width"] <= root.winfo_width()
        output.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
    finally:
        app.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=float, default=1)
    parser.add_argument("--geometry", default="1440x900+0+0")
    parser.add_argument("--maximize", action="store_true")
    parser.add_argument("--theme", default="ibm_light")
    parser.add_argument("--scene", choices=["chart", "table", "model"], default="chart")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.scale, args.geometry, args.output, maximize=args.maximize, theme=args.theme, scene=args.scene), ensure_ascii=False))
