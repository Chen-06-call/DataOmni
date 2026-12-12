"""批量导入真实 Tk 实拍；人工教学表写在草稿，临时偏好不覆盖用户设置。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import json
import tempfile
import time
import hashlib
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.core.file_converter import export_data
from src.ui.ui_theme import THEMES


def main():
    out=ROOT/'草稿/release-0.9.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    examples=out/'examples';examples.mkdir(exist_ok=True)
    paths=[examples/'一季度.csv',examples/'二季度.xlsx']
    a=pd.DataFrame({'编号':range(1,9),'名称':[f'客户{i:02d}' for i in range(1,9)],'数量':range(10,18)})
    b=pd.DataFrame({'编号':range(9,17),'名称':[f'客户{i:02d}' for i in range(9,17)],'金额':range(100,108)})
    export_data(a,paths[0]);export_data(b,paths[1])
    record={'source':'人工编写教学表；非真实客户数据','images':[]}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch('src.ui.ui_theme.preference_path',return_value=Path(directory)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        def wait():
            deadline=time.monotonic()+30
            while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,window=None):
            for _ in range(3):root.update();time.sleep(.1)
            img=ImageGrab.grab(window=(window or root).winfo_id())
            if window is None:assert img.size==(1440,900),img.size
            img.save(screens/name);record['images'].append(str(screens/name))
        def open_dialog():
            with patch('src.ui.main_gui.filedialog.askopenfilenames',return_value=tuple(map(str,paths))):
                app.batch_import_button.invoke();wait()
            return app.batch_dialog
        try:
            root.geometry('1440x900+10+10');root.update()
            capture('01_batch_import_button_1440x900.png')
            dialog=open_dialog();capture('02_concat_configuration.png',dialog.win)
            dialog.confirm_button.invoke();wait()
            assert app.session.current.shape==(16,4)
            record['concat']=app.session.current.attrs['batch_import_report']
            capture('03_concat_preview_1440x900.png')
            app.preview_tabs.select(app.log_tab);capture('04_merge_operation_log_1440x900.png')
            export_data(b.assign(编号=range(5,13)),paths[1])
            source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
            dialog=open_dialog();dialog.mode.set('横向连接（左右拼）');dialog.replace_confirm.set(True);dialog.sync()
            capture('05_key_configuration.png',dialog.win)
            dialog.confirm_button.invoke();wait()
            assert app.session.current.shape==(12,5)
            assert app.session.current['编号'].tolist()==list(range(1,13))
            record['key']=app.session.current.attrs['batch_import_report']
            capture('06_key_outer_preview_1440x900.png')
            app.set_theme('ibm_dark');capture('07_key_preview_dark_1440x900.png')
            for key in THEMES:
                app.set_theme(key);root.update()
            assert all(hashlib.sha256(p.read_bytes()).hexdigest()==source_hashes[str(p)] for p in paths)
            record['source_files_unchanged']=True
            for scale in (1,1.25,1.5):
                if scale!=1:
                    app.close();root=tk.Tk();app=DataOmniApp(root,ui_scale=scale)
                    root.report_callback_exception=lambda *args:errors.append(str(args))
                root.geometry(f'{app.px(1040)}x{app.px(700)}');root.update()
                dialog=open_dialog();dialog.mode.set('横向连接（左右拼）');root.update()
                for widget in (dialog.confirm_button,dialog.cancel_button,dialog.key_combo,dialog.replace_check):
                    if not widget.winfo_ismapped():continue
                    assert widget.winfo_rooty()+widget.winfo_height()<=dialog.win.winfo_rooty()+dialog.win.winfo_height()
                    assert widget.winfo_rootx()+widget.winfo_width()<=dialog.win.winfo_rootx()+dialog.win.winfo_width()
                dialog.close()
                assert app.batch_import_button.winfo_rootx()+app.batch_import_button.winfo_width()<=root.winfo_rootx()+root.winfo_width()
            assert not errors,errors
            record['callback_errors']=errors;record['scale_checks']=[1,1.25,1.5]
            (out/'screenshots.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:app.close()


if __name__=='__main__':main()
