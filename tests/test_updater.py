import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from build import manifest
from tests.update_fixtures import release_response
from src.core.updater import (MAX_MANIFEST_BYTES, UPDATE_URL, UpdateInfo, UpdateMonitor,
                     check_for_update, parse_manifest, version_tuple)
from src.version import __version__, RELEASE_NOTES


class UpdaterTests(unittest.TestCase):
    def payload(self, version="0.0.1", **changes):
        data = dict(manifest(), version=version)
        data.update(changes)
        return json.dumps(data).encode()

    def response(self, body):
        return release_response(body)

    def test_numeric_versions(self):
        self.assertGreater(version_tuple("0.0.10"), version_tuple("0.0.9"))
        self.assertGreater(version_tuple("1.0.0"), version_tuple("0.99.99"))
        for value in (None, "", "1.0", "1.0.0-beta", "-1.0.0", "01.0.0"):
            with self.assertRaises(ValueError):
                version_tuple(value)

    def test_current_manifest(self):
        info = parse_manifest(json.dumps(manifest(), ensure_ascii=False).encode("utf-8-sig"))
        self.assertEqual(info.version, __version__)
        self.assertEqual(info.release_notes, RELEASE_NOTES)

    def test_invalid_manifests(self):
        for body in (b"[]", b"invalid", b"{}", b"x" * (MAX_MANIFEST_BYTES + 1),
                     self.payload(download_url="http://github.com/a.exe"),
                     self.payload(download_url="https://evil.test/payload.exe"),
                     self.payload(download_url="https://github.com/other/project/releases/download/a.exe"),
                     self.payload(release_notes=42)):
            with self.assertRaises((ValueError, TypeError)):
                parse_manifest(body)

    def test_remote_greater_only_and_timeout(self):
        major, minor, patch_version = version_tuple(__version__)
        newer = f"{major}.{minor}.{patch_version + 1}"
        for remote, expected in ((__version__, False), (newer, True), ("0.0.0", False)):
            with patch("src.core.updater.requests.Session.get", return_value=self.response(self.payload(remote))) as request:
                self.assertEqual(check_for_update() is not None, expected)
                self.assertEqual(request.call_args.kwargs["timeout"], (3, 5))
                self.assertEqual(request.call_args.args[0], UPDATE_URL)
        with patch("src.core.updater.requests.Session.get", return_value=self.response(self.payload("0.0.1"))):
            self.assertIsNone(check_for_update("1.0.0"))

    def test_failures_silent(self):
        for error in (TimeoutError("offline"), OSError("network")):
            with patch("src.core.updater.requests.Session.get", side_effect=error):
                self.assertIsNone(check_for_update())
        with patch("src.core.updater.requests.Session.get", return_value=self.response(b"bad json")):
            self.assertIsNone(check_for_update())

    def test_background_delivery_and_close(self):
        root = tk.Tk()
        root.withdraw()
        delivered, workers = [], []
        info = UpdateInfo("0.0.1", "notes", manifest()["download_url"], "2026-12-11")
        main_thread = threading.get_ident()
        def check():
            workers.append(threading.get_ident())
            time.sleep(.1)
            return info
        monitor = UpdateMonitor(root, lambda value: delivered.append((threading.get_ident(), value)), checker=check)
        try:
            monitor.start()
            deadline = time.monotonic() + 5
            while not delivered and time.monotonic() < deadline:
                root.update()
                time.sleep(.01)
            self.assertEqual(delivered, [(main_thread, info)])
            self.assertNotEqual(workers[0], main_thread)
            monitor.close()
            self.assertIsNone(monitor.after_id)
            monitor2 = UpdateMonitor(root, delivered.append, checker=check)
            monitor2.start()
            monitor2.close()
            root.update()
            self.assertEqual(len(delivered), 1)
        finally:
            monitor.close()
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
