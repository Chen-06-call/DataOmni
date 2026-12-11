"""源码和冻结 EXE 共用的离线验收入口；输出仅写到调用方指定目录。"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import traceback


def run(report: Path) -> int:
    report = report.resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    result = {"status": "failed", "frozen": bool(getattr(sys, "frozen", False)), "checks": []}
    root = app = None
    try:
        import tkinter as tk
        import pandas as pd
        from main_gui import DataOmniApp, ROOT
        from file_converter import read_file, read_text, export_data
        from chart_generator import generate_chart, save_chart
        import data_cleaner as cleaner
        from model_trainer import train_regression, train_classification, train_clustering, export_metrics, export_predictions
        from optimization_support import export_operation_log
        from ui_theme import THEMES, save_theme, load_theme
        from version import __version__

        result["version"] = __version__
        data = read_file(ROOT / "examples" / "iris.csv")
        assert len(data) == 150 and len(data.columns) == 5
        out = report.parent
        export_data(data, out / "data.xlsx")
        assert read_file(out / "data.xlsx").shape == data.shape
        export_data(data, out / "data.csv")
        source = out / "data.txt"
        data.to_csv(source, sep=";", index=False, encoding="gbk")
        assert read_text(source).shape == data.shape
        result["checks"].append("bundled sample / CSV / Excel / GBK TXT")

        root = tk.Tk()
        app = DataOmniApp(root)
        root.update()
        app._loaded(data, "frozen smoke")
        app.session.commit(cleaner.remove_duplicates(data), "smoke deduplicate", operation_type="重复值去重")
        app.refresh()
        assert app.quality_compare_tree.get_children()
        export_operation_log(app.session.operation_records, out / "operations.csv")
        app.session.undo()
        app.refresh()
        for key in THEMES:
            app.set_theme(key)
            root.update()
        prefs = out / "theme" / "preferences.json"
        save_theme("ibm_dark", prefs)
        assert load_theme(prefs) == "ibm_dark"
        app.set_theme("ibm_light")
        result["checks"].append("Tk / four themes / preview / clean / undo / quality / log")

        x, y = list(data.columns)[:2]
        for kind in ("饼图", "柱状图", "直方图", "箱线图", "散点图"):
            app.kind_var.set(kind)
            app.x_var.set(x)
            app.y_var.set(y)
            app.draw_chart()
            root.update()
            assert app.figure is not None
            save_chart(app.figure, out / f"{kind}.png")
        result["checks"].append("five charts / TkAgg / PNG")

        features = list(data.columns[:-1])
        target = data.columns[-1]
        models = [train_regression(data, y, [x], algorithm) for algorithm in ("线性回归", "随机森林回归")]
        models.extend(train_classification(data, target, features, algorithm) for algorithm in ("逻辑回归", "随机森林分类"))
        models.append(train_clustering(data, features, 3))
        for i, model in enumerate(models):
            export_metrics(model, out / f"metrics-{i}.csv")
            export_predictions(model, out / f"predictions-{i}.xlsx")
            assert model.figures
        result["checks"].append("five algorithms / metrics / predictions / XLSX")
        app.open_txt()
        app.txt_window.win.destroy()
        app.txt_window = None
        for geometry in ("1440x900", "1120x760", "1040x700"):
            root.geometry(geometry)
            root.update()
        # 留出一次真实事件循环，确认窗口能够正常启动和关闭。
        root.after(100, root.quit)
        root.mainloop()
        result["status"] = "ok"
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        if app is not None:
            app.close()
        elif root is not None:
            root.destroy()
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if result["status"] == "ok" else 1
