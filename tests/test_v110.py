"""1.1.0：拆分边界、渲染上限、全表查找及真实 Tk 异步心跳。"""
import gc
from pathlib import Path
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from src.core.data_cleaner import explode_multivalue_column
from src.ui.data_preview import find_rows, preview_limit
from src.ui.main_gui import DataOmniApp


class SplitTests(unittest.TestCase):
    def test_split_preserves_other_values_and_input(self):
        data = pd.DataFrame({"id": [1, 2], "tags": ["['a', 'b']", "c"]})
        before = data.copy(deep=True)
        result = explode_multivalue_column(data, "tags", ",", True)
        self.assertEqual(result["tags"].tolist(), ["a", "b", "c"])
        self.assertEqual(result["id"].tolist(), [1, 1, 2])
        assert_frame_equal(data, before)

    def test_null_empty_and_list(self):
        data = pd.DataFrame({"tags": [None, "", ["a", "b"], []]})
        result = explode_multivalue_column(data, "tags")
        self.assertEqual(len(result), 5)
        self.assertTrue(pd.isna(result.iloc[0, 0]))
        self.assertEqual(result.iloc[1, 0], "")

    def test_no_cleanup_and_multichar_separator(self):
        result = explode_multivalue_column(pd.DataFrame({"x": ['"a"||"b"']}), "x", "||", False)
        self.assertEqual(result.x.tolist(), ['"a"', '"b"'])

    def test_invalid_arguments(self):
        for column, delimiter in (("missing", ","), ("x", "")):
            with self.assertRaises(ValueError):
                explode_multivalue_column(pd.DataFrame({"x": ["a,b"]}), column, delimiter)

    def test_preview_cap_all_and_custom(self):
        self.assertEqual(preview_limit("全部"), 1000)
        self.assertEqual(preview_limit("自定义", "50000"), 1000)
        self.assertEqual(preview_limit("自定义", "77"), 77)
        for value in ("0", "-1", "x"):
            with self.assertRaises(ValueError): preview_limit("自定义", value)

    def test_search_literal_null_and_duplicate_index(self):
        data = pd.DataFrame({"x": [None, "A.b", "aXb"], "n": [10, 20, 30]}, index=[1, 1, 1])
        self.assertEqual(find_rows(data, "a.b").tolist(), [1])
        self.assertEqual(find_rows(data, "30").tolist(), [2])
        with self.assertRaises(ValueError): find_rows(data, " ")


class AsyncGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.pref_patch = patch("src.ui.ui_theme.preference_path", return_value=Path(self.temp.name)/"preferences.json")
        self.pref_patch.start()
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.update()

    def wait(self):
        deadline = time.monotonic() + 45
        while self.app.busy:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.005)
        self.root.update()

    def tearDown(self):
        self.wait()
        self.app.close()
        gc.collect()
        self.pref_patch.stop()
        self.temp.cleanup()
        self.assertFalse(self.errors, self.errors)

    def test_maximized_and_lazy_views(self):
        self.assertEqual(self.root.state(), "zoomed")
        self.assertIsNone(self.app._settings_frame)
        self.assertFalse(self.app._optimization_ready)
        self.app.open_settings()
        self.assertIsNotNone(self.app._settings_frame)
        self.app.settings_frame.back()
        self.app.tabs.select(self.app.optimization_tab)
        self.root.update()
        self.assertTrue(self.app._optimization_ready)

    def test_preview_ranges_never_over_1000(self):
        self.app._loaded(pd.DataFrame({"x": np.arange(2500)}), "range")
        for choice, count in (("前10行",10),("前50行",50),("前100行",100),("全部",1000)):
            self.app.preview_range_var.set(choice)
            self.assertEqual(len(self.app.data_tree.get_children()), count)
        self.app.preview_range_var.set("自定义")
        self.app.preview_custom_var.set("75")
        self.assertEqual(len(self.app.data_tree.get_children()), 75)
        self.app.preview_custom_var.set("9000")
        self.assertEqual(len(self.app.data_tree.get_children()), 1000)
        self.assertIn("1000", self.app.status_var.get())

    def test_search_beyond_preview_and_next(self):
        self.app._loaded(pd.DataFrame({"text": ["x"]*1200 + ["FIND"] + ["x"]*100 + ["find"]}), "search")
        self.app.search_var.set("find")
        self.app.search_global()
        self.wait()
        self.assertEqual(self.app._search_positions.tolist(), [1200, 1301])
        self.assertEqual(self.app._preview_window[0], 1000)
        self.assertTrue(self.app.data_tree.selection())
        self.assertIn("match", self.app.data_tree.item(self.app.data_tree.selection()[0], "tags"))
        self.app.search_global()
        self.assertIn("1,302", self.app.status_var.get())
        self.assertLessEqual(len(self.app.data_tree.get_children()), 1000)

    def test_split_async_and_undo(self):
        data = pd.DataFrame({"id": [1,2], "tags": ["a,b", "c"]})
        self.app._loaded(data, "split")
        self.app.open_multivalue_dialog()
        self.app.split_column_var.set("tags")
        self.app.split_confirm_button.invoke()
        self.assertTrue(self.app.busy)
        self.wait()
        self.assertEqual(self.app.session.current.tags.tolist(), ["a","b","c"])
        self.assertEqual(self.app.session.operation_records[-1]["操作类型"], "多值字段拆分")
        self.app.undo()
        self.wait()
        assert_frame_equal(self.app.session.current, data)

    def test_headers_run_off_main_thread_and_restore(self):
        data = pd.DataFrame({"age": [20,30], "income": [2,3]})
        self.app._loaded(data, "headers")
        main = threading.get_ident()
        ids = []
        original = self.app.session.translate_headers
        def work():
            ids.append(threading.get_ident())
            time.sleep(.15)
            return original({"age": "年龄", "income": "收入"})
        beats = []
        self.root.after(20, lambda: beats.append(True))
        self.app._change_headers(work)
        self.wait()
        self.assertNotEqual(ids[0], main)
        self.assertTrue(beats)
        self.assertIn("年龄", self.app.session.current)
        self.app.restore_headers()
        self.wait()
        assert_frame_equal(self.app.session.current, data)

    def test_large_csv_import_keeps_heartbeat(self):
        data = pd.DataFrame({"id": np.arange(60000), "value": np.arange(60000)*.2, "text": ["测试数据"]*60000})
        path = Path(self.temp.name)/"large.csv"
        data.to_csv(path,index=False,encoding="utf-8-sig")
        beats = []
        running = [True]
        timer = [None]
        def beat():
            beats.append(time.monotonic())
            if running[0]: timer[0] = self.root.after(10, beat)
        self.root.after(10, beat)
        self.app.load_path(path)
        self.assertTrue(self.app.busy)
        self.assertTrue(self.app.spinner.winfo_manager())
        self.wait()
        running[0] = False
        if timer[0] is not None: self.root.after_cancel(timer[0])
        self.assertGreater(len(beats), 2)
        self.assertEqual(len(self.app.session.current), 60000)
        self.assertEqual(len(self.app.data_tree.get_children()), 10)
        self.assertIn("1000", self.app.status_var.get())

    def test_large_loaded_callback_keeps_metadata(self):
        data = pd.DataFrame({"id": np.arange(6000)})
        self.app._loaded(pd.DataFrame({"old": [1]}), "old")
        def loaded():
            self.app.session.history.append("完整来源记录")
            return "异步导入完成"
        self.app._loaded(data, "large metadata", after_load=loaded)
        self.wait()
        self.assertEqual(len(self.app.session.current), 6000)
        self.assertIn("完整来源记录", self.app.session.history)
        self.assertIn("异步导入完成", self.app.status_var.get())

    def test_lazy_quality_refreshes_after_new_large_session(self):
        self.app._loaded(pd.DataFrame({"old": [1,2]}), "old")
        self.app.tabs.select(self.app.optimization_tab)
        self.root.update(); self.wait()
        self.app._loaded(pd.DataFrame({"x": np.arange(6000)}), "new")
        self.wait()
        self.app.tabs.select(self.app.optimization_tab)
        self.root.update(); self.wait()
        values = [self.app.quality_compare_tree.item(item,"values")
                  for item in self.app.quality_compare_tree.get_children()]
        self.assertEqual(len(values), 6)
        self.assertEqual(float(values[0][2]), 6000)

    def test_large_missing_adoption_preserves_new_diagnostic(self):
        data = pd.DataFrame({"x": np.r_[np.arange(5999,dtype=float),np.nan], "group": ["A"]*6000})
        self.app._loaded(data, "missing")
        self.wait()
        self.app.missing_panel.diagnose()
        self.wait()
        self.app.missing_panel.adopt()
        self.wait()
        self.assertEqual(self.app.session.current.isna().sum().sum(),0)
        self.assertIs(self.app.missing_panel.source, self.app.session.current)
        self.assertIsNotNone(self.app.missing_panel.figure)
        self.assertIsNotNone(self.app.missing_panel.canvas)

    def test_search_failure_restores_controls(self):
        self.app._loaded(pd.DataFrame({"x": [1]}), "error")
        self.app.search_var.set("x")
        with patch("src.ui.main_gui.find_rows", side_effect=ValueError("test")), patch.object(self.app, "error") as error:
            self.app.search_global(); self.wait(); error.assert_called_once()
        self.assertFalse(self.app.busy)
        self.assertFalse(self.app.search_button.instate(["disabled"]))

if __name__ == "__main__": unittest.main()
