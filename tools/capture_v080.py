"""四主题、缺失诊断与离线启动通知实拍；全部偏好写到临时目录。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import json
import tempfile
import time
from unittest.mock import patch
import tkinter as tk
import numpy as np
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES
from src.core.file_converter import read_file
from src.core.updater import UpdateInfo
from src.paths import EXAMPLES_DIR
from src.version import DOWNLOAD_URL


def main():
    out=ROOT/'草稿/release-0.8.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    record={"images":[],"update_simulation":"offline fixture v0.9.0; no browser/download"}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch('src.ui.ui_theme.preference_path',return_value=Path(directory)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        def wait(predicate=None):
            deadline=time.monotonic()+30;predicate=predicate or (lambda:not app.busy)
            while not predicate():root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,window=None):
            for _ in range(3):root.update();time.sleep(.1)
            img=ImageGrab.grab(window=(window or root).winfo_id())
            if window is None:assert img.size==(1440,900),img.size
            img.save(screens/name);record['images'].append(str(screens/name))
        try:
            root.geometry('1440x900+10+10')
            data=read_file(EXAMPLES_DIR/'iris.csv')
            data.iloc[::7,0]=np.nan;data.iloc[::9,1]=np.nan;data.iloc[::10,4]=None
            data['高缺失演示列']=np.nan;data.loc[:19,'高缺失演示列']=np.arange(20.)
            app._loaded(data,'Iris 教学缺失注入 · 非原始数据')
            record['injected_missing']=int(data.isna().sum().sum())
            for key in THEMES:
                app.set_theme(key);capture('01_surface_'+key+'_1440x900.png')
            app.set_theme('ibm_light');app.left_notebook.select(app.clean_tab)
            app.diagnose_button.invoke();wait()
            panel=app.missing_panel
            capture('02_missing_diagnosis_1440x900.png')
            panel.plan.to_csv(out/'recommendations.csv',index=False,encoding='utf-8-sig')
            panel.apply_button.invoke();wait()
            capture('03_recommendations_adopted_1440x900.png')
            assert app.session.current.isna().sum().sum()==0
            record['adopted_missing']=0;record['adopted_columns']=len(app.session.current.columns)
            app.undo();assert app.session.current.equals(data)
            info=UpdateInfo('0.9.0','离线模拟：新版功能与体验优化。此窗口用于验证通知，不代表远端已发布。',DOWNLOAD_URL,'2026-12-12')
            with patch('src.core.updater.check_for_update',return_value=info) as checker:
                start=time.monotonic();app.start_update_check();app.start_update_check()
                wait(lambda:app.update_notice is not None)
                record['notification_on']={'calls':checker.call_count,'delay_seconds':time.monotonic()-start}
                assert checker.call_count==1
                capture('04_startup_update_notification.png',app.update_notice)
                app.update_notice.destroy();app.update_notice=None
            app.open_settings();page=app.settings_frame
            page.notify_updates.set(False);page.save()
            app.open_settings();capture('05_update_settings_1440x900.png')
            app.close()
            root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.geometry('1440x900+10+10')
            root.report_callback_exception=lambda *args:errors.append(str(args))
            assert not app.preferences['notify_updates']
            with patch('src.core.updater.check_for_update',return_value=info) as checker:
                app.start_update_check();wait(lambda:app.available_update is not None)
                assert app.update_notice is None and checker.call_count==1
                app.open_settings();capture('06_notification_off_1440x900.png')
                record['notification_off']={'calls':checker.call_count,'popup':False,'badge':app.update_badge.cget('text')}
            for scale in (1,1.25,1.5):
                if scale!=1:
                    app.close();root=tk.Tk();app=DataOmniApp(root,ui_scale=scale)
                for width,height in ((1040,700),(1440,900)):
                    root.geometry(f'{app.px(width)}x{app.px(height)}');app.open_settings();root.update()
                    for widget in (app.settings_frame.auto_check_button,app.settings_frame.notify_button,app.settings_frame.save_button):
                        assert widget.winfo_rooty()+widget.winfo_height()<=root.winfo_rooty()+root.winfo_height()
                        assert widget.winfo_rootx()+widget.winfo_width()<=root.winfo_rootx()+root.winfo_width()
            assert not errors,errors
            record['callback_errors']=errors
            (out/'screenshots.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:app.close()


if __name__=='__main__':main()
