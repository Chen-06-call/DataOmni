import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import build
from src.ui.main_gui import DataOmniApp
from src.core.updater import UpdateInfo
from src.version import __version__


class ReleaseTests(unittest.TestCase):
    def test_four_artifacts_and_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ("DataOmni.exe", "DataOmni-Setup.exe"):
                (folder / name).write_bytes(b"MZ" + b"0" * 1100)
            (folder / "DataOmni.exe.sha256").write_text(f"{build.sha256(folder / 'DataOmni.exe')}  DataOmni.exe\n", encoding="utf-8")
            (folder / "update.json").write_text(json.dumps(build.manifest()), encoding="utf-8")
            build.validate_release(folder)
            (folder / "unexpected.txt").touch()
            with self.assertRaises(RuntimeError):
                build.validate_release(folder)

    def test_gitignore_keeps_data_resources(self):
        # 忽略目录而不是所有 CSV/PNG，避免将示例或文档图片漏出源码。
        text = (build.ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertNotIn("*.csv", text.splitlines())
        self.assertNotIn("*.png", text.splitlines())
        self.assertIn("!/release/update.json", text)


class ReleaseGuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = DataOmniApp(self.root)
        self.root.update()

    def tearDown(self):
        self.app.close()

    def test_version_and_repeated_settings(self):
        self.assertIn(__version__, self.root.title())
        self.app.open_settings()
        first = self.app.settings_frame
        self.app.open_settings()
        self.assertIs(first, self.app.settings_frame)
        first.cancel()

    def test_update_prompt_enters_embedded_download_on_click(self):
        from tkinter import ttk
        info = UpdateInfo("0.0.1", "测试新版本", build.DOWNLOAD_URL, "2026-12-11")
        with patch("webbrowser.open", return_value=True) as browser:
            self.app._offer_update(info)
            self.root.update()
            browser.assert_not_called()
            def walk(widget):
                yield widget
                for child in widget.winfo_children():
                    yield from walk(child)
            # 设置页也有更新入口；通知按钮应把信息交给 SettingsFrame，不能打开浏览器。
            prompt = next(child for child in self.root.winfo_children() if isinstance(child, tk.Toplevel))
            button = next(widget for widget in walk(prompt)
                          if isinstance(widget, ttk.Button) and widget.cget("text") == "立即更新")
            with patch("src.ui.settings_frame.messagebox.askyesno", return_value=False) as confirm:
                button.invoke()
                confirm.assert_called_once()
            browser.assert_not_called()

    def test_startup_monitor_canceled_on_close(self):
        with patch("src.core.updater.check_for_update", return_value=None):
            self.app.start_update_check()
            monitor = self.app.update_monitor
            self.app.start_update_check()
            self.assertIs(self.app.update_monitor, monitor)
            self.assertIsNotNone(monitor.after_id)
            monitor.close()
            self.assertTrue(monitor.closed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
