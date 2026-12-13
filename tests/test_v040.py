"""0.4.0 精准更新结论、同测试集对比及真实 Tk 模式/导出验收。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_iris, load_diabetes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from docx import Document
from src.core import updater, model_trainer as trainer
from src.core.data_session import DataSession
from src.core.report_exporter import ReportExporter
from src.ui.main_gui import DataOmniApp
from src.version import __version__
from build import manifest
from tests.update_fixtures import release_response


def response(version=None, payload=None):
    data = dict(manifest(), version=version or __version__)
    return release_response(payload if payload is not None else json.dumps(data).encode())


class UpdateStatusTests(unittest.TestCase):
    def test_new_same_older_and_timeout(self):
        for remote, status in (("0.4.1", "update_available"), ("0.4.0", "latest"), ("0.3.0", "remote_older")):
            with self.subTest(remote=remote), patch("src.core.updater.requests.Session.get", return_value=response(remote)) as check:
                result = updater.check_update_status("0.4.0", timeout=2)
                self.assertEqual(result.status, status)
                self.assertEqual(result.info.version, remote)
                self.assertEqual(check.call_args.kwargs["timeout"], (2, 2))

    def test_error_is_distinct_from_latest(self):
        for error in (TimeoutError("offline"), OSError("DNS failure")):
            with patch("src.core.updater.requests.Session.get", side_effect=error):
                result = updater.check_update_status()
                self.assertEqual(result.status, "error")
                self.assertIsNone(result.info)
                self.assertTrue(result.error)
        with patch("src.core.updater.requests.Session.get", return_value=response(payload=b"bad JSON")):
            self.assertEqual(updater.check_update_status().status, "error")


class ComparisonTests(unittest.TestCase):
    def test_regression_same_split_precise_metrics_and_no_mutation(self):
        data = load_diabetes(as_frame=True).frame.iloc[:120].copy()
        before = data.copy()
        result = trainer.train_models(data, "target", list(data.columns[:3]), ["线性回归", "随机森林回归"], "回归", .3, 17)
        self.assertIsInstance(result, trainer.ModelComparisonResult)
        self.assertEqual(list(result.metrics["模型"]), ["线性回归", "随机森林回归"])
        self.assertTrue({"R²", "RMSE", "MAE", "MSE"}.issubset(result.metrics.columns))
        predictions = list(result.models.values())
        self.assertEqual(predictions[0].predictions["当前数据行号"].tolist(), predictions[1].predictions["当前数据行号"].tolist())
        for row, model in zip(result.metrics.to_dict("records"), predictions):
            values = dict(zip(model.metrics["指标"], model.metrics["数值"]))
            self.assertAlmostEqual(row["RMSE"], values["RMSE"])
            self.assertAlmostEqual(row["R²"], values["R²"])
        self.assertEqual(set(result.predictions["模型"]), set(result.models))
        FigureCanvasAgg(result.figures["多模型指标对比"]).draw()
        assert_frame_equal(data, before)

    def test_classification_with_missing_targets_and_identical_labels(self):
        data = load_iris(as_frame=True).frame.copy()
        data.loc[0, "target"] = np.nan
        result = trainer.train_models(data, "target", list(data.columns[:-1]), ["逻辑回归", "随机森林分类"], "分类", .25)
        self.assertEqual(len(result.metrics), 2)
        self.assertTrue({"准确率", "精确率", "召回率", "F1"}.issubset(result.metrics.columns))
        self.assertEqual(result.metrics["测试集样本数"].nunique(), 1)
        first, second = result.models.values()
        self.assertEqual(first.predictions["当前数据行号"].tolist(), second.predictions["当前数据行号"].tolist())
        self.assertEqual(first.predictions["真实标签"].tolist(), second.predictions["真实标签"].tolist())
        self.assertNotIn(1, first.predictions["当前数据行号"].tolist())
        self.assertTrue(any("缺失" in note for note in result.notes))

    def test_bad_algorithms_and_leakage_rejected_before_fit(self):
        data = load_iris(as_frame=True).frame
        for algorithms, task in (([], "回归"), (["线性回归"], "回归"), (["线性回归"]*2, "回归"),
                                 (["线性回归", "逻辑回归"], "回归"), (["K-Means", "线性回归"], "聚类")):
            with self.subTest(algorithms=algorithms), patch.object(trainer, "train_regression") as train:
                with self.assertRaises(ValueError): trainer.train_models(data, "target", [data.columns[0]], algorithms, task)
                train.assert_not_called()
        with self.assertRaises(ValueError):
            trainer.train_models(data, "target", ["target"], ["逻辑回归", "随机森林分类"], "分类")

    def test_failure_does_not_return_partial_result(self):
        data = load_diabetes(as_frame=True).frame.iloc[:80]
        original = trainer.train_regression
        created = []
        def train(*args):
            if created: raise ValueError("模拟第二模型训练失败")
            result = original(*args); created.append(result); return result
        with patch.object(trainer, "train_regression", side_effect=train):
            with self.assertRaisesRegex(ValueError, "第二模型"):
                trainer.train_models(data, "target", list(data.columns[:2]), ["线性回归", "随机森林回归"])
        self.assertTrue(all(not figure.axes for figure in created[0].figures.values()))

    def test_exports_and_report_use_existing_result_interfaces(self):
        data = load_iris(as_frame=True).frame
        result = trainer.train_models(data, "target", list(data.columns[:-1]), ["逻辑回归", "随机森林分类"], "分类")
        session = DataSession(); session.load(data, "公开 Iris")
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for ext in ("csv", "xlsx"):
                path = trainer.export_metrics(result, folder/("comparison."+ext))
                table = pd.read_csv(path) if ext == "csv" else pd.read_excel(path)
                self.assertEqual(len(table), 2)
                self.assertIn("模型", table)
                self.assertIn("F1", table)
                self.assertTrue((table["算法"] == "多模型对比").all())
                trainer.export_predictions(result, folder/("predictions."+ext))
            paths = []
            for ext in ("png", "jpg", "svg"):
                paths += trainer.export_figures(result, folder/ext, ext)
            report = ReportExporter(session, chart_paths=[paths[0]], model_result=result)
            docx = report.export(folder/"report.docx")
            md = report.export(folder/"report.md")
            self.assertEqual(len(Document(docx).inline_shapes), 1)
            self.assertIn("随机森林分类", md.read_text(encoding="utf-8"))

    def test_constant_regression_target_chart_marks_undefined(self):
        data = pd.DataFrame({"x": np.arange(30), "y": np.ones(30)})
        result = trainer.train_models(data, "y", ["x"], ["线性回归", "随机森林回归"])
        self.assertTrue(result.metrics["R²"].isna().all())
        self.assertTrue(any("无定义" in text.get_text() for text in result.figures["多模型指标对比"].axes[0].texts))


class ComparisonGuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk(); self.errors = []
        self.root.report_callback_exception = lambda *a: self.errors.append(str(a))
        with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
            self.app = DataOmniApp(self.root, ui_scale=1)
        self.panel = self.app.model_panel
        self.root.update()

    def tearDown(self):
        self.app.close(); self.assertFalse(self.errors)

    def wait(self, predicate):
        deadline = time.monotonic()+30
        while predicate():
            self.root.update(); time.sleep(.01); self.assertLess(time.monotonic(), deadline)
        self.root.update()

    def test_precise_settings_latest_error_and_newer(self):
        self.app.open_settings(); settings = self.app.settings_frame
        for remote, text in ((__version__, f"当前已是最新版本 (v{__version__})"), ("0.0.0", "高于远端"), ("9.0.0", "发现新版本")):
            with patch("src.core.updater.requests.Session.get", return_value=response(remote)):
                settings.check_button.invoke(); self.wait(lambda: settings.checking)
            self.assertIn(text, settings.update_message.get())
            self.assertEqual(settings.download_button.winfo_ismapped(), remote == "9.0.0")
        with patch("src.core.updater.requests.Session.get", side_effect=TimeoutError()):
            settings.check_button.invoke(); self.wait(lambda: settings.checking)
        self.assertEqual(settings.update_message.get(), "检查更新失败，请检查网络连接")
        self.assertFalse(settings.download_button.winfo_ismapped())

    def test_modes_checkboxes_and_algorithms_follow_task(self):
        self.app._loaded(load_iris(as_frame=True).frame, "Iris")
        self.app.tabs.select(self.app.model_tab)
        panel = self.panel; panel.mode_var.set("多模型对比"); self.root.update()
        self.assertTrue(panel.algorithm_checks.winfo_ismapped())
        self.assertFalse(panel.algorithm_combo.winfo_ismapped())
        self.assertEqual(set(panel.algorithm_checks.selected()), {"逻辑回归", "随机森林分类"})
        self.assertTrue(panel.algorithm_checks.buttons[panel.algorithm_checks.names.index("线性回归")].instate(["disabled"]))
        panel.task_var.set("回归")
        self.assertEqual(set(panel.algorithm_checks.selected()), {"线性回归", "随机森林回归"})
        self.assertTrue(panel.algorithm_checks.buttons[panel.algorithm_checks.names.index("逻辑回归")].instate(["disabled"]))
        panel.task_var.set("聚类")
        self.assertEqual(panel.mode_var.get(), "单模型训练")
        self.assertNotIn("多模型对比", panel.mode_combo["values"])

    def test_training_busy_exports_and_single_mode_still_work(self):
        data = load_iris(as_frame=True).frame
        self.app._loaded(data, "Iris"); panel = self.panel
        panel.target_var.set("target"); panel._select_all(); panel.mode_var.set("多模型对比")
        before = self.app.session.current
        panel.start(); self.assertTrue(self.app.busy)
        self.assertTrue(panel.mode_combo.instate(["disabled"]))
        self.wait(lambda: self.app.busy)
        self.assertEqual(len(panel.metric_tree.get_children()), 2)
        self.assertIsInstance(panel.result, trainer.ModelComparisonResult)
        self.assertIs(self.app.session.current, before)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"table.xlsx"
            with patch("src.ui.model_gui.filedialog.asksaveasfilename", return_value=str(path)):
                panel.export_metric_button.invoke(); self.wait(lambda: self.app.busy)
            self.assertEqual(len(pd.read_excel(path)), 2)
            with patch("src.ui.model_gui.filedialog.askdirectory", return_value=directory):
                panel.save_figures_button.invoke(); self.wait(lambda: self.app.busy)
            self.assertTrue((Path(directory)/"多模型指标对比.png").exists())
        result = panel.result
        panel.mode_var.set("单模型训练")
        self.assertIs(panel.result, result)
        panel.start(); self.wait(lambda: self.app.busy)
        self.assertNotIsInstance(panel.result, trainer.ModelComparisonResult)

    def test_empty_algorithm_selection_fails_without_worker(self):
        self.app._loaded(load_iris(as_frame=True).frame, "Iris")
        self.panel.mode_var.set("多模型对比"); self.panel.algorithm_checks.clear()
        with self.assertRaisesRegex(ValueError, "两个"):
            self.panel.start()
        self.assertFalse(self.app.busy)

    def test_comparison_minimum_viewport_and_dpi_scales(self):
        panel = self.panel
        self.app._loaded(load_iris(as_frame=True).frame, "Iris")
        self.app.tabs.select(self.app.model_tab); panel.mode_var.set("多模型对比")
        for geometry in ("1040x700", "1120x760", "1440x900", "1920x1080"):
            self.root.state("normal")
            self.root.geometry(geometry); self.root.update()
            self.assertGreaterEqual(panel.features.winfo_height(), 50)
            for widget in (panel.mode_combo, panel.algorithm_checks, panel.features, panel.start_button, panel.result_canvas):
                self.assertTrue(widget.winfo_ismapped())
                self.assertLessEqual(widget.winfo_rootx()+widget.winfo_width(), self.root.winfo_rootx()+self.root.winfo_width())
                self.assertLessEqual(widget.winfo_rooty()+widget.winfo_height(), self.root.winfo_rooty()+self.root.winfo_height())
            if geometry == "1040x700": self.assertTrue(panel.result_scroll.winfo_ismapped())
            if geometry == "1440x900": self.assertFalse(panel.result_scroll.winfo_ismapped())
        for scale in (1.25, 1.5):
            self.app.close(); self.root = tk.Tk()
            with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
                self.app = DataOmniApp(self.root, ui_scale=scale)
            self.app._loaded(load_iris(as_frame=True).frame, "Iris")
            panel = self.app.model_panel; self.app.tabs.select(self.app.model_tab)
            panel.mode_var.set("多模型对比")
            self.root.state("normal")
            self.root.geometry(f"{self.app.px(1040)}x{self.app.px(700)}"); self.root.update()
            self.assertGreaterEqual(panel.features.winfo_height(), self.app.px(50))

    def test_comparison_busy_error_restores_controls_and_clears_stale_result(self):
        self.app._loaded(load_iris(as_frame=True).frame, "Iris")
        panel = self.panel; panel.target_var.set("target"); panel._select_all()
        panel.mode_var.set("多模型对比")
        with patch.object(trainer, "train_models", side_effect=ValueError("模拟对比失败")), patch.object(self.app, "error") as error:
            panel.start(); self.wait(lambda: self.app.busy)
            error.assert_called_once()
        self.assertIsNone(panel.result)
        self.assertFalse(panel.start_button.instate(["disabled"]))
        self.assertIn("失败", panel.note_var.get())
        self.assertTrue(panel.export_metric_button.instate(["disabled"]))


if __name__ == "__main__": unittest.main(verbosity=2)
