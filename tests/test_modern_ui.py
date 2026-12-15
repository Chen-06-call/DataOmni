"""现代化界面的真实 Tk 布局检查；不修改系统缩放与用户偏好。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
import unittest
from unittest.mock import patch

import pandas as pd
from PIL import Image
from src.ui.main_gui import DataOmniApp, ROOT
from src.ui.ui_theme import THEMES


class ModernUiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda kind, value, trace: self.errors.append(str(value))
        self.pref_patch = patch("src.ui.main_gui.load_theme", return_value="ibm_light")
        self.pref_patch.start()
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.state("normal")
        self.root.geometry("1280x840")
        self.root.update()

    def tearDown(self):
        self.app.close()
        self.pref_patch.stop()
        self.assertFalse(self.errors, self.errors)

    def assert_within(self, widget):
        self.assertTrue(widget.winfo_ismapped(), str(widget))
        x = widget.winfo_rootx() - self.root.winfo_rootx()
        y = widget.winfo_rooty() - self.root.winfo_rooty()
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x+widget.winfo_width(), self.root.winfo_width())
        self.assertLessEqual(y+widget.winfo_height(), self.root.winfo_height())

    def test_grid_resizes_without_growing_sidebar(self):
        widths = []
        for geometry in ("1040x700", "1440x900", "1920x1080"):
            self.root.state("normal")
            self.root.geometry(geometry)
            self.root.update()
            self.assertEqual(self.app.left_outer.winfo_width(), self.app.px(320))
            self.assertTrue(all(child.winfo_manager()=="grid" for child in self.root.winfo_children()))
            for widget in (self.app.left_notebook, self.app.tabs, self.app.data_tree):
                self.assert_within(widget)
            widths.append(self.app.data_tree.winfo_width()+self.app.shell_navigation.winfo_width())
        self.assertGreater(widths[-1]-widths[0], 800)  # account for responsive object rail as well as canvas

    def test_empty_state_and_content_column_stretch(self):
        self.assertTrue(self.app.data_tree.empty_state.winfo_ismapped())
        data = pd.DataFrame({"字段": ["甲", "乙"], "较长字段说明": ["一段较长的数据描述", "二"], "值": [1, 2]})
        self.app._loaded(data, "UI test")
        self.root.update()
        self.assertFalse(self.app.data_tree.empty_state.winfo_ismapped())
        for ident in self.app.data_tree["columns"]:
            self.assertTrue(self.app.data_tree.column(ident, "stretch"))
        first = self.app.data_tree.column("c0", "width")
        self.root.state("normal")
        self.root.geometry("1920x1080")
        self.root.update()
        self.assertGreater(self.app.data_tree.column("c0", "width"), first)
        width = sum(self.app.data_tree.column(c, "width") for c in self.app.data_tree["columns"])
        self.assertGreaterEqual(width, self.app.data_tree.winfo_width()-4)
        self.assertEqual(self.app.data_tree.item(self.app.data_tree.get_children()[1], "tags"), ("odd",))

    def test_tooltip_focus_lifecycle_and_icon_callbacks(self):
        self.assertEqual(set(self.app.toolbar_buttons), {"open", "convert", "table", "settings", "help", "report", "undo", "reset", "export"})
        for key, (button, label, _, _) in self.app.toolbar_buttons.items():
            self.assertTrue(button.cget("image"), key)
            self.assertTrue(button.cget("command"), key)
            self.assertTrue(label)
        tip = self.app.tooltips[0]
        tip.schedule()
        self.assertIsNotNone(tip.after_id)
        tip.hide()
        self.assertIsNone(tip.after_id)
        tip.show()
        self.root.update()
        self.assertTrue(tip.window.winfo_ismapped())
        tip.hide()
        self.assertIsNone(tip.window)

    def test_four_theme_zebra_and_toolbar_images(self):
        for key, colors in THEMES.items():
            self.app.set_theme(key)
            self.root.update()
            self.assertEqual(str(self.app.data_tree.tag_configure("odd", "background")), colors["surface"])
            self.assertEqual(str(self.app.data_tree.tag_configure("even", "background")), colors["canvas"])
            self.assertEqual(self.app.toolbar_images["open"].width(), 20)

    def test_dpi_125_150_minimum_model_bounds(self):
        records = []
        self.app.close()
        for scale in (1.25, 1.5):
            self.root = tk.Tk()
            self.app = DataOmniApp(self.root, ui_scale=scale)
            self.root.state("normal")
            self.root.geometry(f"{self.app.px(1040)}x{self.app.px(700)}")
            self.app.tabs.select(self.app.model_tab)
            self.root.update()
            font = tkfont.nametofont("TkDefaultFont", root=self.root)
            self.assertEqual(int(font.cget("size")), -self.app.px(14))
            self.assertEqual(self.app.left_outer.winfo_width(), self.app.px(320))
            panel = self.app.model_panel
            for name in ("task_combo", "algorithm_combo", "target_combo", "features", "start_button",
                         "export_metric_button", "export_prediction_button", "save_figures_button",
                         "format_combo", "note_text", "chart_frame", "figure_combo"):
                widget = getattr(panel, name)
                self.assert_within(widget)
                self.assertGreater(widget.winfo_height(), 10)
            records.append({"scale": scale, "actual": [self.root.winfo_width(), self.root.winfo_height()],
                            "left": self.app.left_outer.winfo_width(), "font": font.cget("size")})
            if scale != 1.5:
                self.app.close()
        out = ROOT / "草稿" / "modern-ui"
        out.mkdir(parents=True, exist_ok=True)
        (out / "dpi-layout.json").write_text(json.dumps(records, indent=2), encoding="utf-8")

    def test_resizing_live_chart_fills_result_area(self):
        self.app._loaded(pd.DataFrame({"x": [1, 2, 3], "y": [3, 4, 7]}), "UI test")
        self.app.kind_var.set("散点图")
        self.app.x_var.set("x")
        self.app.y_var.set("y")
        self.app.draw_chart()
        sizes = []
        for geometry in ("1040x700", "1920x1080"):
            self.root.state("normal")
            self.root.geometry(geometry)
            self.root.update()
            canvas = self.app.canvas.get_tk_widget()
            self.assert_within(canvas)
            self.assertGreaterEqual(canvas.winfo_width(), self.app.chart_tab.winfo_width()-8)
            sizes.append(canvas.winfo_width()+self.app.shell_navigation.winfo_width())
        self.assertGreater(sizes[-1]-sizes[0], 800)  # canvas plus object rail receives the full width increase

    def test_multi_resolution_icon_and_build_resources(self):
        with Image.open(ROOT / "assets" / "DataOmni.ico") as image:
            self.assertEqual(image.format, "ICO")
            self.assertTrue({(16, 16), (32, 32), (48, 48), (256, 256)} <= image.ico.sizes())
        build = (ROOT / "build.py").read_text(encoding="utf-8")
        self.assertIn('"--icon", ROOT / "assets" / "DataOmni.ico"', build)
        self.assertIn("asset_data_arguments()", build)
        self.assertNotIn("stardict.db", build)


if __name__ == "__main__":
    unittest.main(verbosity=2)
