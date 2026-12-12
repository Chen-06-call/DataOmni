"""批量导入的行/列保留、键校验、事务失败及真实 Tk 配置/日志回归。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from src.core.file_converter import batch_import_and_merge,inspect_batch_files,export_data
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def write(self,name,data):
        path=self.folder/name;export_data(data,path);return path
    def files(self):
        return [self.write('甲.csv',pd.DataFrame({'id':[1,2],'value':[10,20]})),
                self.write('乙.xlsx',pd.DataFrame({'id':[2,3],'value':[200,300]}))]

    def test_concat_same_headers_full_rows_no_dedup(self):
        paths=self.files();result=batch_import_and_merge(paths,'concat')
        self.assertEqual(result.to_dict('list'),{'id':[1,2,2,3],'value':[10,20,200,300]})
        self.assertEqual(result.index.tolist(),[0,1,2,3])
        report=result.attrs['batch_import_report'];self.assertEqual(report['input_rows'],[2,2]);self.assertEqual(report['warnings'],[])
        self.assertIn('4 行 × 2 列',report['summary'])

    def test_concat_mismatched_headers_aligned_outer_even_how_inner(self):
        a=self.write('a.csv',pd.DataFrame({'id':[1,2],'名称':['甲','乙']}))
        b=self.write('b.xlsx',pd.DataFrame({'金额':[3.],'id':[3]}))
        result=batch_import_and_merge([a,b],'concat','inner')
        self.assertEqual(result.shape,(3,3));self.assertEqual(result['id'].tolist(),[1,2,3])
        self.assertTrue(pd.isna(result.loc[0,'金额']));self.assertTrue(pd.isna(result.loc[2,'名称']))
        self.assertIn('检测到表头不一致，已自动对齐并填充空值',result.attrs['batch_import_report']['warnings'])

    def test_key_outer_auto_and_duplicate_names_keep_all_cells(self):
        paths=self.files();result=batch_import_and_merge(paths,'merge')
        self.assertEqual(result['id'].tolist(),[1,2,3])
        self.assertEqual(result.shape,(3,3))
        self.assertEqual(result.loc[1,'value__文件1'],20);self.assertEqual(result.loc[1,'value__文件2'],200)
        self.assertTrue(pd.isna(result.loc[0,'value__文件2']))
        self.assertEqual(result.attrs['batch_import_report']['keys'],['id'])

    def test_explicit_nonfirst_and_composite_key_three_files(self):
        frames=[pd.DataFrame({'label':['甲','乙'],'id':[1,1],'code':['a','b'],'x':[2,3]}),
                pd.DataFrame({'id':[1,1],'code':['a','b'],'y':[4,5]}),
                pd.DataFrame({'id':[1,2],'code':['b','c'],'z':[6,7]})]
        paths=[self.write(str(i)+'.csv',df) for i,df in enumerate(frames)]
        result=batch_import_and_merge(paths,'merge',on=['id','code'])
        self.assertEqual(result.shape,(3,6));self.assertEqual(set(result['code']),{'a','b','c'})
        self.assertEqual(result.attrs['batch_import_report']['file_count'],3)

    def test_index_outer_unequal_length_preserves_order_and_columns(self):
        a=self.write('a.csv',pd.DataFrame({'a':[3,1,2]}));b=self.write('b.csv',pd.DataFrame({'b':['x','y']}))
        result=batch_import_and_merge([a,b],'merge',use_index=True)
        self.assertEqual(result['a'].tolist(),[3,1,2]);self.assertEqual(result.loc[:1,'b'].tolist(),['x','y'])
        self.assertTrue(pd.isna(result.loc[2,'b']));self.assertEqual(result.shape,(3,2))

    def test_how_inner_left_right_and_one_to_many(self):
        a=self.write('a.csv',pd.DataFrame({'id':[1,2],'a':[10,20]}))
        b=self.write('b.csv',pd.DataFrame({'id':[2,2,3],'b':[21,22,30]}))
        for how,ids in [('inner',[2,2]),('left',[1,2,2]),('right',[2,2,3]),('outer',[1,2,2,3])]:
            result=batch_import_and_merge([a,b],'merge',how)
            self.assertEqual(result['id'].tolist(),ids)
            self.assertEqual(bool(result.attrs['batch_import_report']['warnings']),how!='outer')

    def test_missing_key_never_silently_falls_back(self):
        a=self.write('a.csv',pd.DataFrame({'a':[1]}));b=self.write('b.csv',pd.DataFrame({'b':[2]}))
        with self.assertRaisesRegex(ValueError,'索引'):batch_import_and_merge([a,b],'merge')
        with self.assertRaisesRegex(ValueError,'关联键'):batch_import_and_merge([a,b],'merge',on='id')
        self.assertEqual(batch_import_and_merge([a,b],'merge',use_index=True).shape,(1,2))

    def test_null_keys_many_many_and_type_mismatch_rejected(self):
        for left,right in [(pd.DataFrame({'id':[1,np.nan]}),pd.DataFrame({'id':[1,2]})),
                           (pd.DataFrame({'id':[1,1]}),pd.DataFrame({'id':[1,1]})),
                           (pd.DataFrame({'id':[1,2]}),pd.DataFrame({'id':['a','b']}))]:
            # 单列 CSV 的完全空行会按旧读取契约跳过；附有效值以测试真实空键记录。
            paths=[self.write('a.csv',left.assign(payload_left=[1,2])),self.write('b.csv',right.assign(payload_right=[3,4]))]
            with self.assertRaises(ValueError):batch_import_and_merge(paths,'merge')

    def test_column_suffix_collision_keeps_unique_and_report(self):
        a=self.write('a.csv',pd.DataFrame({'id':[1],'x':[2],'x__文件1':[3]}))
        b=self.write('b.csv',pd.DataFrame({'id':[1],'x':[4]}))
        result=batch_import_and_merge([a,b],'merge')
        self.assertTrue(result.columns.is_unique);self.assertEqual(result.shape,(1,4))
        self.assertEqual(set(result.iloc[0]),{1,2,3,4})
        self.assertEqual(len(result.attrs['batch_import_report']['column_sources']),3)

    def test_bad_files_invalid_options_empty_header_and_atomic_read(self):
        paths=self.files()
        for files,options in [(str(paths[0]),{}),([paths[0]],{}),([paths[0],paths[0]],{}),
                              ([paths[0],self.folder/'absent.csv'],{}),(paths,{'how':'bad'}),
                              (paths,{'on':'id','use_index':True})]:
            with self.assertRaises(ValueError):batch_import_and_merge(files,'merge',**options)
        with self.assertRaises(ValueError):batch_import_and_merge(paths,'bad')
        for options in ({'on':42},{'on':[['id']]},{'on':[]},{'merge_type':[]}):
            if 'merge_type' in options:
                with self.assertRaises(ValueError):batch_import_and_merge(paths,options['merge_type'])
            else:
                with self.assertRaises(ValueError):batch_import_and_merge(paths,'merge',**options)
        bad=self.folder/'bad.csv';bad.write_text('x,y\n1,2,3\n',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'bad.csv'):batch_import_and_merge([paths[0],bad],'concat')

    def test_excel_first_sheet_and_header_only_and_inspection(self):
        a=self.folder/'a.xlsx'
        with pd.ExcelWriter(a) as writer:
            pd.DataFrame({'id':[1,2],'x':[3,4]}).to_excel(writer,index=False,sheet_name='first')
            pd.DataFrame({'ignored':[999]}).to_excel(writer,index=False,sheet_name='second')
        b=self.write('b.csv',pd.DataFrame(columns=['id','x']))
        result=batch_import_and_merge([a,b],'concat');self.assertEqual(result.shape,(2,2))
        info=inspect_batch_files([a,b]);self.assertEqual(info['common_columns'],['id','x']);self.assertEqual(info['default_key'],'id')
        self.assertTrue(info['headers_aligned']);self.assertEqual(info['files'][1]['rows'],0)

    def test_original_file_bytes_and_xls_reader_delegation(self):
        paths=self.files();before={p:p.read_bytes() for p in paths}
        batch_import_and_merge(paths,'concat')
        self.assertTrue(all(p.read_bytes()==v for p,v in before.items()))
        from src.core import file_converter as fc
        with patch.object(fc,'read_file',side_effect=[pd.DataFrame({'id':[1]}),pd.DataFrame({'id':[2]})]) as reader:
            result=batch_import_and_merge([self.folder/'a.xls',self.folder/'b.xls'],'concat')
            self.assertEqual(result['id'].tolist(),[1,2]);self.assertEqual(reader.call_count,2)


class BatchGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.errors=[];self.root.report_callback_exception=lambda *a:self.errors.append(str(a))
        self.app=DataOmniApp(self.root,ui_scale=1);self.root.update()
        self.paths=[self.folder/'a.csv',self.folder/'b.xlsx']
        export_data(pd.DataFrame({'id':[1,2],'a':[10,20]}),self.paths[0])
        export_data(pd.DataFrame({'id':[2,3],'b':[200,300]}),self.paths[1])
    def tearDown(self):
        self.app.close();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors,self.errors)
    def wait(self):
        deadline=time.monotonic()+15
        while self.app.busy:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def open(self):
        with patch('src.ui.main_gui.filedialog.askopenfilenames',return_value=tuple(map(str,self.paths))):
            self.app.batch_import_button.invoke();self.wait()
        self.assertIsNotNone(self.app.batch_dialog)
        return self.app.batch_dialog

    def test_cancel_selection_or_config_preserves_original(self):
        data=pd.DataFrame({'original':[1,2]});self.app._loaded(data,'original')
        with patch('src.ui.main_gui.filedialog.askopenfilenames',return_value=()):self.app.import_batch()
        self.assertIsNone(self.app.batch_dialog)
        dialog=self.open();self.assertTrue(dialog.confirm_button.instate(['disabled']))
        dialog.cancel_button.invoke();assert_frame_equal(self.app.session.current,data)
        self.assertEqual(self.app.session.operation_records,[])

    def test_concat_async_report_status_and_export_log(self):
        dialog=self.open();self.assertTrue(dialog.key_combo.instate(['disabled']))
        dialog.confirm_button.invoke();self.assertTrue(self.app.busy);self.assertTrue(dialog.confirm_button.instate(['disabled']))
        self.wait();self.assertIsNone(self.app.batch_dialog)
        self.assertEqual(self.app.session.current.shape,(4,3))
        self.assertIn('4 行 × 3 列',self.app.status_var.get());self.assertIn('表头不一致',self.app.status_var.get())
        self.assertEqual(len(self.app.session.operation_records),1)
        self.assertEqual(self.app.session.operation_records[0]['操作类型'],'批量导入与合并')
        self.assertIn('成功合并',self.app.log.get('1.0','end'))
        self.assertEqual(len(self.app.data_tree.get_children()),4)
        from src.core.optimization_support import export_operation_log
        path=export_operation_log(self.app.session.operation_records,self.folder/'operations.csv')
        self.assertIn('批量导入与合并',path.read_text(encoding='utf-8-sig'))

    def test_key_merge_and_downstream_clean_model_fields(self):
        dialog=self.open();dialog.mode.set('横向连接（左右拼）')
        self.assertFalse(dialog.key_combo.instate(['disabled']));self.assertEqual(dialog.key.get(),'id')
        dialog.confirm();self.wait()
        self.assertEqual(self.app.session.current.shape,(3,3))
        self.assertEqual(self.app.session.current['id'].tolist(),[1,2,3])
        self.assertIn('a',self.app.model_panel.features.names)
        self.assertIn('b',self.app.viz_features.names)
        self.assertEqual(self.app.session.original.shape,(3,3))

    def test_index_no_common_and_repeated_open(self):
        export_data(pd.DataFrame({'other':[4,5,6]}),self.paths[1])
        dialog=self.open();dialog.mode.set('横向连接（左右拼）')
        self.assertEqual(dialog.key_mode.get(),'按索引（行位置）拼接')
        self.app.import_batch();self.assertIs(self.app.batch_dialog,dialog)
        dialog.confirm();self.wait();self.assertEqual(self.app.session.current.shape,(3,3))
        self.assertIn('不保证',self.app.status_var.get())

    def test_file_changed_failure_preserves_session_and_dialog_retry(self):
        data=pd.DataFrame({'old':[1]});self.app._loaded(data,'old');dialog=self.open()
        dialog.mode.set('横向连接（左右拼）');dialog.replace_confirm.set(True)
        export_data(pd.DataFrame({'different':[3,4]}),self.paths[1])
        with patch.object(self.app,'error') as error:
            dialog.confirm();self.wait();error.assert_called_once()
        assert_frame_equal(self.app.session.current,data)
        self.assertIn('合并失败',dialog.message.get());self.assertFalse(dialog.confirm_button.instate(['disabled']))
        dialog.key_mode.set('按索引（行位置）拼接');dialog.confirm();self.wait()
        self.assertIsNone(self.app.batch_dialog)

    def test_bad_input_before_dialog_and_close_safely(self):
        with patch('src.ui.main_gui.filedialog.askopenfilenames',return_value=(str(self.paths[0]),)),patch.object(self.app,'error') as error:
            self.app.import_batch();self.wait();error.assert_called_once()
        self.assertIsNone(self.app.batch_dialog);self.assertIsNone(self.app.session.current)
        dialog=self.open();dialog.close();self.assertIsNone(self.app.batch_dialog)

    def test_four_themes_scaled_dialog_in_bounds(self):
        dialog=self.open()
        for key in THEMES:
            self.app.set_theme(key);self.root.update()
            self.assertEqual(dialog.files.cget('bg'),THEMES[key]['canvas'])
        self.assertTrue(dialog.confirm_button.winfo_ismapped())
        self.assertLessEqual(dialog.confirm_button.winfo_rooty()+dialog.confirm_button.winfo_height(),dialog.win.winfo_rooty()+dialog.win.winfo_height())


if __name__=='__main__':unittest.main(verbosity=2)
