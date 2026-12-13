"""0.5.0 API/系统代理/重试、词频/字体和真实 Tk 词云回归。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
import requests
import numpy as np
import pandas as pd
from pandas.testing import assert_series_equal, assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PIL import Image
from fontTools.ttLib import TTFont
from src.core import updater
from src.core.text_analysis import analyze_text, text_columns
from src.core.chart_generator import generate_wordcloud, generate_chart, save_chart
from src.ui.main_gui import DataOmniApp
from src.paths import WORDCLOUD_FONT, EXAMPLES_DIR
from src.core.file_converter import read_file
from src.version import __version__, DOWNLOAD_URL
from tests.update_fixtures import release_response


def api(**changes):
    data = {"tag_name": "v"+__version__, "body": "版本说明", "published_at": "2026-12-12T00:00:00Z",
            "assets": [{"name": "DataOmni-Setup.exe", "browser_download_url": DOWNLOAD_URL}],
            "draft": False, "prerelease": False}
    data.update(changes)
    return json.dumps(data, ensure_ascii=False).encode()


class ReleaseApiTests(unittest.TestCase):
    def test_release_tag_body_assets_and_primary_installer(self):
        data = json.loads(api())
        data["assets"].insert(0, {"name": "DataOmni.exe", "browser_download_url": DOWNLOAD_URL.replace("DataOmni-Setup", "DataOmni")})
        result = updater.parse_release(json.dumps(data).encode())
        self.assertEqual(result.version, __version__)
        self.assertEqual(result.download_url, DOWNLOAD_URL)
        self.assertEqual(result.update_time, "2026-12-12")
        self.assertEqual(result.release_notes, "版本说明")
        fallback = updater.parse_release(api(assets=data["assets"][:1], body=None))
        self.assertTrue(fallback.download_url.endswith("DataOmni.exe"))

    def test_invalid_releases_and_untrusted_assets(self):
        cases = [api(tag_name="v1.0"), api(tag_name="v1.0.0-rc1"), api(draft=True), api(prerelease=True),
                 api(assets=[]), api(assets={}), b"[]", b"bad", b"x"*(updater.MAX_API_BYTES+1),
                 api(assets=[{"name": "DataOmni-Setup.exe", "browser_download_url": "https://evil.test/x.exe"}])]
        for payload in cases:
            with self.subTest(payload=payload[:60]), self.assertRaises((ValueError, TypeError)):
                updater.parse_release(payload)

    def test_timeout_retry_twice_and_apply_proxy(self):
        proxy = {"http": "http://127.0.0.1:8899", "https": "http://127.0.0.1:8899"}
        with patch.object(updater, "windows_proxies", return_value=proxy), patch.object(updater.time, "sleep"), \
             patch("src.core.updater.requests.Session.get", side_effect=[requests.Timeout(), requests.Timeout(), release_response(api())]) as get:
            result = updater.check_update_status()
        self.assertEqual(result.status, "latest"); self.assertEqual(result.attempts, 3)
        self.assertEqual(get.call_count, 3)
        for call in get.call_args_list:
            self.assertEqual(call.args[0], updater.UPDATE_URL)
            self.assertEqual(call.kwargs["proxies"], proxy)
            self.assertTrue(call.kwargs["verify"])
            self.assertEqual(call.kwargs["timeout"], (3, 5))

    def test_tls_fallback_is_local_to_certificate_failure(self):
        with patch.object(updater.time, "sleep"), patch("src.core.updater.requests.Session.get", side_effect=[requests.exceptions.SSLError(), release_response(api())]) as get:
            result = updater.check_update_status()
        self.assertEqual(result.status, "latest"); self.assertTrue(result.tls_unverified)
        self.assertEqual([call.kwargs["verify"] for call in get.call_args_list], [True, False])
        with patch("src.core.updater.requests.Session.get", return_value=release_response(api())) as get:
            self.assertFalse(updater.check_update_status().tls_unverified)
            self.assertTrue(get.call_args.kwargs["verify"])

    def test_final_failure_rate_limit_and_response_bound(self):
        with patch.object(updater.time, "sleep"), patch("src.core.updater.requests.Session.get", side_effect=requests.ConnectionError("secret proxy password")) as get:
            result = updater.check_update_status()
            self.assertEqual(result.status, "error"); self.assertEqual(get.call_count, 3)
            self.assertNotIn("secret", result.error)
        response = release_response(api()); response.status_code = 429
        response.raise_for_status.side_effect = requests.HTTPError(response=response)
        with patch.object(updater.time, "sleep"), patch("src.core.updater.requests.Session.get", side_effect=[response, release_response(api())]):
            self.assertEqual(updater.check_update_status().attempts, 2)
        response = release_response(b"x"*(updater.MAX_API_BYTES+1))
        with patch("src.core.updater.requests.Session.get", return_value=response) as get:
            self.assertEqual(updater.check_update_status().status, "error")
            get.assert_called_once()

    def test_windows_registry_proxy_variants_and_bypass(self):
        import winreg
        registry = {"ProxyEnable": 1, "ProxyServer": "127.0.0.1:7890", "ProxyOverride": "<local>;*.internal"}
        key = Mock(); key.__enter__ = Mock(return_value=key); key.__exit__ = Mock(return_value=False)
        def query(_key, name): return registry[name], 1
        with patch("src.core.updater.sys.platform", "win32"), patch.object(winreg, "OpenKey", return_value=key), patch.object(winreg, "QueryValueEx", side_effect=query):
            self.assertEqual(updater.windows_proxies()["https"], "http://127.0.0.1:7890")
            registry["ProxyServer"] = "http=localhost:8000;https=localhost:9000"
            self.assertEqual(updater.windows_proxies(), {"http": "http://localhost:8000", "https": "http://localhost:9000"})
            self.assertEqual(updater.windows_proxies("https://service.internal/x"), {})
            self.assertEqual(updater.windows_proxies("http://localhost/"), {})
            registry["ProxyEnable"] = 0; self.assertEqual(updater.windows_proxies(), {})
            registry["ProxyEnable"] = 1; registry["ProxyServer"] = "file:///x"
            self.assertEqual(updater.windows_proxies(), {})
        with patch.object(winreg, "OpenKey", side_effect=OSError("no registry")):
            self.assertEqual(updater.windows_proxies(), {})


class WordCloudTests(unittest.TestCase):
    def test_frequencies_null_punctuation_stopwords_and_no_mutation(self):
        series = pd.Series(["数据 分析 数据，中文！", None, "   ", "分析 the 和 123 ...", 42])
        before = series.copy(); result = analyze_text(series)
        self.assertEqual(result.frequencies["数据"], 2)
        self.assertEqual(result.frequencies["分析"], 2)
        self.assertEqual(result.frequencies["中文"], 1)
        self.assertEqual(result.valid_rows, 2); self.assertEqual(result.ignored_rows, 3)
        self.assertNotIn("123", result.frequencies); self.assertNotIn("the", result.frequencies)
        assert_series_equal(series, before)
        self.assertNotIn("数据", analyze_text(series, stopwords=["数据"]).frequencies)

    def test_text_type_and_empty_input_validation(self):
        frame = pd.DataFrame({"text": pd.Series(["词云", None], dtype="string"), "mixed": ["中文", 1], "number": [1, 2], "flag": [True, False]})
        self.assertEqual(text_columns(frame), ["text", "mixed"])
        for series in (pd.Series([None, ""]), pd.Series(["!!! 123", "the 和"]), pd.Series([12, 32])):
            with self.assertRaises(ValueError): analyze_text(series)
        with self.assertRaises(ValueError): analyze_text("文本")
        with self.assertRaises(ValueError): analyze_text(pd.Series(["文本内容很长"]), max_characters=2)
        with self.assertRaises(ValueError): generate_chart(frame, "wordcloud", "number")

    def test_bundled_font_has_chinese_and_meipass_path(self):
        with TTFont(WORDCLOUD_FONT) as font:
            cmap = font.getBestCmap()
            self.assertTrue(all(ord(c) in cmap for c in "智数全析中文词云数据分析人工智能"))
        self.assertIn("OPEN FONT LICENSE", (WORDCLOUD_FONT.parent/"NotoSansSC-LICENSE.txt").read_text(encoding="utf-8"))
        import runpy
        with patch.object(sys, "_MEIPASS", str(WORDCLOUD_FONT.parents[2]), create=True):
            paths = runpy.run_path(str(Path(__file__).resolve().parents[1]/"src/paths.py"))
            self.assertEqual(paths["WORDCLOUD_FONT"], WORDCLOUD_FONT)

    def test_word_limit_background_determinism_and_exports(self):
        series = pd.Series(["数据 分析 中文 词云 图表 可视化 建模 清洗"]*3)
        fig = generate_wordcloud(series, max_words=4, background_color="#123456", colors=["#eeeeee"])
        self.assertLessEqual(len(fig.dataomni_wordcloud_words), 4)
        image = fig.axes[0].images[0].get_array()
        np.testing.assert_array_equal(np.asarray(image)[0,0], [18,52,86])
        second = generate_wordcloud(series, max_words=4, background_color="#123456", colors=["#eeeeee"])
        np.testing.assert_array_equal(np.asarray(image), np.asarray(second.axes[0].images[0].get_array()))
        with tempfile.TemporaryDirectory() as directory:
            for ext in ("png", "jpg", "svg"):
                path = save_chart(fig, Path(directory)/("词云."+ext), dpi=100)
                self.assertGreater(path.stat().st_size, 1000)
            with Image.open(Path(directory)/"词云.png") as exported: self.assertGreater(exported.width, 500)

    def test_invalid_parameters_font_and_colors(self):
        data = pd.Series(["中文 词云 分析"])
        for maximum in (0, 1001, True, 2.5):
            with self.assertRaises(ValueError): generate_wordcloud(data, max_words=maximum)
        with self.assertRaises(ValueError): generate_wordcloud(data, background_color="invalid-color")
        with self.assertRaises(ValueError): generate_wordcloud(data, font_path="missing-font.ttf")


class WordCloudGuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk(); self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
        with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
            self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.update()

    def tearDown(self):
        self.app.close(); self.assertFalse(self.errors, self.errors)

    def wait(self):
        deadline = time.monotonic()+30
        while self.app.busy:
            self.root.update(); time.sleep(.01); self.assertLess(time.monotonic(), deadline)
        self.root.update()

    def load_words(self):
        self.app._loaded(read_file(EXAMPLES_DIR/"text_reviews.csv"), "教学文本")
        self.app.left_notebook.select(self.app.viz_tab)
        self.app.kind_var.set("词云图 (Word Cloud)"); self.root.update()

    def test_no_text_option_disabled_and_word_parameters_only(self):
        app = self.app; app._loaded(pd.DataFrame({"a": [1., 2.], "b": [3., 4.]}), "numeric")
        self.assertIn("词云图 (Word Cloud)", app.kind_combo.reasons)
        app.kind_combo.open(); self.root.update()
        index = app.kind_combo.values.index("词云图 (Word Cloud)")
        self.assertTrue(app.kind_combo.popup_buttons[index].instate(["disabled"])); app.kind_combo.close()
        self.load_words()
        self.assertNotIn("词云图 (Word Cloud)", app.kind_combo.reasons)
        self.assertTrue(app.word_options.winfo_ismapped())
        self.assertFalse(app.x_combo.winfo_ismapped()); self.assertFalse(app.y_combo.winfo_ismapped())
        self.assertFalse(app.multi_options.winfo_ismapped()); self.assertFalse(app.bubble_options.winfo_ismapped())
        self.assertIn("评分", app.text_combo.reasons)

    def test_async_chinese_wordcloud_frequencies_export_and_state(self):
        self.load_words(); app = self.app; before = app.session.current.copy()
        app.max_words_var.set("30"); app.word_background_var.set("#ffffff")
        app.draw_button.invoke(); self.assertTrue(app.busy)
        self.assertTrue(app.draw_button.instate(["disabled"]))
        self.wait()
        self.assertIsNotNone(app.text_analysis); self.assertTrue(app.frequency_tree.get_children())
        self.assertLessEqual(len(app.figure.dataomni_wordcloud_words), 30)
        for theme in ("ibm_light", "ibm_dark", "warm_light", "warm_dark"):
            app.set_theme(theme); self.root.update()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"frequency.xlsx"
            with patch("src.ui.main_gui.filedialog.asksaveasfilename", return_value=str(path)):
                app.export_word_frequencies(); self.wait()
            table = pd.read_excel(path); self.assertEqual(list(table.columns), ["词语", "词频"])
            self.assertGreater(len(table), 10)
        assert_frame_equal(app.session.current, before)
        app._change_headers(lambda: app.session.rename_headers({"评价文本": "自定文本"}))
        deadline = __import__("time").monotonic() + 30
        while app.busy:
            self.root.update()
            self.assertLess(__import__("time").monotonic(), deadline)
            __import__("time").sleep(.01)
        self.assertEqual(app.text_var.get(), "自定文本"); self.assertIsNone(app.text_analysis)

    def test_invalid_input_and_worker_failure_restore_buttons(self):
        self.load_words(); app = self.app
        app.max_words_var.set("无效")
        with patch.object(app, "error") as error:
            app.draw_button.invoke(); error.assert_called_once()
        self.assertFalse(app.busy)
        app.max_words_var.set("20")
        with patch("src.ui.main_gui.generate_wordcloud", side_effect=ValueError("文本无词语")), patch.object(app, "error") as error:
            app.draw_button.invoke(); self.wait(); error.assert_called_once()
        self.assertFalse(app.draw_button.instate(["disabled"]))


if __name__ == "__main__": unittest.main(verbosity=2)
