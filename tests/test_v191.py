"""Manual header changes survive removal of automatic translation resources."""
import gc
import importlib.util
from pathlib import Path
import tempfile
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal
import build
from src.core.data_session import DataSession
from src.paths import ASSETS_DIR, PROJECT_ROOT
from src.ui.main_gui import DataOmniApp


def sample():
    return pd.DataFrame({"age": [20., 30., 40., 50.], "income": [3., 5., 7., 9.],
                         "category": ["A", "B", "A", "B"]})


class ManualHeaderCoreTests(unittest.TestCase):
    def test_removed_resources_and_api(self):
        self.assertFalse(hasattr(DataSession, "translate_headers"))
        for module in ("header_translator", "stardict_dictionary"):
            self.assertIsNone(importlib.util.find_spec("src.core." + module))
        for name in ("stardict.db", "dict_mapping.json"):
            self.assertFalse((ASSETS_DIR / name).exists())
        self.assertFalse(any(ASSETS_DIR.rglob("*.db")))

    def test_build_resource_allowlist(self):
        arguments = build.asset_data_arguments()
        self.assertEqual(arguments.count("--add-data"), 4)
        self.assertTrue(any("fonts;assets/fonts" in item.replace("\\", "/") for item in arguments))
        self.assertFalse(any("stardict" in item for item in arguments))

    def test_repeated_manual_restore_clean_and_undo(self):
        session = DataSession(); session.load(sample(), "source")
        session.rename_headers({"age": "年龄"})
        session.rename_headers({"年龄": "客户年龄"})
        session.commit(session.current.iloc[1:].copy(), "筛选")
        before = session.current.copy()
        session.restore_headers()
        self.assertEqual(len(session.current), 3)
        self.assertEqual(session.current.age.tolist(), before["客户年龄"].tolist())
        assert_frame_equal(session.original, sample())
        session.undo(); assert_frame_equal(session.current, before)
        self.assertTrue(session.operation_records)

    def test_invalid_manual_names_are_transactional(self):
        session = DataSession(); session.load(sample(), "source")
        for mapping in ({"age": ""}, {"age": "income"}, {"missing": "新列"}):
            with self.assertRaises(ValueError): session.rename_headers(mapping)
            assert_frame_equal(session.current, sample())
            self.assertFalse(session.operation_records)


class ManualHeaderGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=PROJECT_ROOT / "草稿")
        self.preferences = patch("src.ui.ui_theme.preference_path", return_value=Path(self.temp.name)/"preferences.json")
        self.preferences.start()
        self.root = tk.Tk(); self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.app._loaded(sample(), "manual-header.csv"); self.root.update()

    def tearDown(self):
        self.app.close(force=True); gc.collect()
        self.preferences.stop(); self.temp.cleanup()
        self.assertFalse(self.errors, self.errors)

    def wait(self):
        deadline = time.monotonic()+20
        while self.app.busy:
            self.root.update(); time.sleep(.01)
            self.assertLess(time.monotonic(), deadline)
        self.root.update()

    def test_adjacent_buttons_without_placeholder(self):
        app = self.app
        self.assertFalse(hasattr(app, "translate_button"))
        self.assertFalse(hasattr(app, "translate_headers"))
        self.assertEqual([w.cget("text") for w in app.header_actions.winfo_children()][:2], ["自定义汉化", "恢复原文"])
        self.assertEqual(int(app.custom_header_button.grid_info()["column"]), 0)
        self.assertEqual(int(app.restore_header_button.grid_info()["column"]), 1)
        self.assertEqual(app.custom_header_button.winfo_rootx(), app.header_actions.winfo_rootx())

    def test_real_custom_dialog_refresh_restore_and_undo(self):
        app = self.app; app.x_var.set("age"); app.y_var.set("income")
        app.custom_header_button.invoke(); self.root.update()
        panel = app.header_window.winfo_children()[0]
        entry = next(w for w in panel.winfo_children() if w.winfo_class() == "TEntry")
        entry.delete(0, "end"); entry.insert(0, "年龄")
        next(w for w in panel.winfo_children() if isinstance(w, ttk.Button)).invoke()
        self.assertTrue(app.busy); self.wait()
        self.assertIn("年龄", app.session.current)
        self.assertEqual(app.x_var.get(), "年龄")
        for picker in (app.x_combo, app.y_combo, app.model_panel.target_combo):
            self.assertIn("年龄", picker["values"]); self.assertNotIn("age", picker["values"])
        self.assertIn("年龄", app.model_panel.features.names)
        self.assertIn("年龄", app.viz_features.names)
        self.assertIn("年龄", app.fields.get(0, "end"))
        app.kind_var.set("散点图"); app.draw_chart()
        self.assertIsNotNone(app.figure)
        app.restore_header_button.invoke(); self.wait()
        assert_frame_equal(app.session.current, sample())
        self.assertEqual(app.x_var.get(), "age")
        app.undo(); self.wait(); self.assertIn("年龄", app.session.current)

    def test_settings_has_no_dictionary_and_retains_state(self):
        app = self.app; before = app.session.current
        app.open_settings(); self.root.update()
        self.assertFalse(hasattr(app.settings_frame, "dictionary_path"))
        self.assertFalse(hasattr(app.settings_frame, "dictionary_message"))
        app.settings_frame.back_button.invoke()
        self.assertIs(app.session.current, before)


if __name__ == "__main__":
    unittest.main()
