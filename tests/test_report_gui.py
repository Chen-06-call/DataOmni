"""真实 Tk 报告入口：空状态、取消、后台导出、图/模型及原会话保留。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gc
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from docx import Document
from src.core.file_converter import read_file
from src.core.model_trainer import train_classification
from src.paths import EXAMPLES_DIR, PROJECT_ROOT
from src.ui.main_gui import DataOmniApp


class ReportGuiTests(unittest.TestCase):
    def setUp(self):
        out = PROJECT_ROOT / "草稿" / "report-0.2.0" / "gui-tests"
        out.mkdir(exist_ok=True, parents=True)
        self.temp = tempfile.TemporaryDirectory(dir=out)
        self.folder = Path(self.temp.name)
        self.theme_patch = patch("src.ui.ui_theme.preference_path", return_value=self.folder / "preferences.json")
        self.theme_patch.start()
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.update()

    def tearDown(self):
        self.app.close()
        gc.collect()
        self.theme_patch.stop()
        self.temp.cleanup()
        self.assertFalse(self.errors)

    def wait_job(self):
        deadline = time.monotonic()+30
        while self.app.busy:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        self.root.update()

    def load(self):
        self.app._loaded(read_file(EXAMPLES_DIR / "iris.csv"), "iris.csv")

    def configure_and_export(self):
        self.app.report_button.invoke()
        self.root.update()
        self.assertTrue(self.app.report_config_window.winfo_exists())
        self.app.report_apply_button.invoke()

    def test_no_data_info_and_no_file_dialog(self):
        with patch("src.ui.main_gui.messagebox.showinfo") as info, patch("src.ui.main_gui.filedialog.asksaveasfilename") as dialog:
            self.app.report_button.invoke()
            info.assert_called_once()
            self.assertIn("请先导入数据", info.call_args.args)
            dialog.assert_not_called()
        self.assertFalse(self.app.busy)

    def test_cancel_does_not_start_job_or_change_session(self):
        self.load()
        frame = self.app.session.current
        with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value="") as dialog:
            self.configure_and_export()
        self.assertIs(self.app.session.current, frame)
        self.assertFalse(self.app.busy)
        self.assertRegex(dialog.call_args.kwargs["initialfile"], r"DataOmni_Analysis_Report_\d{8}\.docx")

    def test_word_and_markdown_with_real_figures_and_model_preserve_state(self):
        self.load()
        columns = list(self.app.session.current.columns)
        self.app.kind_var.set("小提琴图")
        self.app.x_var.set(columns[-1])
        self.app.y_var.set(columns[0])
        self.app.draw_chart()
        result = train_classification(self.app.session.current, columns[-1], columns[:-1], "逻辑回归")
        self.app.model_panel._show_result(result)
        self.root.update()
        frame, figure, canvas = self.app.session.current, self.app.figure, self.app.canvas
        for ext in ("docx", "md"):
            output = self.folder / ("report."+ext)
            with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(output)), \
                 patch("src.ui.main_gui.messagebox.showinfo") as info:
                self.configure_and_export()
                self.assertTrue(self.app.busy)
                self.assertTrue(self.app.report_button.instate(["disabled"]))
                self.wait_job()
                info.assert_called_once()
                self.assertIn(str(output), info.call_args.args[1])
            self.assertTrue(output.exists())
            self.assertFalse(self.app.report_button.instate(["disabled"]))
        document = Document(self.folder / "report.docx")
        self.assertEqual(len(document.inline_shapes), 1+len(result.figures))
        text = "\n".join(p.text for p in document.paragraphs)
        self.assertIn("逻辑回归", text)
        self.assertIn("准确率", (self.folder / "report.md").read_text(encoding="utf-8"))
        self.assertIs(self.app.session.current, frame)
        self.assertIs(self.app.figure, figure)
        self.assertIs(self.app.canvas, canvas)
        self.assertIs(self.app.model_panel.result, result)

    def test_failure_restores_buttons_and_original_state(self):
        self.load()
        frame = self.app.session.current
        with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(self.folder / "fail.docx")), \
             patch("src.ui.main_gui.ReportExporter.export", side_effect=PermissionError("文件被占用")), \
             patch("src.ui.main_gui.messagebox.showerror") as error:
            self.configure_and_export()
            self.wait_job()
            error.assert_called_once()
        self.assertIs(self.app.session.current, frame)
        self.assertFalse(self.app.report_button.instate(["disabled"]))
        self.assertIn("文件被占用", self.app.status_var.get())


if __name__ == "__main__":
    unittest.main(verbosity=2)
