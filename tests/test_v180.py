"""软件内更新：完整下载/取消/失败、NSIS 协议、真实 Tk 后台与交接。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import base64
import hashlib
import json
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
import requests
from src.core import updater
from src.ui.main_gui import DataOmniApp
from src.version import DOWNLOAD_URL

PAYLOAD = b'MZ' + b'x' * 4096


def response(body=PAYLOAD, total=True):
    result = Mock(status_code=200, url=DOWNLOAD_URL)
    result.headers = {'Content-Length': str(len(body))} if total else {}
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    result.iter_content.return_value = [body[:1024], body[1024:]]
    return result


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'DataOmni-Setup.exe'

    def tearDown(self):
        self.temp.cleanup()

    def test_stream_progress_digest_atomic(self):
        progress = []
        with patch('src.core.updater.requests.Session.get', return_value=response()) as get:
            result = updater.download_update(DOWNLOAD_URL, self.path, expected_sha256=hashlib.sha256(PAYLOAD).hexdigest(), progress_callback=lambda *args: progress.append(args))
        self.assertEqual(self.path.read_bytes(), PAYLOAD)
        self.assertEqual(result.bytes_downloaded, len(PAYLOAD))
        self.assertEqual(progress[-1][0], len(PAYLOAD))
        self.assertTrue(get.call_args.kwargs['stream'])
        self.assertTrue(get.call_args.kwargs['verify'])
        self.assertFalse(self.path.with_suffix('.exe.part').exists())

    def test_cancel_midstream_preserves_old_complete_file(self):
        self.path.write_bytes(b'previous')
        event = threading.Event()
        with patch('src.core.updater.requests.Session.get', return_value=response()):
            with self.assertRaises(updater.UpdateCancelled):
                updater.download_update(DOWNLOAD_URL, self.path, cancel_event=event, progress_callback=lambda *_: event.set())
        self.assertEqual(self.path.read_bytes(), b'previous')
        self.assertFalse(self.path.with_suffix('.exe.part').exists())

    def test_cancel_before_request(self):
        event = threading.Event(); event.set()
        with patch('src.core.updater.requests.Session.get') as get:
            with self.assertRaises(updater.UpdateCancelled): updater.download_update(DOWNLOAD_URL, self.path, cancel_event=event)
        get.assert_not_called()

    def test_retry_network_then_success(self):
        with patch('src.core.updater.requests.Session.get', side_effect=[requests.Timeout(), response()]) as get:
            updater.download_update(DOWNLOAD_URL, self.path)
        self.assertEqual(get.call_count, 2)

    def test_unknown_length(self):
        with patch('src.core.updater.requests.Session.get', return_value=response(total=False)):
            result = updater.download_update(DOWNLOAD_URL, self.path)
        self.assertIsNone(result.total_bytes)

    def test_invalid_length_hash_and_html_cleanup(self):
        bad_length = response(); bad_length.headers['Content-Length'] = str(len(PAYLOAD)+1)
        for fixture, digest in [(bad_length, None), (response(), '0'*64), (response(b'<html>'+b'x'*2048), None)]:
            with self.subTest(digest=digest), patch('src.core.updater.requests.Session.get', return_value=fixture):
                with self.assertRaises((ValueError, RuntimeError)):
                    updater.download_update(DOWNLOAD_URL, self.path, expected_sha256=digest, retries=0)
                self.assertFalse(self.path.exists()); self.assertFalse(self.path.with_suffix('.exe.part').exists())

    def test_reject_non_installer_and_untrusted_redirect(self):
        with self.assertRaises(ValueError): updater.download_update(DOWNLOAD_URL.replace('-Setup', ''), self.path)
        fixture=response(); fixture.url='http://evil.test/install.exe'
        with patch('src.core.updater.requests.Session.get', return_value=fixture):
            with self.assertRaises(ValueError): updater.download_update(DOWNLOAD_URL, self.path)

    def test_release_asset_digest(self):
        payload = {'tag_name':'v1.9.0','assets':[{'name':'DataOmni-Setup.exe','browser_download_url':DOWNLOAD_URL,'digest':'sha256:'+'a'*64}]}
        self.assertEqual(updater.parse_release(json.dumps(payload).encode()).sha256, 'a'*64)

    def test_script_wait_nsis_unicode_and_self_delete(self):
        self.path.write_bytes(PAYLOAD)
        script=updater.create_update_script(self.path, restart_executable=Path(self.temp.name)/"中文 空格 & % !/DataOmni.exe", process_ids=[123,456], elevate=False)
        text=script.read_text('ascii')
        commands=[base64.b64decode(line.split()[-1]).decode('utf-16le') for line in text.splitlines() if '-EncodedCommand' in line]
        self.assertIn('123,456', commands[0]); self.assertIn('120', commands[0])
        self.assertIn('/S /D=',commands[1]); self.assertIn('中文 空格 & % !', commands[1])
        self.assertNotIn('/VERYSILENT',text); self.assertNotIn('taskkill',text)
        self.assertIn('del /f /q "%~f0"',text); self.assertIn('if errorlevel 1 goto failed',text)

    def test_launch_failure_does_not_claim_success(self):
        script=Path(self.temp.name)/'update.bat';script.write_text('@echo off')
        with patch('src.core.updater.subprocess.Popen') as popen:
            popen.return_value.poll.return_value=1
            with self.assertRaises(RuntimeError): updater.launch_update_script(script)
        self.assertEqual(popen.call_args.kwargs['env']['PYINSTALLER_RESET_ENVIRONMENT'],'1')


class UpdateGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=Path(self.temp.name)/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.app.open_settings();self.page=self.app.settings_frame
        self.page.active_update=updater.UpdateInfo('1.9.0','test',DOWNLOAD_URL,'2026-12-14')

    def tearDown(self):
        self.app.close(force=True);self.pref.stop();self.temp.cleanup()

    def wait(self,predicate):
        deadline=time.monotonic()+5
        while not predicate():
            self.root.update();time.sleep(.01)
            self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def test_progress_background_and_cancel(self):
        threads=[]
        def download(*args, **kw):
            threads.append(threading.get_ident());kw['progress_callback'](1048576,4194304,1)
            kw['cancel_event'].wait(3);raise updater.UpdateCancelled()
        with patch('src.ui.settings_frame.messagebox.askyesno',return_value=True),patch.object(updater,'download_update',side_effect=download),patch('webbrowser.open') as browser:
            self.page.download_update();self.wait(lambda:'25.0%' in self.page.download_detail.get())
            self.assertIn('MB',self.page.download_detail.get());self.assertIn('剩余',self.page.download_detail.get())
            self.page.cancel_download();self.wait(lambda:self.page.download_window is None)
            browser.assert_not_called()
        self.assertNotEqual(threads[0],threading.get_ident())

    def test_failure_retry_and_busy_guard(self):
        with patch('src.ui.settings_frame.messagebox.askyesno',return_value=True),patch.object(updater,'download_update',side_effect=RuntimeError('网络失败')) as download:
            self.page.download_update();self.wait(lambda:self.page.download_thread is None)
            self.assertTrue(self.page.download_retry_button.winfo_ismapped())
            self.page.download_retry_button.invoke();self.wait(lambda:download.call_count==2 and self.page.download_thread is None)
        self.app.busy=True
        with patch.object(updater,'download_update') as download:
            self.page.download_update();download.assert_not_called()
        self.app.busy=False

    def test_handoff_launch_before_close(self):
        calls=[]
        result=updater.DownloadResult(Path(self.temp.name)/'setup.exe',100,100)
        with patch('src.ui.settings_frame.messagebox.askyesno',return_value=True),patch.object(updater,'create_update_script',return_value=Path('update.bat')),patch.object(updater,'launch_update_script',side_effect=lambda _:calls.append('launch')),patch.object(self.app,'close',side_effect=lambda **kw:calls.append(('close',kw))):
            self.page._download_finished(result)
        self.assertEqual(calls,['launch',('close',{'force':True})])

    def test_install_cancel_and_launch_error_keep_session(self):
        result=updater.DownloadResult(Path(self.temp.name)/'setup.exe',100,100)
        with patch('src.ui.settings_frame.messagebox.askyesno',return_value=False),patch.object(updater,'launch_update_script') as launch:
            self.page._download_finished(result);launch.assert_not_called()
        with patch('src.ui.settings_frame.messagebox.askyesno',return_value=True),patch.object(updater,'create_update_script',return_value=Path('update.bat')),patch.object(updater,'launch_update_script',side_effect=OSError('blocked')),patch.object(self.app,'close') as close:
            self.page._download_finished(result);close.assert_not_called()


if __name__=='__main__': unittest.main(verbosity=2)
