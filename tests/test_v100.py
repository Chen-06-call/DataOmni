"""SQLite 实库、MySQL 参数/错误夹具、密码脱敏与真实 Tk 数据库导入回归。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import hashlib
import json
import sqlite3
from contextlib import closing
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import Mock,patch
import pandas as pd
from pandas.testing import assert_frame_equal
from src.core.db_connector import DatabaseConnector,DatabaseConnectionError
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


def fixture(path):
    data=pd.DataFrame({'编号':range(1,13),'名称':[f'记录{i}' for i in range(1,13)],'数值':[i*2.5 for i in range(1,13)]})
    with closing(sqlite3.connect(path)) as con, con:
        data.to_sql('销售数据',con,index=False)
        con.execute('CREATE TABLE empty_table (id INTEGER, value TEXT)')
        con.execute('CREATE TABLE "select" ("a b" TEXT)')
        con.execute('INSERT INTO "select" VALUES (?)',('中文',))
    return data


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'测试 # 数据.sqlite'
        self.data=fixture(self.path)
    def tearDown(self):self.temp.cleanup()

    def test_sqlite_table_list_complete_values_and_file_unchanged(self):
        before=self.path.read_bytes();connector=DatabaseConnector(path=self.path)
        self.assertEqual(connector.list_tables(),['empty_table','select','销售数据'])
        assert_frame_equal(connector.read_table('销售数据'),self.data)
        self.assertEqual(connector.read_table('select').iloc[0,0],'中文')
        self.assertEqual(self.path.read_bytes(),before)

    def test_sqlite_readonly_connection_and_dispose(self):
        connector=DatabaseConnector(path=self.path)
        engine=connector._make_engine()
        import sqlalchemy as sa
        try:
            with engine.connect() as con:
                self.assertEqual(con.execute(sa.text('PRAGMA query_only')).scalar(),1)
                with self.assertRaises(sa.exc.DBAPIError):con.execute(sa.text('INSERT INTO empty_table VALUES(1,2)'))
        finally:engine.dispose()
        engine=connector._make_engine();dispose=Mock(wraps=engine.dispose)
        engine.dispose=dispose
        with patch.object(connector,'_make_engine',return_value=engine):connector.list_tables()
        dispose.assert_called_once()

    def test_missing_invalid_deleted_file_does_not_create(self):
        nonexistent=self.path.parent/'missing.db'
        with self.assertRaisesRegex(DatabaseConnectionError,'不存在'):DatabaseConnector(path=nonexistent)
        self.assertFalse(nonexistent.exists())
        for path in (None,self.path.parent,self.path.with_suffix('.txt')):
            with self.assertRaises(DatabaseConnectionError):DatabaseConnector(path=path)
        connector=DatabaseConnector(path=self.path);self.path.unlink()
        with self.assertRaises(DatabaseConnectionError):connector.list_tables()
        self.assertFalse(self.path.exists())

    def test_empty_missing_and_bad_sqlite_preserve(self):
        connector=DatabaseConnector(path=self.path)
        with self.assertRaisesRegex(DatabaseConnectionError,'为空'):connector.read_table('empty_table')
        with self.assertRaisesRegex(DatabaseConnectionError,'不存在'):connector.read_table('not exists')
        with self.assertRaises(DatabaseConnectionError):connector.read_table('')
        broken=self.path.parent/'broken.db';broken.write_bytes(b'not a database')
        with self.assertRaisesRegex(DatabaseConnectionError,'SQLite'):DatabaseConnector(path=broken).list_tables()

    def test_table_identifier_not_sql_interpolation(self):
        name='sales"; DROP TABLE empty_table;--'
        with closing(sqlite3.connect(self.path)) as con, con:pd.DataFrame({'value':[17]}).to_sql(name,con,index=False)
        connector=DatabaseConnector(path=self.path)
        self.assertEqual(connector.read_table(name).iloc[0,0],17)
        self.assertIn('empty_table',connector.list_tables())
        with self.assertRaises(DatabaseConnectionError):connector.read_table('sales; DROP TABLE empty_table')

    def test_mysql_url_special_password_timeout_and_driver_installed(self):
        secret='p@ss:/?#中文';connector=DatabaseConnector('mysql',user='tester',password=secret,database='教学库')
        import sqlalchemy as sa
        real=sa.create_engine
        with patch('sqlalchemy.create_engine',wraps=real) as create:
            engine=connector._make_engine()
        args=create.call_args;url=args.args[0]
        self.assertEqual(url.password,secret);self.assertEqual(url.drivername,'mysql+pymysql')
        self.assertEqual(url.query['charset'],'utf8mb4');self.assertEqual(args.kwargs['connect_args']['connect_timeout'],5)
        self.assertEqual(args.kwargs['connect_args']['read_timeout'],15)
        self.assertTrue(args.kwargs['hide_parameters']);self.assertNotIn(secret,repr(connector))
        engine.dispose();connector.clear_credentials();self.assertEqual(connector._password,'')

    def test_mysql_errors_sanitized_and_disposed(self):
        import pymysql
        for exc,text in [(pymysql.err.OperationalError(1045,'secret credentials'),'认证失败'),
                         (pymysql.err.OperationalError(2003,'secret credentials'),'无法连接'),
                         (pymysql.err.OperationalError(2013,'secret credentials'),'超时'),
                         (pymysql.err.OperationalError(1049,'secret credentials'),'不存在'),
                         (pymysql.err.OperationalError(1142,'secret credentials'),'权限'),
                         (TimeoutError('secret credentials'),'超时')]:
            engine=Mock();engine.connect.side_effect=exc
            connector=DatabaseConnector('mysql',user='u',password='secret credentials',database='d')
            with patch.object(connector,'_make_engine',return_value=engine):
                with self.assertRaisesRegex(DatabaseConnectionError,text) as error:connector.list_tables()
            self.assertNotIn('secret credentials',str(error.exception));engine.dispose.assert_called_once()

    def test_missing_driver_and_auth_dependency_readable(self):
        import src.core.db_connector as module
        real=module.importlib.import_module
        def absent(name):
            if name=='pymysql':raise ImportError('secret details')
            return real(name)
        connector=DatabaseConnector('mysql',user='u',database='d')
        with patch.object(module.importlib,'import_module',side_effect=absent):
            with self.assertRaisesRegex(DatabaseConnectionError,'缺少 MySQL 驱动'):connector.list_tables()
        engine=Mock();engine.connect.side_effect=RuntimeError('cryptography package is required; secret')
        with patch.object(connector,'_make_engine',return_value=engine):
            with self.assertRaisesRegex(DatabaseConnectionError,'认证依赖') as error:connector.list_tables()
        self.assertNotIn('secret',str(error.exception))

    def test_validation_and_shared_mysql_reader(self):
        for kwargs in ({'database_type':'postgres'},{'timeout':0},{'timeout':True},
                       {'database_type':'mysql','user':'u','database':'d','port':'bad'},
                       {'database_type':'mysql','user':'u','database':'d','port':65536},
                       {'database_type':'mysql','user':'','database':'d'}):
            with self.assertRaises(DatabaseConnectionError):DatabaseConnector(**kwargs)
        # MySQL 与 SQLite 共用的元数据/安全读取管线由实库验证；不冒称连接了 MySQL 服务。
        connector=DatabaseConnector('mysql',user='u',database='d');local=DatabaseConnector(path=self.path)
        with patch.object(connector,'_make_engine',side_effect=local._make_engine):
            self.assertIn('销售数据',connector.list_tables());assert_frame_equal(connector.read_table('销售数据'),self.data)
        self.assertEqual(connector.source_label('销售数据'),'MySQL 数据表 · 销售数据')


class DatabaseGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name);self.path=self.folder/'demo.db'
        self.data=fixture(self.path)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.errors=[];self.root.report_callback_exception=lambda *a:self.errors.append(str(a))
        self.app=DataOmniApp(self.root,ui_scale=1);self.root.update()
    def tearDown(self):
        self.app.close();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors,self.errors)
    def wait(self):
        deadline=time.monotonic()+20
        while self.app.busy:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def open(self):
        self.app.database_button.invoke();self.root.update();return self.app.database_dialog
    def connect(self,dialog):
        dialog.path.set(str(self.path));dialog.connect_button.invoke();self.assertTrue(self.app.busy);self.wait()

    def test_sqlite_button_choose_connect_read_preview_log_fields(self):
        dialog=self.open();self.assertTrue(dialog.read_button.instate(['disabled']))
        with patch('src.ui.database_dialog.filedialog.askopenfilename',return_value=str(self.path)):
            dialog.choose_button.invoke()
        dialog.connect_button.invoke();self.wait()
        self.assertIn('连接成功',dialog.message.get());self.assertIn('销售数据',dialog.table_combo['values'])
        dialog.table.set('销售数据');dialog.read_button.invoke();self.wait()
        assert_frame_equal(self.app.session.current,self.data)
        self.assertIsNone(self.app.database_dialog);self.assertEqual(len(self.app.data_tree.get_children()),10)
        self.assertIn('12 行 × 3 列',self.app.status_var.get())
        self.assertEqual(self.app.session.operation_records[0]['操作类型'],'数据库导入')
        self.assertIn('数值',self.app.model_panel.features.names)

    def test_empty_table_failure_keeps_data_and_can_retry(self):
        old=pd.DataFrame({'old':[1,2]});self.app._loaded(old,'old')
        dialog=self.open();self.connect(dialog)
        self.assertTrue(dialog.read_button.instate(['disabled']))
        dialog.replace_confirm.set(True);dialog.table.set('empty_table')
        with patch.object(self.app,'error') as error:
            dialog.read_button.invoke();self.wait();error.assert_called_once()
        self.assertIn('为空',dialog.message.get());assert_frame_equal(self.app.session.current,old)
        dialog.table.set('销售数据');dialog.read_button.invoke();self.wait();assert_frame_equal(self.app.session.current,self.data)

    def test_connect_failure_no_tables_and_old_session_preserved(self):
        old=pd.DataFrame({'old':[1]});self.app._loaded(old,'old');dialog=self.open()
        bad=self.folder/'bad.db';bad.write_bytes(b'invalid');dialog.path.set(str(bad))
        with patch.object(self.app,'error') as error:
            dialog.connect_button.invoke();self.wait();error.assert_called_once()
        self.assertIsNone(dialog.connector);assert_frame_equal(self.app.session.current,old)
        empty=self.folder/'empty.sqlite';sqlite3.connect(empty).close();dialog.path.set(str(empty))
        dialog.connect_button.invoke();self.wait();self.assertIn('没有可读取',dialog.message.get())
        self.assertTrue(dialog.read_button.instate(['disabled']))

    def test_change_connection_invalidates_table_and_cancel_clears_password(self):
        dialog=self.open();self.connect(dialog);self.assertIsNotNone(dialog.connector)
        dialog.kind.set('MySQL');self.assertIsNone(dialog.connector);self.assertEqual(dialog.table.get(),'')
        dialog.variables['Password'].set('ephemeral test credential')
        self.assertEqual(dialog.entries[3].cget('show'),'●')
        dialog.cancel_button.invoke();self.assertEqual(dialog.variables['Password'].get(),'')
        self.assertIsNone(self.app.database_dialog);self.assertFalse((self.folder/'preferences.json').exists())

    def test_mysql_mock_connection_then_edit_and_errors_no_secret(self):
        dialog=self.open();dialog.kind.set('MySQL')
        for key,value in [('User','tester'),('Password','not persisted'),('Database','demo')]:dialog.variables[key].set(value)
        with patch('src.ui.database_dialog.DatabaseConnector.list_tables',return_value=['sales']):
            dialog.connect_button.invoke();self.wait()
        self.assertEqual(dialog.table.get(),'sales');self.assertIsNotNone(dialog.connector)
        dialog.variables['Host'].set('localhost');self.assertIsNone(dialog.connector)
        with patch('src.ui.database_dialog.DatabaseConnector.list_tables',side_effect=DatabaseConnectionError('MySQL 认证失败')),patch.object(self.app,'error'):
            dialog.connect_button.invoke();self.wait()
        self.assertNotIn('not persisted',self.app.status_var.get()+dialog.message.get())
        self.assertEqual(self.app.session.operation_records,[])

    def test_repeat_cancel_keeps_chart_and_theme_dialog(self):
        self.app._loaded(pd.DataFrame({'x':[1.,2.,3.],'y':[3.,4.,5.]}),'old')
        self.app.draw_chart();self.root.update();fig=self.app.figure
        dialog=self.open();self.app.open_database();self.assertIs(self.app.database_dialog,dialog)
        for key in THEMES:
            self.app.set_theme(key);self.root.update()
        dialog.close();self.assertIs(self.app.figure,fig)

    def test_minimum_scaled_mysql_and_sqlite_controls(self):
        for scale in (1,1.25,1.5):
            if scale!=1:
                self.app.close();self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=scale)
            self.root.state("normal")
            self.root.geometry(f'{self.app.px(1040)}x{self.app.px(700)}')
            dialog=self.open()
            for kind in ('SQLite','MySQL'):
                dialog.kind.set(kind);self.root.update()
                for widget in (dialog.connect_button,dialog.read_button,dialog.cancel_button,dialog.table_combo):
                    self.assertTrue(widget.winfo_ismapped())
                    self.assertLessEqual(widget.winfo_rooty()+widget.winfo_height(),dialog.win.winfo_rooty()+dialog.win.winfo_height())
                    self.assertLessEqual(widget.winfo_rootx()+widget.winfo_width(),dialog.win.winfo_rootx()+dialog.win.winfo_width())
            dialog.close()


if __name__=='__main__':unittest.main(verbosity=2)
