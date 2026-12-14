"""Capture actual Tk header rename/restore states with an isolated preference file."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import gc
import json
import tempfile
import time
import tkinter as tk
from unittest.mock import patch
from PIL import ImageGrab
import pandas as pd
from src.ui.main_gui import DataOmniApp


def main():
    out = ROOT / "草稿" / "release-1.9.1"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp, patch("src.ui.ui_theme.preference_path", return_value=Path(temp)/"preferences.json"):
        root = tk.Tk(); app = DataOmniApp(root, ui_scale=1)
        root.state("normal"); root.geometry("1440x900+20+20")
        errors = []; root.report_callback_exception = lambda *args: errors.append(str(args))
        data = pd.DataFrame({"age": [22, 28, 35, 42, 49, 56],
                             "income": [4500, 6800, 8200, 11000, 12500, 15000],
                             "category": ["A", "B", "A", "B", "A", "B"]})
        captures = []
        def wait():
            deadline = time.monotonic()+30
            while app.busy:
                root.update(); time.sleep(.01); assert time.monotonic() < deadline
            root.update()
        def capture(name):
            root.update(); time.sleep(.25); root.update()
            image = ImageGrab.grab(window=root.winfo_id())
            assert image.size == (1440,900), image.size
            image.save(out/name); captures.append(name)
        try:
            app._loaded(data, "客户样例.csv"); root.update()
            app.left_notebook.select(app.viz_tab)
            app.kind_var.set("散点图"); app.x_var.set("age"); app.y_var.set("income")
            app.status_var.set("1.9.1 · 表头支持手动改名与恢复原文")
            capture("01_header_buttons_1440x900.png")
            app.custom_header_button.invoke(); root.update()
            panel = app.header_window.winfo_children()[0]
            entry = next(w for w in panel.winfo_children() if w.winfo_class() == "TEntry")
            entry.delete(0,"end"); entry.insert(0,"年龄")
            next(w for w in panel.winfo_children() if w.winfo_class() == "TButton").invoke(); wait()
            assert app.x_var.get() == "年龄"
            assert "年龄" in app.model_panel.features.names
            capture("02_custom_headers_1440x900.png")
            app.restore_header_button.invoke(); wait()
            assert app.session.current.equals(data)
            assert app.x_var.get() == "age"
            capture("03_restored_headers_1440x900.png")
            assert not errors, errors
            (out/"screenshots.json").write_text(json.dumps({"screenshots":captures,"callback_errors":errors,
                "custom_column_and_selectors_synced":True,"restored_dataframe_matches_source":True,
                "header_button_columns":[app.custom_header_button.grid_info()["column"],app.restore_header_button.grid_info()["column"]]},ensure_ascii=False,indent=2),encoding="utf-8")
        finally:
            app.close(force=True); gc.collect()
    print(out)


if __name__ == "__main__": main()
