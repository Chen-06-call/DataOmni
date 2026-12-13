"""0.3.0 新图表统计、表头身份及真实 Tk 防呆联动回归。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core.chart_generator import CHART_TYPES, generate_chart, save_chart
from src.core.data_session import DataSession
from src.core.data_cleaner import one_hot_encode
from src.ui.main_gui import DataOmniApp
from src.ui.field_selectors import CheckFieldList


def example():
    return pd.DataFrame({"age": [20., 21., 22., 24., 25., 28., 31., 33., 34., 37., 39., 42.],
                         "income": [2., 3., 3., 4., 6., 5., 7., 8., 7., 9., 10., 12.],
                         "score": [1., 2., 4., 2., 5., 4., 6., 5., 8., 7., 8., 9.],
                         "category": ["A", "B"]*6, "region": ["北", "北", "南", "南"]*3})


class ExtendedChartTests(unittest.TestCase):
    def test_all_24_charts_render_and_input_unchanged(self):
        data = example(); before = data.copy(deep=True)
        legacy = {name: kind for name, kind in CHART_TYPES.items() if kind not in {"wordcloud", "combo", "subplots"}}
        self.assertEqual(len(legacy), 24)
        with tempfile.TemporaryDirectory() as directory:
            for name, kind in legacy.items():
                # 新图由各自配置测试覆盖；这里继续逐项锁住旧 24 图。
                with self.subTest(kind=kind):
                    x = "category" if kind in {"pie", "donut", "treemap", "bar", "barh", "grouped_bar", "stacked_bar", "violin", "strip", "swarm"} else "age"
                    y = "income" if kind in {"scatter", "bubble", "violin", "line", "area", "step", "stem", "hexbin", "strip", "swarm", "treemap", "grouped_bar", "stacked_bar", "barh", "donut"} else None
                    fig = generate_chart(data, name, x, y, features=["age", "income", "score"],
                                         size="score", hue="region" if kind in {"grouped_bar", "stacked_bar", "pairplot", "radar", "line", "bubble"} else None,
                                         colors=["#0f62fe", "#ff832b"], aggregation="sum")
                    FigureCanvasAgg(fig).draw()
                    path = Path(directory)/(kind+".png"); save_chart(fig, path, dpi=72)
                    self.assertGreater(path.stat().st_size, 1000)
                    fig.clear()
            assert_frame_equal(data, before)

    def test_grouped_stacked_and_treemap_values(self):
        data = pd.DataFrame({"g": ["A", "A", "B", "B"], "h": ["X", "Y", "X", "Y"], "v": [1., 3., 2., 4.]})
        for kind in ("grouped_bar", "stacked_bar"):
            fig = generate_chart(data, kind, "g", "v", hue="h", aggregation="sum")
            self.assertEqual(sorted(round(p.get_height()) for p in fig.axes[0].patches), [1, 2, 3, 4])
        fig = generate_chart(data, "treemap", "g", "v", aggregation="sum")
        areas = sorted(p.get_width()*p.get_height() for p in fig.axes[0].patches)
        np.testing.assert_allclose(areas, [.4, .6])
        self.assertAlmostEqual(sum(areas), 1.)

    def test_correlation_numeric_validation_and_multivariate_limits(self):
        data = example()
        fig = generate_chart(data, "heatmap", "", features=["age", "income"])
        actual = fig.axes[0].collections[0].get_array()
        np.testing.assert_allclose(np.asarray(actual).reshape(2, 2), data[["age", "income"]].corr())
        for kind, features in (("heatmap", ["age"]), ("radar", ["age", "income"]), ("pairplot", ["age", "category"])):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                generate_chart(data, kind, "", features=features)
        with self.assertRaises(ValueError): generate_chart(data, "line", "category", "income")
        negative = data.assign(income=-data.income)
        with self.assertRaises(ValueError): generate_chart(negative, "treemap", "category", "income")
        with self.assertRaises(ValueError): generate_chart(data.assign(age=1.), "kde", "age")

    def test_new_charts_save_all_formats_and_sample_notes(self):
        data = example()
        with tempfile.TemporaryDirectory() as directory:
            for kind in ("heatmap", "pairplot", "treemap", "radar"):
                fig = generate_chart(data, kind, "category", "income" if kind == "treemap" else None,
                                     features=["age", "income", "score"], colors=["#123456", "#ff832b"])
                for ext in ("png", "jpg", "svg"):
                    save_chart(fig, Path(directory)/(kind+"."+ext), dpi=90)
            large = pd.concat([data]*100, ignore_index=True)
            fig = generate_chart(large, "pairplot", "", features=["age", "income"])
            self.assertTrue(any("1000" in t.get_text() for t in fig.texts))

    def test_stacked_negative_values_do_not_cancel_positive_baselines(self):
        data = pd.DataFrame({"group": ["A"]*3, "hue": ["X", "Y", "Z"], "value": [3., -2., 4.]})
        fig = generate_chart(data, "stacked_bar", "group", "value", hue="hue", aggregation="sum")
        bars = fig.axes[0].patches
        self.assertEqual([p.get_y() for p in bars], [0., 0., 3.])
        self.assertEqual([p.get_height() for p in bars], [3., -2., 4.])

    def test_advanced_charts_remain_embedded_in_word_and_markdown(self):
        from src.core.report_exporter import ReportExporter
        from docx import Document
        session = DataSession(); session.load(example(), "公开字段演示")
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory); paths = []
            for kind in ("heatmap", "pairplot", "radar", "treemap"):
                fig = generate_chart(session.current, kind, "category", "income" if kind == "treemap" else None,
                                     features=["age", "income", "score"])
                path = save_chart(fig, folder/(kind+".png"), dpi=80); paths.append(path)
            exporter = ReportExporter(session, chart_paths=paths)
            word = exporter.export(folder/"report.docx")
            md = exporter.export(folder/"report.md")
            self.assertEqual(len(Document(word).inline_shapes), 4)
            self.assertEqual(md.read_text(encoding="utf-8").count("![图"), 4)


class HeaderIdentityTests(unittest.TestCase):
    def test_custom_auto_restore_after_clean_and_undo(self):
        session = DataSession(); session.load(example(), "original.csv")
        source = session.original.copy()
        session.translate_headers({"age": "年龄", "income": "收入"})
        session.rename_headers({"年龄": "自定义年龄"})
        session.commit(session.current.iloc[2:].copy(), "筛选")
        before = session.current.copy()
        mapping = session.restore_headers()
        self.assertEqual(mapping["自定义年龄"], "age")
        self.assertEqual(len(session.current), 10)
        np.testing.assert_array_equal(session.current.age, before["自定义年龄"])
        session.undo()
        assert_frame_equal(session.current, before)
        session.restore_headers()
        self.assertIn("age", session.current)
        assert_frame_equal(session.original, source)

    def test_encoding_derived_columns_and_collisions(self):
        session = DataSession(); session.load(example(), "source")
        session.translate_headers({"age": "年龄", "category": "类别"})
        encoded = one_hot_encode(session.current, ["类别"])
        session.commit(encoded, "独热编码")
        derived = [c for c in session.current if str(c).startswith("类别_")]
        session.restore_headers()
        self.assertIn("age", session.current)
        self.assertTrue(all(c in session.current for c in derived))
        current = session.current.copy()
        for mapping in ({"age": "income"}, {"age": " "}, {"不存在": "新名"}):
            with self.assertRaises(ValueError): session.rename_headers(mapping)
            assert_frame_equal(current, session.current)

    def test_auto_translation_again_after_custom_name(self):
        session = DataSession(); session.load(example(), "source")
        session.rename_headers({"age": "自定年龄"})
        session.translate_headers({"age": "年龄"})
        self.assertIn("年龄", session.current)
        self.assertNotIn("自定年龄", session.current)
        self.assertEqual(session.translate_headers({"age": "年龄"}), {})
        session.restore_headers()
        self.assertIn("age", session.current)


class FieldInteractionTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk(); self.errors = []
        self.root.report_callback_exception = lambda *a: self.errors.append(str(a))
        with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
            self.app = DataOmniApp(self.root, ui_scale=1)
        self.app._loaded(example(), "mixed.csv"); self.root.update()

    def tearDown(self):
        self.app.close()
        self.assertFalse(self.errors, self.errors)

    def test_chart_disabled_popup_items_and_multicheck(self):
        app = self.app
        app.kind_var.set("饼图")
        self.assertIn("age", app.x_combo.reasons)
        self.assertNotIn("category", app.x_combo.reasons)
        self.assertIn("category", app.y_combo.reasons)
        app.x_combo.open(); self.root.update()
        age_index = app.x_combo.values.index("age")
        disabled = app.x_combo.popup_buttons[age_index]
        self.assertTrue(disabled.instate(["disabled"]))
        before = app.x_var.get(); disabled.invoke(); self.assertEqual(app.x_var.get(), before)
        self.assertIn("不适合", app.x_combo.popup_list.tips[age_index].text)
        app.kind_var.set("折线图")
        self.assertIsNone(app.x_combo.popup)
        app.kind_var.set("散点矩阵图"); self.root.update()
        self.assertTrue(app.multi_options.winfo_ismapped() or not app.viz_tab.winfo_ismapped())
        self.assertIsInstance(app.viz_features, CheckFieldList)
        app.viz_features.clear(); app.viz_features.select_all()
        self.assertEqual(app.viz_features.selected(), ["age", "income", "score"])
        self.assertTrue(all(isinstance(b, __import__('tkinter').ttk.Checkbutton) for b in app.viz_features.buttons))
        app.kind_var.set("折线图")
        self.assertIn("category", app.x_combo.reasons)
        self.assertNotIn("age", app.x_combo.reasons)

    def test_target_regression_disabling_all_clear_and_busy(self):
        panel = self.app.model_panel
        panel.target_var.set("category"); panel._select_all()
        self.assertIn("category", panel.features.reasons)
        panel.task_var.set("回归"); panel.target_var.set("income"); panel._select_all()
        self.assertEqual(set(panel.features.selected()), {"age", "score"})
        for col in ("category", "region", "income"):
            self.assertTrue(panel.features.buttons[panel.features.names.index(col)].instate(["disabled"]))
        panel.clear_features.invoke(); self.assertFalse(panel.features.selected())
        self.app.busy = True; self.app._sync_controls()
        self.assertTrue(all(b.instate(["disabled"]) for b in panel.features.buttons))
        self.app.busy = False; self.app._sync_controls()
        self.assertIn("income", panel.features.reasons)

    def test_header_actions_refresh_every_selector_and_table_alignment(self):
        app = self.app
        app._change_headers(lambda: app.session.rename_headers({"age": "自定义年龄"}))
        deadline = __import__("time").monotonic() + 30
        while app.busy:
            self.root.update()
            self.assertLess(__import__("time").monotonic(), deadline)
            __import__("time").sleep(.01)
        self.assertIn("自定义年龄", app.model_panel.features.names)
        self.assertIn("自定义年龄", app.viz_features.names)
        self.assertIn("自定义年龄", app.x_combo["values"])
        app.restore_headers()
        deadline = __import__("time").monotonic() + 30
        while app.busy:
            self.root.update()
            self.assertLess(__import__("time").monotonic(), deadline)
            __import__("time").sleep(.01)
        self.assertIn("age", app.model_panel.features.names)
        self.assertEqual(str(app.data_tree.column("c0", "anchor")), "e")
        self.assertEqual(str(app.data_tree.column("c3", "anchor")), "w")
        self.assertEqual(str(app.data_tree.heading("c0", "anchor")), "center")
        for key in ("ibm_light", "ibm_dark", "warm_light", "warm_dark"):
            app.set_theme(key); self.root.update()
            self.assertEqual(app.viz_features.canvas.cget("bg"), app.colors["canvas"])

    def test_dark_theme_preserves_treemap_contrast_and_figure_legend(self):
        from matplotlib.colors import to_rgba
        app = self.app
        app.set_theme("ibm_dark")
        fig = generate_chart(example(), "treemap", "category", "income", palette="Set2")
        app._theme_figure(fig)
        for label in fig.axes[0].texts:
            self.assertEqual(to_rgba(label.get_color()), to_rgba("#161616"))
        fig = generate_chart(example(), "pairplot", "", features=["age", "income"], hue="category")
        app._theme_figure(fig)
        self.assertTrue(fig.legends)
        for text in fig.legends[0].get_texts():
            self.assertEqual(to_rgba(text.get_color()), to_rgba(app.colors["ink"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
