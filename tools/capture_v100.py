"""数据库两种配置与本地 SQLite 导入实拍；不连接远端、不写真实偏好。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import hashlib
import json
import sqlite3
from contextlib import closing
import tempfile
import time
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


def main():
    out=ROOT/'草稿/release-1.0.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    db=out/'teaching.sqlite'
    data=pd.DataFrame({'编号':range(1,17),'产品':[f'教学商品{i:02d}' for i in range(1,17)],
                       '数量':range(10,26),'销售额':[99.5+i*10 for i in range(16)]})
    with closing(sqlite3.connect(db)) as con, con:
        data.to_sql('商品销售',con,index=False,if_exists='replace')
        pd.DataFrame(columns=['编号','说明']).to_sql('空表演示',con,index=False,if_exists='replace')
    before=hashlib.sha256(db.read_bytes()).hexdigest()
    record={'source':'人工编写的本地 SQLite 教学表，不是真实交易','images':[],'mysql_live_connection':False}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch('src.ui.ui_theme.preference_path',return_value=Path(directory)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
        root.report_callback_exception=lambda *a:errors.append(str(a))
        def wait():
            deadline=time.monotonic()+30
            while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,window=None):
            for _ in range(3):root.update();time.sleep(.1)
            image=ImageGrab.grab(window=(window or root).winfo_id())
            if window is None:assert image.size==(1440,900),image.size
            image.save(screens/name);record['images'].append(str(screens/name))
        try:
            root.geometry('1440x900+10+10');root.update()
            capture('01_database_entry_1440x900.png')
            app.database_button.invoke();root.update();dialog=app.database_dialog
            dialog.kind.set('MySQL');dialog.variables['User'].set('示例只读用户');dialog.variables['Database'].set('示例数据库')
            capture('02_mysql_configuration.png',dialog.win)
            dialog.kind.set('SQLite')
            with patch('src.ui.database_dialog.filedialog.askopenfilename',return_value=str(db)):
                dialog.choose_button.invoke()
            dialog.connect_button.invoke();wait();dialog.table.set('商品销售')
            record['tables']=list(dialog.table_combo['values'])
            capture('03_sqlite_connected.png',dialog.win)
            dialog.read_button.invoke();wait()
            assert app.session.current.equals(data)
            assert len(app.data_tree.get_children())==10
            capture('04_sqlite_preview_1440x900.png')
            app.preview_tabs.select(app.log_tab);capture('05_database_operation_log_1440x900.png')
            app.preview_tabs.select(app.preview_data_tab)
            app.set_theme('ibm_dark');capture('06_database_preview_dark_1440x900.png')
            for key in THEMES:app.set_theme(key);root.update()
            assert hashlib.sha256(db.read_bytes()).hexdigest()==before
            record.update(rows=len(app.session.current),columns=len(app.session.current.columns),database_bytes_unchanged=True)
            for scale in (1,1.25,1.5):
                if scale!=1:
                    app.close();root=tk.Tk();app=DataOmniApp(root,ui_scale=scale)
                    root.report_callback_exception=lambda *a:errors.append(str(a))
                root.geometry(f'{app.px(1040)}x{app.px(700)}');root.update();app.open_database();dialog=app.database_dialog
                for kind in ('SQLite','MySQL'):
                    dialog.kind.set(kind);root.update()
                    for widget in (dialog.connect_button,dialog.read_button,dialog.cancel_button,dialog.table_combo):
                        assert widget.winfo_ismapped()
                        assert widget.winfo_rooty()+widget.winfo_height()<=dialog.win.winfo_rooty()+dialog.win.winfo_height()
                        assert widget.winfo_rootx()+widget.winfo_width()<=dialog.win.winfo_rootx()+dialog.win.winfo_width()
                dialog.close()
            assert not errors,errors
            record['callback_errors']=errors;record['scales']=[1,1.25,1.5]
            (out/'screenshots.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:app.close()


if __name__=='__main__':main()
