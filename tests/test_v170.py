"""1.7.0 离线 Plotly 看板与 SnowNLP 情感分析回归。"""
from pathlib import Path
import sys, tempfile, unittest, tkinter as tk, time, gc
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pandas.testing import assert_frame_equal
from src.core.chart_generator import generate_interactive_dashboard
from src.core.data_cleaner import analyze_sentiment
from src.ui.main_gui import DataOmniApp


def frame():
    return pd.DataFrame({"类型": ["A", "A", "B", "C"], "值1": [1., 2., 3., 4.],
                         "值2": [4., 3., 2., 1.], "评论": ["这个产品很好，喜欢", "体验不错满意", "质量很差失望", "一般般"]})


class CoreTests(unittest.TestCase):
    def test_dashboard_offline_four_panels_and_input(self):
        data = frame(); before = data.copy(deep=True)
        with tempfile.TemporaryDirectory() as folder, patch("webbrowser.open") as opened:
            path = generate_interactive_dashboard(data, {"output": Path(folder) / "dashboard.html", "open_browser": True})
            self.assertTrue(path.is_file()); self.assertGreater(path.stat().st_size, 100000)
            html = path.read_text(encoding="utf-8")
            self.assertTrue("plotly" in html.lower()); self.assertTrue("\\u5206\\u7c7b\\u9891\\u6b21" in html); self.assertTrue("\\u591a\\u7ef4\\u6563\\u70b9" in html)
            self.assertEqual(opened.call_count, 1); assert_frame_equal(data, before)

    def test_dashboard_dark_explicit_fields_and_invalid(self):
        with tempfile.TemporaryDirectory() as folder:
            path = generate_interactive_dashboard(frame(), {"output": Path(folder) / "dark.html", "open_browser": False,
                                                               "template": "plotly_dark", "category": "类型", "value": "值1",
                                                               "x": "值1", "y": "值2", "time": "类型"})
            self.assertTrue(path.is_file())
        with self.assertRaises(ValueError): generate_interactive_dashboard(frame()[["评论"]], {"open_browser": False})

    def test_sentiment_scores_labels_counts_and_input(self):
        data = frame(); before = data.copy(deep=True)
        result, counts = analyze_sentiment(data, "评论")
        self.assertIn("Sentiment_Score", result); self.assertIn("Sentiment_Label", result)
        self.assertTrue(result.Sentiment_Score.dropna().between(0, 1).all())
        self.assertEqual(int(counts.sum()), len(data)); self.assertEqual(set(result.Sentiment_Label), {"正向", "负向", "中性"})
        assert_frame_equal(data, before)

    def test_sentiment_invalid_column_and_empty_text(self):
        with self.assertRaises(ValueError): analyze_sentiment(frame(), "missing")
        result, counts = analyze_sentiment(pd.DataFrame({"text": [None, ""]}), "text")
        self.assertTrue(result.Sentiment_Score.isna().all()); self.assertEqual(int(counts["中性"]), 2)

    def test_threshold_boundaries_and_nontext(self):
        from types import SimpleNamespace
        with patch("snownlp.SnowNLP", side_effect=[SimpleNamespace(sentiments=s) for s in (.39, .4, .6, .61)]):
            result, counts = analyze_sentiment(pd.DataFrame({"text": ["甲", "乙", "丙", "丁", None, 123]}), "text")
        self.assertEqual(result.Sentiment_Label.tolist(), ["负向", "中性", "中性", "正向", "中性", "中性"])
        self.assertTrue(result.Sentiment_Score.iloc[4:].isna().all())

    def test_sentiment_collisions_types_and_failure_atomic(self):
        for source in (frame().assign(Sentiment_Score=0), pd.DataFrame({"评论": [1, 2]})):
            with self.assertRaises(ValueError): analyze_sentiment(source, "评论")
        source = frame(); before = source.copy(deep=True)
        with patch("snownlp.SnowNLP", side_effect=RuntimeError("bad text")), self.assertRaisesRegex(ValueError, "第 1 行"):
            analyze_sentiment(source, "评论")
        assert_frame_equal(source, before)

    def test_numeric_only_same_field_and_missing_values(self):
        with tempfile.TemporaryDirectory() as folder:
            data = pd.DataFrame({"single": [1., float('inf'), 3., None]})
            path = generate_interactive_dashboard(data, {"output": Path(folder)/"single.html", "open_browser": False})
            html = path.read_text(encoding="utf-8")
            self.assertTrue("全表 4 行" in html and "2 个有限值" in html)
            with self.assertRaisesRegex(ValueError, "有限数值"):
                generate_interactive_dashboard(data.assign(single=float('nan')), {"open_browser": False})

    def test_html_escaped_and_no_remote_script(self):
        import re
        with tempfile.TemporaryDirectory() as folder:
            data = frame(); data.loc[0, "类型"] = "<script>alert(1)</script>"
            path = generate_interactive_dashboard(data, {"output": Path(folder)/"safe.html", "open_browser": False})
            text = path.read_text(encoding="utf-8")
            self.assertFalse(re.search(r'<script[^>]+src=', text))
            self.assertFalse("<script>alert(1)</script>" in text)
            with patch("webbrowser.open", return_value=False), self.assertRaisesRegex(ValueError, "已保存"):
                generate_interactive_dashboard(frame(), {"output": Path(folder)/"browser.html"})

    def test_large_high_cardinality_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            data = pd.DataFrame({"分类": [str(i) for i in range(10020)], "x": range(10020), "y": range(10020)})
            path = generate_interactive_dashboard(data, {"output": Path(folder)/"large.html", "open_browser": False})
            text = path.read_text(encoding="utf-8")
            self.assertTrue("前 20 类" in text and "10,000/10,020" in text)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.pref = patch("src.ui.ui_theme.preference_path", return_value=Path(self.temp.name) / "preferences.json"); self.pref.start()
        self.root = tk.Tk(); self.root.state("normal"); self.root.geometry("1440x900")
        self.app = DataOmniApp(self.root, ui_scale=1); self.app._loaded(frame(), "sentiment.csv"); self.root.update(); self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
    def wait(self):
        end = time.monotonic() + 35
        while self.app.busy: self.root.update(); time.sleep(.01); self.assertLess(time.monotonic(), end)
        self.root.update()
    def tearDown(self):
        self.wait(); self.app.close(); gc.collect(); self.pref.stop(); self.temp.cleanup(); self.assertFalse(self.errors, self.errors)
    def test_sentiment_dialog_async_commit_undo_and_chart(self):
        self.app.open_sentiment_dialog(); dialog = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        # 文本选择窗口只有一个 Combobox；自动选择“评论”。
        combo = next(w for w in dialog.winfo_children()[0].winfo_children() if w.winfo_class() == "TCombobox")
        combo.set("评论"); buttons = [w for w in dialog.winfo_children()[0].winfo_children() if w.winfo_class() == "TButton"]
        buttons[0].invoke(); self.assertTrue(self.app.busy); self.wait()
        self.assertIn("Sentiment_Label", self.app.session.current); self.assertIn("情感分析完成", self.app.status_var.get()); self.assertIsNotNone(self.app.figure)
        self.app.undo(); self.wait(); self.assertNotIn("Sentiment_Label", self.app.session.current)
    def test_dashboard_button_async_and_browser(self):
        with patch("src.core.interactive_dashboard.webbrowser.open", return_value=True) as opened:
            self.app.generate_dashboard(); self.assertTrue(self.app.busy); self.wait(); self.assertEqual(opened.call_count, 1)
        self.assertIn("交互看板已生成", self.app.status_var.get())

    def test_no_data_and_no_text_errors(self):
        self.app.session.current = None
        with self.assertRaisesRegex(ValueError, "请先导入"): self.app.generate_dashboard()
        with self.assertRaisesRegex(ValueError, "请先导入"): self.app.open_sentiment_dialog()
        self.app._loaded(pd.DataFrame({"number": [1, 2]}), "numeric")
        with self.assertRaisesRegex(ValueError, "没有可分析的文本"): self.app.open_sentiment_dialog()

    def test_dashboard_failure_recovers_controls_without_changes(self):
        self.app._loaded(frame()[["评论"]], "only text"); before = self.app.session.current.copy(deep=True)
        with patch("src.ui.main_gui.messagebox.showerror") as error:
            self.app.generate_dashboard(); self.wait(); self.assertIn("至少需要一个数值", str(error.call_args))
        assert_frame_equal(before, self.app.session.current)
        self.assertEqual(str(self.app.dashboard_button['state']), 'normal')


if __name__ == "__main__": unittest.main()
