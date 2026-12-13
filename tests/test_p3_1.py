"""P3-1：图表颜色/导出、离线汉化、真实 Tk 参数和会话衔接。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gc
from contextlib import closing
import json
from pathlib import Path
import tempfile
import sqlite3
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.colors import to_rgba
from matplotlib.collections import PolyCollection
from sklearn.datasets import load_iris

from src.core.chart_generator import generate_chart, save_chart
from src.core.data_session import DataSession
from src.core.header_translator import header_mapping, load_dictionary
from src.ui.main_gui import DataOmniApp, ROOT
import src.core.model_trainer as trainer
from src.ui.ui_theme import THEMES

OUT = ROOT / "草稿" / "p3-1" / "test-output"
OUT.mkdir(parents=True, exist_ok=True)


def sample():
    return pd.DataFrame({"age": [20., 25., 30., 35., 40., 45., 50., 55.],
                         "income": [3., 5., 4., 7., 6., 8., 7., 9.],
                         "population": [5., 10., 20., 40., 15., 50., 25., 80.],
                         "category": ["A"]*4+["B"]*4})


class P3ChartsTests(unittest.TestCase):
    def test_violin_categories_density_and_colors(self):
        frame = sample()
        before = frame.copy(deep=True)
        fig = generate_chart(frame, "小提琴图", "category", "income", colors=["#123456", "#e16a31"])
        bodies = [artist for artist in fig.axes[0].collections if isinstance(artist, PolyCollection)]
        self.assertEqual(len(bodies), 2)
        np.testing.assert_allclose(bodies[0].get_facecolor()[0], to_rgba("#123456"))
        self.assertEqual([label.get_text() for label in fig.axes[0].get_xticklabels()], ["A", "B"])
        assert_frame_equal(frame, before)

    def test_bubble_sizes_hue_colors_and_shared_fields(self):
        frame = sample()
        fig = generate_chart(frame, "气泡图", "age", "income", size="population", hue="category",
                             colors=["#123456", "#e16a31"])
        dots = fig.axes[0].collections[0]
        self.assertGreater(np.ptp(dots.get_sizes()), 0)
        np.testing.assert_allclose(dots.get_facecolors()[0][:3], to_rgba("#123456")[:3])
        np.testing.assert_allclose(dots.get_facecolors()[-1][:3], to_rgba("#e16a31")[:3])
        self.assertTrue(any("population" in text.get_text() for text in fig.axes[0].get_legend().get_texts()))
        # 同一个源字段可以同时用于坐标、大小、分类，内部别名避免相互覆盖。
        generate_chart(frame, "bubble", "age", "age", size="age", hue="age")

    def test_single_color_legacy_and_new_charts(self):
        frame = sample()
        for kind, x, y in (("bar", "category", None), ("hist", "age", None),
                           ("scatter", "age", "income"), ("bubble", "age", "income")):
            with self.subTest(kind=kind):
                fig = generate_chart(frame, kind, x, y, color="#c83f49", size="population" if kind == "bubble" else None)
                artist = fig.axes[0].patches[0] if kind in ("bar", "hist") else fig.axes[0].collections[0]
                face = artist.get_facecolor()
                np.testing.assert_allclose((face[0] if np.ndim(face)==2 else face)[:3], to_rgba("#c83f49")[:3])

    def test_custom_colors_three_export_formats(self):
        frame = sample()
        for kind in ("pie", "violin", "bubble"):
            x = "category" if kind != "bubble" else "age"
            fig = generate_chart(frame, kind, x, "income" if kind != "pie" else None,
                                 size="population" if kind == "bubble" else None,
                                 hue="category" if kind == "bubble" else None,
                                 colors=["#123456", "#e16a31"])
            for extension in ("png", "jpg", "svg"):
                target = save_chart(fig, OUT / f"{kind}.{extension}", dpi=180)
                self.assertGreater(target.stat().st_size, 1000)
                if extension == "svg":
                    text = target.read_text(encoding="utf-8").lower()
                    self.assertIn("#123456", text)
                    self.assertIn("#e16a31", text)

    def test_missing_nonfinite_and_constant_violin_groups(self):
        data = sample()
        data.loc[0, "income"] = np.inf
        data.loc[1, "population"] = np.nan
        data.loc[4:, "category"] = None
        fig = generate_chart(data, "bubble", "age", "income", size="population", hue="category")
        self.assertEqual(len(fig.axes[0].collections[0].get_offsets()), 6)
        self.assertTrue(any("略过 2 行" in text.get_text() for text in fig.axes[0].texts))
        sparse = pd.DataFrame({"category": ["A", "A", "B"], "value": [1., 1., 3.]})
        fig = generate_chart(sparse, "violin", "category", "value")
        self.assertTrue(fig.axes[0].collections)

    def test_invalid_inputs_are_readable(self):
        frame = sample()
        cases = [dict(kind="bubble", x="age", y="income"),
                 dict(kind="violin", x="category", y="category"),
                 dict(kind="bubble", x="age", y="income", size="category"),
                 dict(kind="bubble", x="age", y="income", size="population", hue="missing"),
                 dict(kind="violin", x="category", y="income", color="invalid-color"),
                 dict(kind="pie", x="category", colors=[])]
        for options in cases:
            with self.subTest(options=options), self.assertRaises(ValueError):
                generate_chart(frame, **options)
        for value in (-1., 0.):
            bad = frame.assign(population=value)
            with self.assertRaises(ValueError):
                generate_chart(bad, "bubble", "age", "income", size="population")

    def test_dark_background_preserved_on_export(self):
        from PIL import Image
        fig = generate_chart(sample(), "bubble", "age", "income", size="population", color="#ff832b")
        fig.set_facecolor("#211f1b")
        target = save_chart(fig, OUT / "dark-background.png")
        with Image.open(target) as image:
            self.assertEqual(image.convert("RGB").getpixel((0, 0)), (33, 31, 27))


class HeaderTranslationTests(unittest.TestCase):
    def test_exact_normalized_unknown_and_nonstring(self):
        mapping = header_mapping(["user_name", "User-Name", "AGE", "qzxv_unmatched_9821", 42], load_dictionary())
        self.assertEqual(mapping, {"user_name": "用户名", "User-Name": "用户名_2", "AGE": "年龄"})
        self.assertEqual(header_mapping(["AGE"], {"age": "年龄"}, normalize=False), {})
        # 冲突的规范化词条不猜测；仍然允许完全匹配。
        self.assertEqual(header_mapping(["A B", "a_b"], {"a_b": "甲", "ab": "乙"}), {"a_b": "甲"})

    def test_collisions_preserve_existing_names_and_values(self):
        frame = pd.DataFrame([[1, 2, 3, 4]], columns=["age", "AGE", "年龄", "年龄_2"])
        session = DataSession()
        session.load(frame, "source")
        session.translate_headers()
        self.assertEqual(list(session.current.columns), ["年龄_3", "年龄_4", "年龄", "年龄_2"])
        np.testing.assert_array_equal(session.current.to_numpy(), frame.to_numpy())
        assert_frame_equal(session.original, frame)

    def test_undo_log_noop_and_empty_session(self):
        session = DataSession()
        with self.assertRaises(ValueError):
            session.translate_headers()
        original = sample()
        session.load(original, "source")
        session.translate_headers()
        previous = session.previous
        count = len(session.operation_records)
        self.assertEqual(session.translate_headers(), {})
        self.assertIs(session.previous, previous)
        self.assertEqual(len(session.operation_records), count)
        self.assertEqual(session.operation_records[-1]["操作类型"], "表头汉化")
        session.undo()
        assert_frame_equal(session.current, original)

    def test_dictionary_validation_and_bundle_configuration(self):
        with tempfile.TemporaryDirectory(dir=OUT) as directory:
            path = Path(directory) / "invalid.db"
            for value in (b"not sqlite", b"garbage"):
                path.write_bytes(value)
                with self.assertRaises(ValueError):
                    load_dictionary(path)
            schema = Path(directory) / "wrong.db"
            with closing(sqlite3.connect(schema)) as connection:
                connection.execute("CREATE TABLE wrong (word TEXT)")
            with self.assertRaises(ValueError):
                load_dictionary(schema)
        from src.paths import DICTIONARY_PATH
        self.assertEqual(DICTIONARY_PATH, ROOT / "assets" / "stardict.db")
        self.assertIn("'assets'};assets", (ROOT / "build.py").read_text(encoding="utf-8"))
        self.assertFalse((ROOT / "dict_mapping.json").exists())

    def test_stardict_readonly_compounds_and_unit_preservation(self):
        dictionary = load_dictionary()
        mapping = header_mapping(["sepal length (cm)", "petal_width", "user_name", "MonthlyCharges", "用户ID"], dictionary)
        self.assertEqual(mapping["sepal length (cm)"], "萼片长度(cm)")
        self.assertEqual(mapping["petal_width"], "花瓣宽度")
        self.assertEqual(mapping["user_name"], "用户名")
        self.assertEqual(mapping["MonthlyCharges"], "每月费用")
        self.assertNotIn("用户ID", mapping)
        connection = dictionary.connect()
        try:
            self.assertEqual(connection.execute("PRAGMA query_only").fetchone()[0], 1)
            with self.assertRaises(sqlite3.OperationalError):
                connection.execute("CREATE TABLE should_never_exist (id INTEGER)")
        finally:
            connection.close()

    def test_translated_public_iris_all_five_algorithms(self):
        data = load_iris(as_frame=True).frame
        session = DataSession()
        session.load(data, "public Iris")
        session.translate_headers()
        frame = session.current
        columns = list(frame.columns)
        for algorithm in ("线性回归", "随机森林回归"):
            result = trainer.train_regression(frame, columns[2], columns[:2], algorithm)
            self.assertFalse(result.metrics.empty)
        for algorithm in ("逻辑回归", "随机森林分类"):
            result = trainer.train_classification(frame, "目标", columns[:-1], algorithm)
            self.assertFalse(result.metrics.empty)
        self.assertFalse(trainer.train_clustering(frame, columns[:-1], 3).metrics.empty)


class P3GuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.errors = []
        self.error_patch = patch("tkinter.messagebox.showerror", side_effect=lambda *a, **k: self.errors.append(a))
        self.error_patch.start()
        self.app._loaded(sample(), "P3-1")
        self.root.update()

    def tearDown(self):
        self.app.close()
        gc.collect()
        self.error_patch.stop()

    def test_dynamic_controls_and_all_fields_refresh_after_translation(self):
        self.app.kind_var.set("气泡图")
        self.app.left_notebook.select(self.app.viz_tab)
        self.app.x_var.set("age")
        self.app.y_var.set("income")
        self.app.size_var.set("population")
        self.app.hue_var.set("category")
        self.app.model_panel.target_var.set("category")
        self.root.update()
        self.assertTrue(self.app.bubble_options.winfo_ismapped())
        self.assertLessEqual(self.app.bubble_options.winfo_rooty()+self.app.bubble_options.winfo_height(),
                             self.app.palette_row.winfo_rooty())
        self.app.translate_button.invoke()
        deadline = time.monotonic() + 30
        while self.app.busy:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        self.root.update()
        self.assertEqual(self.app.x_var.get(), "年龄")
        self.assertEqual(self.app.y_var.get(), "收入")
        self.assertEqual(self.app.size_var.get(), "人口")
        self.assertEqual(self.app.hue_var.get(), "种类")
        self.assertEqual(self.app.model_panel.target_var.get(), "种类")
        for combo in (self.app.x_combo, self.app.y_combo, self.app.size_combo, self.app.model_panel.target_combo):
            self.assertNotIn("age", combo["values"])
            self.assertIn("年龄", combo["values"])
        self.app.draw_chart()
        self.assertIsNotNone(self.app.figure)
        self.app.undo()
        self.assertIn("age", self.app.session.current.columns)
        self.app.kind_var.set("小提琴图")
        self.assertTrue(self.app.y_combo.instate(["!disabled"]))
        self.assertFalse(self.app.bubble_options.winfo_ismapped())
        self.assertFalse(self.errors, self.errors)

    def test_colorchooser_cancel_apply_preview_export_and_four_themes(self):
        self.app.kind_var.set("散点图")
        self.app.x_var.set("age")
        self.app.y_var.set("income")
        self.app.draw_chart()
        self.app.open_chart_colors()
        dialog = self.app.chart_colors_dialog
        with patch("src.ui.main_gui.colorchooser.askcolor", return_value=((18, 52, 86), "#123456")) as chooser:
            dialog.single_choose_button.invoke()
            chooser.assert_called_once()
        self.assertEqual(self.app.color_var.get(), "")
        dialog.cancel()
        self.app.open_chart_colors()
        dialog = self.app.chart_colors_dialog
        dialog.single.set("#123456")
        dialog.use_single.set(True)
        dialog.apply()
        self.app._preview_chart()
        for key in THEMES:
            self.app.set_theme(key)
            self.root.update()
        self.assertEqual(self.app.color_var.get(), "#123456")
        for extension in ("png", "jpg", "svg"):
            target = OUT / ("gui-custom."+extension)
            with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(target)):
                self.app.save_figure()
                deadline = time.monotonic()+20
                while self.app.busy and time.monotonic()<deadline:
                    self.root.update()
                    time.sleep(.01)
            self.assertGreater(target.stat().st_size, 1000)
        self.assertFalse(self.errors, self.errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
