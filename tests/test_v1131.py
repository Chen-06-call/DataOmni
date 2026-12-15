"""Two-step database discovery: real Tk bindings and existing core error boundary."""
from pathlib import Path
import gc, json, tempfile, threading, time, tkinter as tk, unittest
from tkinter import ttk
from unittest.mock import MagicMock, patch
import pandas as pd
from src.paths import PROJECT_ROOT
from src.core.db_connector import DatabaseConnector, DatabaseConnectionError
from src.ui.database_dialog import list_mysql_databases
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES, LAYOUTS


class DatabaseDiscoveryTests(unittest.TestCase):
    def test_discovery_query_reuses_core_and_clears_credentials(self):
        engine=MagicMock();connection=engine.connect.return_value.__enter__.return_value
        connection.execute.return_value=[('sales',),('业务库',),('sales',),('',),(None,)]
        created=[]
        def create(*args,**kwargs):
            item=DatabaseConnector(*args,**kwargs);created.append(item);return item
        with patch('src.ui.database_dialog.DatabaseConnector',side_effect=create),patch.object(DatabaseConnector,'_make_engine',return_value=engine):
            names=list_mysql_databases(host='127.0.0.1',port='3306',user='reader',password='ephemeral')
        self.assertEqual(names,['sales','业务库'])
        self.assertEqual(str(connection.execute.call_args.args[0]),'SHOW DATABASES')
        self.assertEqual(created[0].database,'information_schema')
        self.assertEqual(created[0]._password,'');engine.dispose.assert_called_once()

    def test_discovery_driver_errors_sanitized_and_disposed(self):
        import pymysql
        for code,expected in ((1045,'认证失败'),(2003,'无法连接'),(2013,'超时'),(1044,'权限')):
            with self.subTest(code=code):
                engine=MagicMock();engine.connect.side_effect=pymysql.err.OperationalError(code,'private-secret')
                with patch.object(DatabaseConnector,'_make_engine',return_value=engine):
                    with self.assertRaisesRegex(DatabaseConnectionError,expected) as exc:
                        list_mysql_databases(host='localhost',port=3306,user='reader',password='private-secret')
                self.assertNotIn('private-secret',str(exc.exception));engine.dispose.assert_called_once()

    def test_discovery_missing_driver_preserves_friendly_error(self):
        with patch.object(DatabaseConnector,'_make_engine',side_effect=DatabaseConnectionError('缺少 MySQL 驱动，请安装 PyMySQL。')):
            with self.assertRaisesRegex(DatabaseConnectionError,'缺少 MySQL 驱动'):
                list_mysql_databases(host='localhost',port=3306,user='reader',password='')


class DatabaseStepsGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.callback_errors=[];self.dialog_errors=[]
        self.root.report_callback_exception=lambda *args:self.callback_errors.append(str(args))
        self.msg=patch('src.ui.main_gui.messagebox.showerror',side_effect=lambda *a,**k:self.dialog_errors.append(str(a)));self.msg.start()
        self.app=DataOmniApp(self.root,ui_scale=1);self.app.open_database();self.dialog=self.app.database_dialog
        self.dialog.kind.set('MySQL');self.dialog.variables['User'].set('reader');self.root.update()
    def tearDown(self):
        self.wait();self.app.close(force=True);gc.collect();self.msg.stop();self.pref.stop();self.temp.cleanup()
        self.assertFalse(self.callback_errors)
    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def discover(self,names=('analytics','sales')):
        with patch('src.ui.database_dialog.list_mysql_databases',return_value=list(names)):
            self.dialog.server_button.invoke();self.wait()

    def test_mysql_combobox_two_distinct_actions_and_defaults(self):
        d=self.dialog
        self.assertIsInstance(d.database_combo,ttk.Combobox);self.assertEqual(str(d.database_combo['state']),'normal')
        self.assertEqual(d.variables['Host'].get(),'127.0.0.1');self.assertEqual(d.variables['Port'].get(),'3306')
        self.assertIn('获取数据库列表',d.server_button['text']);self.assertIn('获取数据表',d.connect_button['text'])
        self.assertEqual(d.entries[3]['show'],'●')
        self.discover();self.assertEqual(d.variables['Database'].get(),'analytics')
        self.assertEqual(tuple(d.database_combo['values']),('analytics','sales'));self.assertIsNone(d.connector)

    def test_preserve_manually_entered_database_and_empty_list_guidance(self):
        d=self.dialog;d.variables['Database'].set('known_restricted_schema');self.discover()
        self.assertEqual(d.variables['Database'].get(),'known_restricted_schema')
        self.discover(());self.assertIn('没有可见数据库',d.message.get());self.assertIn('手动填写',d.message.get())

    def test_missing_database_next_step_reports_specific_guidance(self):
        with patch.object(DatabaseConnector,'list_tables') as tables:
            self.dialog.connect_button.invoke();self.wait();tables.assert_not_called()
        self.assertIn('请先连接数据库并选择 Database',self.dialog.message.get())
        self.assertIn('请先连接数据库并选择 Database',self.dialog_errors[0])
        self.assertIsNone(self.app.session.current)

    def test_database_selection_invalidates_tables_but_retains_choices(self):
        d=self.dialog;self.discover()
        with patch.object(DatabaseConnector,'list_tables',return_value=['orders']):
            d.connect_button.invoke();self.wait()
        connector=d.connector;self.assertEqual(connector.database,'analytics')
        d.variables['Database'].set('sales')
        self.assertIsNone(d.connector);self.assertEqual(connector._password,'')
        self.assertEqual(d.table.get(),'');self.assertEqual(tuple(d.database_combo['values']),('analytics','sales'))
        self.assertTrue(d.read_button.instate(['disabled']))
        d.variables['Host'].set('other-host');self.assertEqual(tuple(d.database_combo['values']),())

    def test_manual_database_can_connect_without_enumeration(self):
        d=self.dialog;d.variables['Database'].set('manual_schema')
        with patch.object(DatabaseConnector,'list_tables',return_value=['records']):
            d.connect_button.invoke();self.wait()
        self.assertEqual(d.connector.database,'manual_schema');self.assertEqual(d.table.get(),'records')

    def test_discovery_runs_off_main_thread_busy_and_retry(self):
        d=self.dialog;main=threading.get_ident();seen=[];gate=threading.Event()
        def work(**kwargs):seen.append(threading.get_ident());gate.wait(5);return ['sales']
        with patch('src.ui.database_dialog.list_mysql_databases',side_effect=work):
            d.server_button.invoke()
            self.assertTrue(self.app.busy);self.assertTrue(d.database_combo.instate(['disabled']))
            self.assertTrue(d.server_button.instate(['disabled']));self.assertTrue(d.connect_button.instate(['disabled']))
            self.root.update();self.assertTrue(d.progress.winfo_ismapped());gate.set();self.wait()
        self.assertNotEqual(seen,[main]);self.assertEqual(d.variables['Database'].get(),'sales')
        with patch('src.ui.database_dialog.list_mysql_databases',side_effect=DatabaseConnectionError('MySQL 认证失败，请检查用户名、密码与访问权限。')):
            d.server_button.invoke();self.wait()
        self.assertIn('认证失败',d.message.get());self.assertEqual(tuple(d.database_combo['values']),())
        self.assertTrue(d.server_button.instate(['!disabled']));self.discover()
        self.assertIn('连接成功',d.message.get())

    def test_cancel_during_discovery_closes_without_late_result_or_data_change(self):
        d=self.dialog;old=pd.DataFrame({'old':[1,2]});self.app._loaded(old,'old.csv');self.wait()
        d.variables['Password'].set('memory-only');gate=threading.Event()
        with patch('src.ui.database_dialog.list_mysql_databases',side_effect=lambda **kwargs:(gate.wait(5),['late'])[1]):
            d.server_button.invoke();d.cancel_button.invoke()
            self.assertIsNone(self.app.database_dialog);self.assertFalse(d.win.winfo_exists())
            gate.set();self.wait()
        self.assertEqual(d.variables['Password'].get(),'');pd.testing.assert_frame_equal(self.app.session.current,old)
        self.assertIn('已取消',self.app.status_var.get())

    def test_successful_mysql_read_uses_selected_schema_and_existing_import(self):
        d=self.dialog;self.discover();d.variables['Database'].set('sales')
        data=pd.DataFrame({'id':[1,2],'amount':[12.,30.]})
        with patch.object(DatabaseConnector,'list_tables',return_value=['orders']),patch.object(DatabaseConnector,'read_table',return_value=data):
            d.connect_button.invoke();self.wait();self.assertEqual(d.connector.database,'sales')
            d.read_button.invoke();self.wait()
        self.assertIsNone(self.app.database_dialog);pd.testing.assert_frame_equal(self.app.session.current,data)
        self.assertEqual(self.app.session.operation_records[-1]['操作类型'],'数据库导入')
        self.assertNotIn('Password',json.dumps(self.app.session.operation_records,ensure_ascii=False))

    def test_six_themes_three_layouts_and_sqlite_adaptive_controls(self):
        d=self.dialog
        for layout in LAYOUTS:
            self.app.set_layout(layout)
            for theme in THEMES:
                self.app.set_theme(theme);self.root.update()
                for w in (d.server_button,d.database_combo,d.connect_button,d.table_combo,d.cancel_button,d.read_button):
                    self.assertTrue(w.winfo_ismapped());self.assertLessEqual(w.winfo_rootx()+w.winfo_width(),d.win.winfo_rootx()+d.win.winfo_width())
        d.kind.set('SQLite');self.root.update()
        self.assertFalse(d.server_button.winfo_ismapped());self.assertTrue(d.choose_button.winfo_ismapped())
        self.assertIn('SQLite',d.connect_button['text']);self.assertFalse(d.mysql_frame.winfo_ismapped())


if __name__=='__main__':unittest.main(verbosity=2)
