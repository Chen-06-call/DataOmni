"""Actual Tk dialog captures; MySQL uses an explicit offline SQLAlchemy fixture."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import hashlib,json,sqlite3,tempfile,time,tkinter as tk
from unittest.mock import MagicMock,patch
import pandas as pd
from PIL import ImageGrab
from src.core.db_connector import DatabaseConnector
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES,LAYOUTS


def main():
    out=ROOT/'草稿/release-1.13.1';out.mkdir(parents=True,exist_ok=True)
    images=[];errors=[];checks=[]
    fixture=pd.DataFrame({'客户编号':range(1,17),'客户名称':[f'示例客户{i:02d}' for i in range(1,17)],'交易金额':[i*39.5 for i in range(1,17)]})
    db=out/'数据库导入示例.sqlite'
    with sqlite3.connect(db) as connection:
        fixture.to_sql('客户交易',connection,index=False,if_exists='replace')
        pd.DataFrame(columns=['id']).to_sql('empty_table',connection,index=False,if_exists='replace')
    digest=hashlib.sha256(db.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(dir=out) as tmp,patch('src.ui.ui_theme.preference_path',return_value=Path(tmp)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1)
        root.report_callback_exception=lambda *exc:errors.append(str(exc))
        root.state('normal');root.geometry('1440x900+10+10');root.update()
        def wait():
            deadline=time.monotonic()+30
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,win=None,popup=None):
            root.update();time.sleep(.15);root.update();win=win or root
            shot=ImageGrab.grab(window=win.winfo_id())
            if popup:
                ident=int(root.tk.call('winfo','id',popup),16)
                overlay=ImageGrab.grab(window=ident)
                x=int(root.tk.call('winfo','rootx',popup))-win.winfo_rootx()
                y=int(root.tk.call('winfo','rooty',popup))-win.winfo_rooty()
                shot.paste(overlay,(x,y))
            shot.save(out/name);images.append(name)
        def discover(d):
            engine=MagicMock();con=engine.connect.return_value.__enter__.return_value
            con.execute.return_value=[('analytics',),('information_schema',),('sales',),('业务分析',)]
            with patch.object(DatabaseConnector,'_make_engine',return_value=engine):
                d.server_button.invoke();wait()
            assert str(con.execute.call_args.args[0])=='SHOW DATABASES'
        try:
            app.open_database();d=app.database_dialog;d.kind.set('MySQL');d.variables['User'].set('readonly_demo')
            d.win.geometry('+400+70');root.update();capture('01_mysql_two_steps.png',d.win)
            discover(d);root.update()
            root.tk.call('ttk::combobox::Post',str(d.database_combo));root.update()
            popup=root.tk.call('ttk::combobox::PopdownWindow',str(d.database_combo))
            assert int(root.tk.call('winfo','ismapped',popup))
            capture('02_mysql_database_dropdown.png',d.win,popup)
            root.tk.call('ttk::combobox::Unpost',str(d.database_combo));root.update()
            d.variables['Database'].set('sales')
            with patch.object(DatabaseConnector,'list_tables',return_value=['customers','orders']):
                d.connect_button.invoke();wait()
            assert d.connector.database=='sales';capture('03_mysql_selected_database_tables.png',d.win)
            d.variables['Database'].set('')
            with patch.object(app,'error'):
                d.connect_button.invoke();root.update()
            assert '请先连接数据库并选择 Database' in d.message.get()
            capture('04_choose_database_guidance.png',d.win)
            import pymysql
            engine=MagicMock();engine.connect.side_effect=pymysql.err.OperationalError(1045,'fixture secret')
            with patch.object(DatabaseConnector,'_make_engine',return_value=engine),patch.object(app,'error'):
                d.server_button.invoke();wait()
            assert '认证失败' in d.message.get() and 'fixture secret' not in d.message.get()
            capture('05_authentication_guidance.png',d.win)
            discover(d)
            for layout in LAYOUTS:
                app.set_layout(layout)
                for theme in THEMES:
                    app.set_theme(theme);root.update();capture(f'dialog_{layout}_{theme}.png',d.win)
            app.set_layout('A');app.set_theme('ibm_light');d.kind.set('SQLite')
            with patch('src.ui.database_dialog.filedialog.askopenfilename',return_value=str(db)):
                d.choose_button.invoke()
            d.connect_button.invoke();wait();d.table.set('客户交易');capture('06_sqlite_tables.png',d.win)
            d.read_button.invoke();wait();pd.testing.assert_frame_equal(app.session.current,fixture)
            assert hashlib.sha256(db.read_bytes()).hexdigest()==digest
            capture('07_sqlite_imported_1440x900.png')
            for scale in (1,1.25,1.5,2):
                app.close(force=True);root=tk.Tk();app=DataOmniApp(root,ui_scale=scale)
                root.report_callback_exception=lambda *exc:errors.append(str(exc))
                root.state('normal');root.geometry(f'{app.px(1040)}x{app.px(700)}');root.update()
                app.open_database();d=app.database_dialog;d.kind.set('MySQL');root.update()
                for w in (d.server_button,d.database_combo,d.connect_button,d.table_combo,d.read_button,d.cancel_button):
                    assert w.winfo_ismapped()
                    assert w.winfo_rootx()+w.winfo_width()<=d.win.winfo_rootx()+d.win.winfo_width()
                    assert w.winfo_rooty()+w.winfo_height()<=d.win.winfo_rooty()+d.win.winfo_height()
                capture(f'dpi_mysql_{int(scale*100)}.png',d.win)
                checks.append({'scale':scale,'dialog_size':[d.win.winfo_width(),d.win.winfo_height()],'key_controls_fit':True})
            assert not errors,errors
        finally:
            app.close(force=True)
            record={'version':'1.13.1','screenshots':images,'callback_errors':errors,'dpi':checks,
                    'mysql_live_connection':False,'mysql_method':'offline SQLAlchemy engine response; actual SHOW DATABASES statement and Tk callbacks',
                    'sqlite_rows':len(fixture),'sqlite_columns':len(fixture.columns),'sqlite_file_unchanged':hashlib.sha256(db.read_bytes()).hexdigest()==digest,
                    'dpi_method':'application ui_scale and Tk scaling; Windows display settings unchanged'}
            (out/'screenshots.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print('MySQL steps/dropdown, six themes x three layouts, SQLite import and four UI scales captured')


if __name__=='__main__':main()
