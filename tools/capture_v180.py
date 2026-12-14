"""用实际 requests 流处理离线慢速 HTTP 夹具，截取真实 Tk 下载进度。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,tempfile,threading,time,gc,ctypes
from ctypes import wintypes
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import tkinter as tk
from PIL import ImageGrab
import requests
from src.core import updater
from src.ui.main_gui import DataOmniApp
from src.version import DOWNLOAD_URL


def main():
    out=ROOT/'草稿/release-1.8.0';out.mkdir(parents=True,exist_ok=True)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200);self.send_header('Content-Length',str(16*1048576));self.end_headers()
            try:
                self.wfile.write(b'MZ'+b'0'*(65536-2))
                for _ in range(255):
                    self.wfile.write(b'0'*65536);self.wfile.flush();time.sleep(.035)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    original=requests.Session.get
    workers=[]
    def local_get(session,url,**kwargs):
        workers.append(threading.get_ident())
        kwargs['proxies']={}
        result=original(session,f'http://127.0.0.1:{server.server_port}/DataOmni-Setup.exe',**kwargs)
        # Transport fixture only: production URL checks stay in place, response represents Release HTTPS.
        result.url=DOWNLOAD_URL
        return result
    with tempfile.TemporaryDirectory(dir=out) as tmp,patch('src.ui.ui_theme.preference_path',return_value=Path(tmp)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update()
        app.open_settings();page=app.settings_frame
        page.active_update=updater.UpdateInfo('1.9.0','离线下载进度验收夹具（非真实远端发布）',DOWNLOAD_URL,'2026-12-14')
        page.update_message.set('发现新版本 v1.9.0（离线验证样例）');page.download_button.grid()
        errors=[];root.report_callback_exception=lambda *args:errors.append(str(args))
        try:
            with patch('src.ui.settings_frame.messagebox.askyesno',return_value=True),patch('requests.Session.get',new=local_get),patch.object(updater,'default_update_path',return_value=Path(tmp)/'download/DataOmni-Setup.exe'):
                page.download_update()
                deadline=time.monotonic()+20
                while float(page.download_progress['value'])<35:
                    root.update();time.sleep(.02);assert time.monotonic()<deadline
                root.update()
                shot=out/'update_download_progress.png'
                user=ctypes.windll.user32
                user.GetParent.argtypes=[wintypes.HWND];user.GetParent.restype=wintypes.HWND
                hwnd=user.GetParent(page.download_window.winfo_id()) or page.download_window.winfo_id()
                image=ImageGrab.grab(window=hwnd)
                image.save(shot)
                detail=page.download_detail.get()
                page.cancel_download()
                while page.download_window is not None:
                    root.update();time.sleep(.01);assert time.monotonic()<deadline
                assert not (Path(tmp)/'download/DataOmni-Setup.exe').exists()
                assert not (Path(tmp)/'download/DataOmni-Setup.exe.part').exists()
            assert workers and all(w!=threading.get_ident() for w in workers)
            assert not errors,errors
            evidence={'transport':'localhost slow HTTP fixture; requests stream=True; no GitHub access','progress':detail,
                      'screenshot':str(shot),'cancel_cleans_partial':True,'network_worker_only':True,'callback_errors':errors}
            (out/'download-ui.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(evidence,ensure_ascii=False,indent=2))
        finally:app.close(force=True);gc.collect();server.shutdown();server.server_close()


if __name__=='__main__':main()
