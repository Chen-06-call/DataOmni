"""全视图设置：主题事务、保留会话/画布、后台检查、字典状态与尺寸边界。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gc
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from src.core.updater import UpdateInfo, UpdateCheckResult
from src.paths import DICTIONARY_PATH, PROJECT_ROOT
from src.ui.main_gui import DataOmniApp, WorkbenchFrame
from src.ui.settings_frame import SettingsFrame
from src.ui.ui_theme import load_theme, THEMES


class SettingsViewTests(unittest.TestCase):
    def setUp(self):
        self.out = PROJECT_ROOT / "草稿" / "structure-settings" / "test-output"
        self.out.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=self.out)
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

    def wait_update(self):
        deadline = time.monotonic() + 6
        while self.app.settings_frame.checking:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        self.root.update()

    def test_stacked_frame_switch_does_not_create_popup(self):
        self.assertIsInstance(self.app.workbench_frame, WorkbenchFrame)
        self.assertIsInstance(self.app.settings_frame, SettingsFrame)
        self.app.toolbar_buttons["settings"][0].invoke()
        self.root.update()
        self.assertEqual(self.app.current_view, "settings")
        self.assertFalse(any(isinstance(child, tk.Toplevel) for child in self.root.winfo_children()))
        self.assertEqual(self.root.winfo_children()[-1], self.app.settings_frame)
        self.app.settings_frame.back_button.invoke()
        self.root.update()
        self.assertEqual(self.app.current_view, "workbench")
        self.assertEqual(self.root.winfo_children()[-1], self.app.workbench_frame)

    def test_data_chart_and_model_objects_survive_return(self):
        data = pd.DataFrame({"x": [1., 2., 3., 4., 5., 6.], "y": [3., 4., 8., 7., 8., 10.],
                             "class": ["a", "a", "a", "b", "b", "b"]})
        self.app._loaded(data, "settings view test")
        self.app.kind_var.set("散点图")
        self.app.x_var.set("x")
        self.app.y_var.set("y")
        self.app.draw_chart()
        self.root.update()
        canvas, figure, frame = self.app.canvas, self.app.figure, self.app.session.current
        selected_tabs = self.app.tabs.select(), self.app.preview_tabs.select()
        from src.core.model_trainer import train_regression
        model_result = train_regression(data, "y", ["x"], "线性回归")
        self.app.model_panel.result = model_result
        self.app.open_settings()
        self.app.settings_frame.selected.set("ibm_dark")
        self.app.settings_frame.preview()
        self.app.settings_frame.back()
        self.root.update()
        self.assertIs(self.app.canvas, canvas)
        self.assertIs(self.app.figure, figure)
        self.assertIs(self.app.session.current, frame)
        self.assertIs(self.app.model_panel.result, model_result)
        self.assertEqual(selected_tabs, (self.app.tabs.select(), self.app.preview_tabs.select()))
        assert_frame_equal(self.app.session.current, data)

    def test_four_theme_previews_cancel_and_return_rollback(self):
        self.app.open_settings()
        page = self.app.settings_frame
        for key in THEMES:
            page.selected.set(key)
            page.preview()
            self.root.update()
            self.assertEqual(self.app.theme_key, key)
            self.assertEqual(self.root.cget("bg"), THEMES[key]["canvas"])
            self.assertEqual(str(self.app.data_tree.tag_configure("odd", "background")), THEMES[key]["surface"])
        page.cancel_button.invoke()
        self.assertEqual(self.app.theme_key, "ibm_light")
        self.assertFalse(self.preference.exists())
        self.app.open_settings()
        page.selected.set("ibm_dark")
        page.preview()
        # 重复点击设置不能把预览当成新的已确认主题。
        self.app.open_settings()
        page.back_button.invoke()
        self.assertEqual(self.app.theme_key, "ibm_light")

    def test_saved_theme_reloads_in_fresh_app(self):
        self.app.open_settings()
        page = self.app.settings_frame
        page.selected.set("warm_dark")
        page.preview()
        page.save_button.invoke()
        self.assertEqual(load_theme(), "warm_dark")
        self.assertEqual(self.app.current_view, "workbench")
        self.app.close()
        self.root = tk.Tk()
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.update()
        self.assertEqual(self.app.theme_key, "warm_dark")

    def test_save_failure_stays_in_settings_and_can_cancel(self):
        self.app.open_settings()
        page = self.app.settings_frame
        page.selected.set("ibm_dark")
        page.preview()
        with patch("src.ui.settings_frame.save_theme", side_effect=OSError("readonly")), patch.object(self.app, "error") as error:
            page.save()
            error.assert_called_once()
        self.assertEqual(self.app.current_view, "settings")
        self.assertIn("保存失败", page.message.get())
        self.assertFalse(self.preference.exists())
        page.cancel()
        self.assertEqual(self.app.theme_key, "ibm_light")

    def test_manual_update_background_feedback_and_download_click(self):
        self.app.open_settings()
        page = self.app.settings_frame
        main_thread = threading.get_ident()
        workers = []
        info = UpdateInfo("0.2.0", "测试更新", "https://github.com/Chen-06-call/DataOmni/releases/download/v0.2.0/DataOmni-Setup.exe", "2026-12-11")
        def checker():
            workers.append(threading.get_ident())
            time.sleep(.2)
            return UpdateCheckResult("update_available", info)
        with patch("src.ui.settings_frame.updater.check_update_status", side_effect=checker) as check, patch("webbrowser.open", return_value=True) as browser:
            page.check_button.invoke()
            page.check_updates()
            self.assertTrue(page.check_button.instate(["disabled"]))
            self.wait_update()
            check.assert_called_once()
            self.assertNotEqual(workers[0], main_thread)
            self.assertIn("0.2.0", page.update_message.get())
            browser.assert_not_called()
            with patch("src.ui.settings_frame.messagebox.askyesno", return_value=False) as confirm:
                page.download_button.invoke()
                confirm.assert_called_once()
            browser.assert_not_called()
        with patch("src.ui.settings_frame.updater.check_update_status", return_value=UpdateCheckResult("error")):
            page.check_button.invoke()
            self.wait_update()
        self.assertEqual("检查更新失败，请检查网络连接", page.update_message.get())
        self.assertNotIn("已是最新", page.update_message.get())

    def test_dictionary_status_valid_missing_and_no_mutation(self):
        self.app.open_settings()
        page = self.app.settings_frame
        self.assertIn(str(DICTIONARY_PATH), page.dictionary_path.get("1.0", "end"))
        self.assertIn("词典可用", page.dictionary_message.get())
        with patch("src.ui.settings_frame.load_dictionary", side_effect=ValueError("missing test")):
            page.enter()
        self.assertIn("词典不可用", page.dictionary_message.get())

    def test_minimum_scaled_settings_buttons_in_bounds(self):
        for scale in (1, 1.25, 1.5):
            if scale != 1:
                self.app.close()
                self.root = tk.Tk()
                self.app = DataOmniApp(self.root, ui_scale=scale)
            self.root.state("normal")
            self.root.geometry(f"{self.app.px(1040)}x{self.app.px(700)}")
            self.app.open_settings()
            self.root.update()
            for widget in (self.app.settings_frame.back_button, self.app.settings_frame.save_button,
                           self.app.settings_frame.cancel_button, self.app.settings_frame.check_button,
                           self.app.settings_frame.dictionary_path):
                x = widget.winfo_rootx()-self.root.winfo_rootx()
                y = widget.winfo_rooty()-self.root.winfo_rooty()
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x+widget.winfo_width(), self.root.winfo_width())
                self.assertLessEqual(y+widget.winfo_height(), self.root.winfo_height())

    def test_pending_update_poll_cancelled_on_close(self):
        with patch("src.ui.settings_frame.updater.check_update_status", side_effect=lambda: time.sleep(.4)):
            self.app.open_settings()
            page = self.app.settings_frame
            page.check_updates()
            self.app.close()
            self.assertTrue(page.closed)
            self.assertIsNone(page.poll_id)
        self.root = tk.Tk()
        self.app = DataOmniApp(self.root, ui_scale=1)

    def test_discard_releases_pending_canvas_idle_draw(self):
        self.app._loaded(pd.DataFrame({"x": [1., 2., 3.], "y": [2., 4., 7.]}), "idle draw test")
        self.app.kind_var.set("散点图")
        self.app.x_var.set("x")
        self.app.y_var.set("y")
        self.app.draw_chart()
        self.app.canvas.draw_idle()
        self.app._discard_chart()
        for token in self.root.tk.call("after", "info"):
            command = str(self.root.tk.call("after", "info", token))
            self.assertNotIn("idle_draw", command)


if __name__ == "__main__":
    unittest.main(verbosity=2)
