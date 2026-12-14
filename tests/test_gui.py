"""真实 Tk 回调验收；仅替换文件选择与消息框，不使用屏幕截图。"""
import gc
import json
import sys
import time
import tkinter as tk
import unittest
import weakref
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_iris, load_diabetes
from src.ui.main_gui import DataOmniApp

OUT = ROOT / "\u8349\u7a3f" / "release-validation" / "gui-output"
OUT.mkdir(parents=True, exist_ok=True)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.errors = []
        self.callback_errors = []
        self.unraisable_errors = []
        self.previous_unraisablehook = sys.unraisablehook
        sys.unraisablehook = lambda event: self.unraisable_errors.append(str(event.exc_value))
        self.root.report_callback_exception = lambda *args: self.callback_errors.append(str(args))
        self.error_patch = patch("tkinter.messagebox.showerror", side_effect=lambda *a, **k: self.errors.append(a))
        self.error_patch.start()
        self.app = DataOmniApp(self.root)
        self.panel = self.app.model_panel
        self.root.update()

    def tearDown(self):
        try:
            self.wait_job()
            self.assertFalse(self.callback_errors, self.callback_errors)
        finally:
            self.app.close()
            gc.collect()
            self.error_patch.stop()
            sys.unraisablehook = self.previous_unraisablehook
        self.assertFalse(self.unraisable_errors, self.unraisable_errors)

    def wait_job(self):
        deadline = time.monotonic() + 90
        while self.app.busy:
            self.root.update()
            if time.monotonic() > deadline:
                self.fail("后台任务超过 90 秒")
            time.sleep(.01)
        self.root.update()

    def configure_model(self, task, algorithm, data):
        self.app._loaded(data, "离线公开数据集")
        self.app.tabs.select(self.app.model_tab)
        self.panel.task_var.set(task)
        self.panel.algorithm_var.set(algorithm)
        self.panel.target_var.set("target")
        self.panel._select_all()
        if task == "聚类":
            self.panel.features.selection_clear(list(data.columns).index("target"))
        self.root.update()

    def test_01_five_algorithms_and_all_exports(self):
        cases = [("回归", "线性回归"), ("回归", "随机森林回归"),
                 ("分类", "逻辑回归"), ("分类", "随机森林分类"), ("聚类", "K-Means")]
        for task, algorithm in cases:
            with self.subTest(algorithm=algorithm):
                data = (load_diabetes if task == "回归" else load_iris)(as_frame=True).frame
                self.configure_model(task, algorithm, data)
                before = data.copy(deep=True)
                self.panel.start()
                self.assertTrue(self.app.busy)
                self.assertTrue(self.panel.start_button.instate(["disabled"]))
                self.wait_job()
                self.assertFalse(self.errors, self.errors)
                self.assertIsNotNone(self.panel.result)
                self.assertTrue(self.panel.metric_tree.get_children())
                assert_frame_equal(self.app.session.current, before)
                # 每张图反复切换，确认 Figure 没被清空。
                for _ in range(2):
                    for name in self.panel.result.figures:
                        self.panel.figure_var.set(name)
                        self.panel._show_figure()
                        self.root.update()
                        self.assertTrue(self.panel.figure.axes)
                for suffix in ("csv", "xlsx"):
                    for method, kind in ((self.panel.export_metrics, "metrics"),
                                         (self.panel.export_predictions, "predictions")):
                        target = OUT / f"{algorithm}-{kind}.{suffix}"
                        with patch.object(self.panel, "_save_dialog", return_value=str(target)):
                            method()
                            self.wait_job()
                        frame = (pd.read_csv if suffix == "csv" else pd.read_excel)(target)
                        self.assertGreater(len(frame), 0)
                for fmt in ("PNG", "JPG", "SVG"):
                    directory = OUT / algorithm / fmt
                    directory.mkdir(parents=True, exist_ok=True)
                    self.panel.format_var.set(fmt)
                    live_canvas = self.panel.canvas
                    with patch("src.ui.model_gui.filedialog.askdirectory", return_value=str(directory)):
                        self.panel.save_figures()
                        self.wait_job()
                    self.assertIs(self.panel.canvas, live_canvas)
                    self.panel.canvas.draw()
                    paths = list(directory.glob("*." + fmt.lower()))
                    self.assertEqual(len(paths), len(self.panel.result.figures))
                    self.assertTrue(all(p.stat().st_size > 1000 for p in paths))
                self.assertFalse(self.errors, self.errors)

    def test_02_responsive_worker_and_failure_state(self):
        self.configure_model("分类", "逻辑回归", load_iris(as_frame=True).frame)
        self.panel.start()
        self.wait_job()
        self.assertIsNotNone(self.panel.result)
        beats = []
        def beat():
            beats.append(time.monotonic())
            if self.app.busy:
                self.root.after(20, beat)
        def fail(*args, **kwargs):
            time.sleep(.4)
            raise ValueError("验收：模拟后台输入校验失败")
        with patch("src.ui.model_gui.trainer.train_classification", side_effect=fail):
            self.panel.start()
            self.root.after(10, beat)
            self.wait_job()
        self.assertGreaterEqual(len(beats), 5)
        self.assertIsNone(self.panel.result)
        self.assertIn("建模失败", self.panel.note_var.get())
        self.assertTrue(self.panel.save_figures_button.instate(["disabled"]))
        self.assertTrue(self.errors)
        self.assertTrue(self.panel.start_button.instate(["!disabled"]))

    def test_03_target_exclusion_and_input_errors(self):
        self.configure_model("分类", "逻辑回归", load_iris(as_frame=True).frame)
        self.panel.target_var.set(self.panel.features.get(0))
        self.assertNotIn(0, self.panel.features.curselection())
        self.panel.ratio_var.set("无效")
        self.app.guard(self.panel.start)
        self.assertTrue(self.errors)
        self.assertFalse(self.app.busy)
        self.panel.task_var.set("聚类")
        self.assertTrue(self.panel.target_combo.instate(["disabled"]))
        self.assertTrue(self.panel.k_spin.instate(["!disabled"]))

    def test_04_stage1_import_clean_chart_and_invalidation(self):
        self.configure_model("分类", "逻辑回归", load_iris(as_frame=True).frame)
        self.panel.start()
        self.wait_job()
        self.app.deduplicate()
        self.wait_job()
        self.assertIsNone(self.panel.result)
        self.app.undo()
        self.assertEqual(len(self.app.session.current), 150)
        data = pd.DataFrame({"数值": [1., None, 3., 3.], "另一数值": [4., 5., 6., 6.], "分类": ["甲", "乙", "甲", "甲"]})
        for suffix in ("csv", "xlsx"):
            source = OUT / ("导入." + suffix)
            if suffix == "csv":
                data.to_csv(source, index=False)
            else:
                data.to_excel(source, index=False)
            self.app.load_path(source)
            self.wait_job()
            self.assertEqual(len(self.app.session.current), 4)
        self.app.fields.selection_clear(0, "end")
        self.app.fields.selection_set(0)
        self.app.missing_var.set("均值填充")
        self.app.clean_missing()
        self.wait_job()
        self.assertEqual(self.app.session.current["数值"].isna().sum(), 0)
        self.app.encode_var.set("归一化 [0, 1]")
        self.app.encode()
        self.wait_job()
        self.assertEqual(self.app.session.current["数值"].min(), 0)
        for kind in ("饼图", "柱状图", "直方图", "箱线图", "散点图"):
            self.app.kind_var.set(kind)
            self.app.x_var.set("分类" if kind in ("饼图", "柱状图") else "数值")
            self.app.y_var.set("另一数值")
            self.app.draw_chart()
            self.root.update()
            target = OUT / ("基础-" + kind + ".png")
            with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(target)):
                self.app.save_figure()
                self.wait_job()
            self.assertGreater(target.stat().st_size, 1000)
        self.assertFalse(self.errors, self.errors)

    def test_08_stage3_optimization_workflow(self):
        from unittest.mock import patch as mock_patch
        data = pd.DataFrame({"数值": [1., None, 3., 3.], "另一个数值": [4., 5., 6., 6.],
                             "类别": ["甲", "乙", "甲", "甲"]})
        self.app._loaded(data, "第三阶段回归样本")
        self.assertEqual(len(self.app.quality_compare_tree.get_children()), 6)
        self.app.fields.selection_clear(0, "end")
        self.app.fields.selection_set(1)
        self.app.deduplicate()
        self.wait_job()
        self.assertEqual(len(self.app.session.operation_records), 1)
        self.assertEqual(len(self.app.operation_tree.get_children()), 1)
        self.assertEqual(len(self.app.session.current), 3)
        self.assertTrue(self.app.undo_button.instate(["!disabled"]))
        self.app.undo()
        self.assertEqual(len(self.app.session.current), 4)
        self.assertIsNone(self.app.session.previous)
        self.assertEqual(len(self.app.operation_tree.get_children()), 2)

        for suffix in ("csv", "txt"):
            target = OUT / ("清洗日志." + suffix)
            with mock_patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(target)):
                self.app.export_clean_log()
                self.wait_job()
            self.assertGreater(target.stat().st_size, 20)
            if suffix == "csv":
                self.assertIn("操作类型", pd.read_csv(target).columns)
            else:
                self.assertIn("撤销上一步清洗", target.read_text(encoding="utf-8"))

        self.app.kind_var.set("散点图")
        self.app.x_var.set("数值")
        self.app.y_var.set("另一个数值")
        self.app.draw_chart()
        self.app.chart_title_var.set("第三阶段样式验收")
        self.app.chart_xlabel_var.set("横轴说明")
        self.app.chart_ylabel_var.set("纵轴说明")
        self.app.chart_palette_var.set("viridis")
        self.app._preview_chart()
        self.assertEqual(self.app.figure.axes[0].get_title(loc="left"), "第三阶段样式验收")
        self.assertEqual(self.app.figure.axes[0].get_xlabel(), "横轴说明")
        for suffix in ("png", "jpg", "svg"):
            target = OUT / ("高清样式." + suffix)
            with mock_patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(target)):
                self.app.chart_dpi_var.set("450")
                self.app.save_figure()
                self.wait_job()
            self.assertGreater(target.stat().st_size, 1000)

        from src.core.optimization_support import summarize_quality
        metrics = summarize_quality(self.app.session.current)
        self.assertEqual(metrics["缺失值数量"], 1)
        with mock_patch("src.core.optimization_support.platform.system", return_value="Linux"):
            self.app.copy_chart()
            self.wait_job()
        self.assertTrue(self.errors)

    def test_05_txt_preview_export_and_full_import(self):
        source = OUT / "转换输入.txt"
        data = pd.DataFrame({"姓名": ["样本" + str(i) for i in range(15)], "数值": range(15)})
        data.to_csv(source, sep=";", index=False, encoding="gbk")
        self.app.open_txt()
        dlg = self.app.txt_window
        dlg.path.set(str(source))
        dlg.preview()
        self.wait_job()
        self.assertEqual(len(dlg.tree.get_children()), 10)
        self.assertIsNotNone(dlg.preview_signature)
        for suffix in ("csv", "xlsx"):
            target = OUT / ("TXT完整转换." + suffix)
            with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(target)):
                dlg.export()
                self.wait_job()
            self.assertEqual(len((pd.read_csv if suffix == "csv" else pd.read_excel)(target)), 15)
        dlg.sep.set("分号")
        self.assertIsNone(dlg.preview_signature)
        self.assertTrue(dlg.accept_button.instate(["disabled"]))
        dlg.preview()
        self.wait_job()
        dlg.accept()
        self.wait_job()
        self.assertEqual(len(self.app.session.current), 15)
        self.assertFalse(self.errors, self.errors)

    def test_06_two_window_sizes_control_bounds(self):
        self.configure_model("分类", "逻辑回归", load_iris(as_frame=True).frame)
        self.panel.note_var.set("建模说明与导出说明。" * 80)
        records = []
        for geometry in ("1280x840", "1040x700"):
            self.root.state("normal")
            self.root.geometry(geometry)
            self.root.update()
            x0, y0 = self.root.winfo_rootx(), self.root.winfo_rooty()
            width, height = self.root.winfo_width(), self.root.winfo_height()
            for name in ("task_combo", "algorithm_combo", "target_combo", "features", "start_button",
                         "export_metric_button", "export_prediction_button", "save_figures_button", "format_combo",
                         "note_text", "chart_frame", "figure_combo"):
                widget = getattr(self.panel, name)
                x, y = widget.winfo_rootx() - x0, widget.winfo_rooty() - y0
                w, h = widget.winfo_width(), widget.winfo_height()
                records.append(dict(size=geometry, control=name, x=x, y=y, width=w, height=h))
                self.assertTrue(widget.winfo_ismapped(), (geometry, name))
                self.assertGreater(w, 10)
                self.assertGreater(h, 10)
                if name == "features":
                    self.assertGreaterEqual(h, 50)
                if name == "chart_frame":
                    self.assertGreaterEqual(h, 100)
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x + w, width, (geometry, name, x, w, width))
                self.assertLessEqual(y + h, height, (geometry, name, y, h, height))
        (OUT / "control-bounds.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_07_destroyed_canvas_collected_before_worker(self):
        self.configure_model("分类", "逻辑回归", load_iris(as_frame=True).frame)
        self.panel.start()
        self.wait_job()
        gc.collect()
        gc.disable()
        try:
            previous_canvas = weakref.ref(self.panel.canvas)
            self.panel._show_figure()
            self.root.update()
            # 1.10.0 reuses a live same-figure canvas; explicit invalidation must
            # still release it before launching a worker.
            self.assertIs(previous_canvas(), self.panel.canvas)
            self.panel._clear_figure()
            collected = []
            def collect_in_worker():
                gc.collect()
                return previous_canvas() is None
            self.app.run_job("验收后台回收", collect_in_worker, collected.append)
            self.wait_job()
            self.assertEqual(collected, [True])
            self.assertFalse(self.unraisable_errors, self.unraisable_errors)
        finally:
            gc.enable()


if __name__ == "__main__":
    unittest.main(verbosity=2)
