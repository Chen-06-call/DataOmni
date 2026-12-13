"""教程全视图、示例加载、状态保留、四主题与中文提示的真实 Tk 回归。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gc
import tempfile
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import pandas as pd

from src.core.file_converter import read_file
from src.core.model_trainer import train_regression
from src.paths import PROJECT_ROOT, EXAMPLES_DIR
from src.ui.help_frame import HelpFrame, STEPS
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


class HelpViewTests(unittest.TestCase):
    def setUp(self):
        out = PROJECT_ROOT / "草稿" / "help-tutorial" / "tests"
        out.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=out)
        self.preference = Path(self.temp.name) / "preferences.json"
        self.path_patch = patch("src.ui.ui_theme.preference_path", return_value=self.preference)
        self.path_patch.start()
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda kind, value, trace: self.errors.append(str(value))
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.update()

    def tearDown(self):
        self.app.close()
        gc.collect()
        self.path_patch.stop()
        self.temp.cleanup()
        self.assertFalse(self.errors, self.errors)

    def wait_job(self):
        deadline = time.monotonic()+15
        while self.app.busy:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        self.root.update()

    def make_chart(self):
        data = pd.DataFrame({"x": [1., 2., 3., 4., 5., 6., 7., 8.],
                             "y": [3., 4., 8., 7., 8., 10., 9., 12.]})
        self.app._loaded(data, "help test")
        self.app.kind_var.set("散点图")
        self.app.x_var.set("x")
        self.app.y_var.set("y")
        self.app.draw_chart()
        self.root.update()
        return data

    def test_entry_stacked_frame_and_no_popup(self):
        self.app.toolbar_buttons["help"][0].invoke()
        self.root.update()
        self.assertIsInstance(self.app.help_frame, HelpFrame)
        self.assertEqual(self.app.current_view, "help")
        self.assertEqual(self.root.winfo_children()[-1], self.app.help_frame)
        self.assertFalse(any(isinstance(w, tk.Toplevel) for w in self.root.winfo_children()))
        self.assertEqual(len(STEPS), 5)
        self.assertEqual(len(self.app.help_frame.illustrations), 5)
        self.assertTrue(all(canvas.find_all() for canvas in self.app.help_frame.illustrations))
        self.app.help_frame.back_button.invoke()
        self.root.update()
        self.assertEqual(self.app.current_view, "workbench")

    def test_return_keeps_data_chart_model_selection_undo_and_log(self):
        data = self.make_chart()
        self.app.model_panel._show_result(train_regression(data, "y", ["x"], "线性回归"))
        self.app.session.commit(data.copy(), "test snapshot")
        frame, original, previous = self.app.session.current, self.app.session.original, self.app.session.previous
        history, logs = list(self.app.session.history), list(self.app.session.operation_records)
        figure, canvas, result = self.app.figure, self.app.canvas, self.app.model_panel.result
        left, right, preview = self.app.left_notebook.select(), self.app.tabs.select(), self.app.preview_tabs.select()
        fields = self.app.fields.curselection()
        for _ in range(3):
            self.app.open_help()
            self.root.update()
            self.app.help_frame.back_button.invoke()
            self.root.update()
        self.assertIs(self.app.session.current, frame)
        self.assertIs(self.app.session.original, original)
        self.assertIs(self.app.session.previous, previous)
        self.assertEqual(self.app.session.history, history)
        self.assertEqual(self.app.session.operation_records, logs)
        self.assertIs(self.app.figure, figure)
        self.assertIs(self.app.canvas, canvas)
        self.assertIs(self.app.model_panel.result, result)
        self.assertEqual((self.app.left_notebook.select(), self.app.tabs.select(), self.app.preview_tabs.select()), (left, right, preview))
        self.assertEqual(self.app.fields.curselection(), fields)

    def test_new_session_demo_uses_async_sample_and_shows_persistent_guidance(self):
        self.app.open_help()
        self.app.help_frame.demo_button.invoke()
        self.assertEqual(self.app.current_view, "workbench")
        self.assertTrue(self.app.busy)
        self.assertTrue(self.app.help_frame.demo_button.instate(["disabled"]))
        self.wait_job()
        pd.testing.assert_frame_equal(self.app.session.current, read_file(EXAMPLES_DIR / "iris.csv"))
        self.assertEqual(self.app.left_notebook.select(), str(self.app.viz_tab))
        self.assertEqual(self.app.kind_var.get(), "小提琴图")
        self.assertIn("生成图表", self.app.guide_var.get())
        self.assertTrue(self.app.guide_banner.winfo_ismapped())
        self.assertFalse(self.app.help_frame.demo_button.instate(["disabled"]))
        # 真正生成一次教程配置的图，而不只检查提示文字。
        self.app.draw_chart()
        self.root.update()
        self.assertIsNotNone(self.app.figure)
        self.app.end_tutorial()
        self.root.update()
        self.assertFalse(self.app.guide_banner.winfo_ismapped())
        self.assertIsNotNone(self.app.session.current)

    def test_existing_data_confirm_inline_and_keep_unchanged(self):
        self.make_chart()
        frame, figure = self.app.session.current, self.app.figure
        self.app.open_help()
        self.app.help_frame.demo_button.invoke()
        self.root.update()
        self.assertTrue(self.app.help_frame.confirm_row.winfo_ismapped())
        self.assertTrue(self.app.help_frame.confirming)
        self.assertIn("替换", self.app.help_frame.message.get())
        self.assertIs(self.app.session.current, frame)
        self.assertIs(self.app.figure, figure)
        self.assertFalse(any(isinstance(w, tk.Toplevel) for w in self.root.winfo_children()))
        self.app.help_frame.keep_button.invoke()
        self.assertFalse(self.app.help_frame.confirming)
        self.app.help_frame.demo_button.invoke()
        self.app.help_frame.confirm_button.invoke()
        self.wait_job()
        self.assertEqual(self.app.session.current.shape, (150, 5))

    def test_demo_error_restores_controls_without_replacing_data(self):
        self.make_chart()
        frame, figure = self.app.session.current, self.app.figure
        self.app.open_help()
        with patch("src.ui.main_gui.read_file", side_effect=OSError("示例读取失败")), \
             patch("src.ui.main_gui.messagebox.showerror") as error:
            self.app.help_frame.start_demo(confirmed=True)
            self.wait_job()
            error.assert_called_once()
        self.assertIs(self.app.session.current, frame)
        self.assertIs(self.app.figure, figure)
        self.assertIn("示例读取失败", self.app.status_var.get())
        self.assertFalse(self.app.help_frame.demo_button.instate(["disabled"]))

    def test_four_themes_follow_preview_and_rollback_without_config_writes(self):
        for key, colors in THEMES.items():
            self.app.set_theme(key)
            self.app.open_help()
            self.root.update()
            self.assertEqual(ttk.Style(self.root).lookup("Help.Body.TLabel", "background"), colors["surface"])
            self.assertEqual(self.app.help_frame.illustrations[0].cget("bg"), colors["surface"])
            self.assertIn(colors["brand"], [self.app.help_frame.illustrations[0].itemcget(item, "fill")
                                            for item in self.app.help_frame.illustrations[0].find_all()])
            self.app.show_workbench()
        self.app.set_theme("ibm_light")
        self.app.open_settings()
        self.app.settings_frame.selected.set("ibm_dark")
        self.app.settings_frame.preview()
        self.app.open_help()
        self.root.update()
        self.assertEqual(self.app.theme_key, "ibm_light")
        self.assertFalse(self.preference.exists())

    def test_minimum_dpi_layout_and_scroll(self):
        for scale in (1, 1.25, 1.5):
            if scale != 1:
                self.app.close()
                self.root = tk.Tk()
                self.root.report_callback_exception = lambda kind, value, trace: self.errors.append(str(value))
                self.app = DataOmniApp(self.root, ui_scale=scale)
            self.root.state("normal")
            self.root.geometry(f"{self.app.px(1040)}x{self.app.px(700)}")
            self.app.open_help()
            self.root.update()
            page = self.app.help_frame
            for widget in (page.back_button, page.demo_button, page.message_label, page.canvas):
                x, y = widget.winfo_rootx()-self.root.winfo_rootx(), widget.winfo_rooty()-self.root.winfo_rooty()
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x+widget.winfo_width(), self.root.winfo_width())
                self.assertLessEqual(y+widget.winfo_height(), self.root.winfo_height())
            self.assertGreater(page.canvas.bbox("all")[3], page.canvas.winfo_height())
            page.canvas.yview_moveto(1)
            self.root.update()
            self.assertAlmostEqual(page.canvas.yview()[1], 1., places=2)
            # 内容最右边不裁切，滚轮/滚动条均作用于同一视口。
            self.assertLessEqual(page.faq_card.winfo_x()+page.faq_card.winfo_width(), page.content.winfo_width())

    def test_toolbar_tooltips_including_matplotlib_are_chinese_500ms(self):
        self.make_chart()
        model = train_regression(self.app.session.current, "y", ["x"], "线性回归")
        self.app.model_panel._show_result(model)
        self.root.update()
        tips = {tip.widget: tip for tip in self.app.tooltips}
        for button, _label, _primary, _danger in self.app.toolbar_buttons.values():
            self.assertIn(button, tips)
            self.assertEqual(tips[button].delay, 500)
        for toolbar in (self.app.toolbar, self.app.model_panel.toolbar):
            self.assertTrue(toolbar.dataomni_tooltips)
            self.assertEqual(len(toolbar.dataomni_tooltips), len(toolbar._buttons))
            for tip in toolbar.dataomni_tooltips:
                self.assertEqual(tip.delay, 500)
                self.assertTrue(any("\u4e00" <= char <= "\u9fff" for char in tip.text))
                self.assertTrue(tip.widget.cget("command"))
        old_tips = list(self.app.toolbar.dataomni_tooltips)
        old_tips[0].schedule()
        self.app._discard_chart()
        self.assertIsNone(old_tips[0].after_id)
        self.assertFalse(any(tip in self.app.tooltips for tip in old_tips))


if __name__ == "__main__":
    unittest.main(verbosity=2)
