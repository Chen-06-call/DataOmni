"""Native dialog dispatch, persistent directory memory, and workflow compatibility."""
from pathlib import Path
import gc
import json
import tempfile
import time
import tkinter as tk
from tkinter import filedialog
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import pandas as pd
from src.paths import PROJECT_ROOT
from src.ui.file_dialogs import FileDialogHistory, native_file_dialog
from src.ui.main_gui import DataOmniApp
from src.ui.themed_dialogs import _original, install


class NativeDialogMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.temp.name)
        self.a=self.folder/'含空格 文件';self.b=self.folder/'导出';self.a.mkdir();self.b.mkdir()
        self.file=self.a/'客户 数据.csv';self.file.write_text('id,金额\n1,20\n',encoding='utf-8')
        self.root=tk.Tcl();self.app=SimpleNamespace(root=self.root,persistent=True,user_directory=self.folder)

    def tearDown(self):self.temp.cleanup()

    def test_original_native_called_with_options_and_success_persisted(self):
        backend=Mock(return_value=str(self.file));types=[('CSV','*.csv'),('Excel',('*.xlsx','*.xls'))]
        result=native_file_dialog(self.app,'askopenfilename',backend,title='打开本地表格',filetypes=types)
        self.assertEqual(result,str(self.file));self.assertIs(backend.call_args.kwargs['parent'],self.root)
        self.assertEqual(backend.call_args.kwargs['filetypes'],types)
        self.assertEqual(backend.call_args.kwargs['title'],'打开本地表格')
        memory=FileDialogHistory(self.folder/'file_dialogs.json')
        self.assertEqual(memory.initial_directory('askopenfilename'),str(self.a.resolve()))

    def test_relaunch_and_shared_single_multi_directory_memory(self):
        native_file_dialog(self.app,'askopenfilename',Mock(return_value=str(self.file)))
        app=SimpleNamespace(root=self.root,persistent=True,user_directory=self.folder)
        backend=Mock(return_value=())
        self.assertEqual(native_file_dialog(app,'askopenfilenames',backend),())
        self.assertEqual(backend.call_args.kwargs['initialdir'],str(self.a.resolve()))

    def test_save_and_directory_remember_separately_and_keep_extension(self):
        target=self.b/'报告.docx';backend=Mock(return_value=str(target))
        native_file_dialog(self.app,'asksaveasfilename',backend,initialfile='报告.docx',defaultextension='.docx')
        self.assertEqual(backend.call_args.kwargs['initialfile'],'报告.docx')
        self.assertEqual(backend.call_args.kwargs['defaultextension'],'.docx')
        directory=Mock(return_value=str(self.a));native_file_dialog(self.app,'askdirectory',directory)
        self.assertTrue(directory.call_args.kwargs['mustexist'])
        memory=self.app._file_dialog_history
        self.assertEqual(memory.initial_directory('asksaveasfilename'),str(self.b.resolve()))
        self.assertEqual(memory.initial_directory('askdirectory'),str(self.a.resolve()))

    def test_explicit_directory_wins_and_missing_or_blank_directory_falls_back(self):
        history=FileDialogHistory();history.remember('askopenfilename',str(self.file))
        self.assertEqual(history.initial_directory('askopenfilename',self.b),str(self.b.resolve()))
        for value in ('',str(self.folder/'removed')):
            self.assertEqual(history.initial_directory('askopenfilename',value),str(self.a.resolve()))

    def test_cancel_and_native_error_do_not_overwrite_directory_memory(self):
        native_file_dialog(self.app,'askopenfilename',Mock(return_value=str(self.file)))
        path=self.folder/'file_dialogs.json';previous=path.read_bytes()
        self.assertEqual(native_file_dialog(self.app,'askopenfilename',Mock(return_value=''),initialdir=self.b),'')
        self.assertEqual(native_file_dialog(self.app,'askopenfilenames',Mock(return_value=())),())
        with self.assertRaises(tk.TclError):native_file_dialog(self.app,'askdirectory',Mock(side_effect=tk.TclError('failed')))
        self.assertEqual(path.read_bytes(),previous)

    def test_unicode_spaces_and_tcl_multi_result_are_preserved(self):
        second=self.a/'第二个 数据.xlsx';second.touch()
        value=self.root.call('list',str(self.file),str(second))
        result=native_file_dialog(self.app,'askopenfilenames',Mock(return_value=value))
        self.assertEqual(result,(str(self.file),str(second)))
        serialized='{'+str(self.file).replace('\\','/')+'} {'+str(second).replace('\\','/')+'}'
        result=native_file_dialog(self.app,'askopenfilenames',Mock(return_value=serialized))
        self.assertEqual(tuple(Path(p) for p in result),(self.file,second))

    def test_corrupt_preferences_and_disappeared_paths(self):
        path=self.folder/'file_dialogs.json'
        for text in ('bad','[]','{"last_directories": [], "recent_directories": false}'):
            path.write_text(text,encoding='utf-8');history=FileDialogHistory(path)
            self.assertTrue(Path(history.initial_directory('askopenfilename')).is_dir())
        history=FileDialogHistory(path);history.remember('askdirectory',str(self.b));self.b.rmdir()
        self.assertNotEqual(history.initial_directory('askdirectory'),str(self.b))

    def test_history_bounded_deduplicated_and_file_paths_not_stored(self):
        history=FileDialogHistory(self.folder/'file_dialogs.json')
        for i in range(15):
            directory=self.folder/str(i);directory.mkdir();history.remember('askdirectory',str(directory))
        history.remember('askdirectory',str(directory))
        self.assertEqual(len(history.recent),10);self.assertEqual(len(set(history.recent)),10)
        history.remember('askopenfilename',str(self.file))
        self.assertNotIn(self.file.name,history.path.read_text(encoding='utf-8'))

    def test_unwritable_history_does_not_discard_valid_selection(self):
        with patch('src.ui.file_dialogs.os.replace',side_effect=PermissionError('locked')),self.assertLogs('src.ui.file_dialogs',level='WARNING'):
            result=native_file_dialog(self.app,'askopenfilename',Mock(return_value=str(self.file)))
        self.assertEqual(result,str(self.file));self.assertFalse(list(self.folder.glob('file-dialogs-*.tmp')))

    def test_nonpersistent_app_never_writes_user_configuration(self):
        self.app.persistent=False
        native_file_dialog(self.app,'askopenfilename',Mock(return_value=str(self.file)))
        self.assertFalse((self.folder/'file_dialogs.json').exists())


class NativeDialogWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        install()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.root.update()
        self.errors=[];self.root.report_callback_exception=lambda *e:self.errors.append(str(e))
        self.source=self.folder/'first.csv';pd.DataFrame({'id':[1,2],'金额':[10,20]}).to_csv(self.source,index=False)
        self.second=self.folder/'second.xlsx';pd.DataFrame({'id':[3],'金额':[30]}).to_excel(self.second,index=False)

    def tearDown(self):
        self.app.close(force=True);gc.collect();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors)

    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def test_main_import_dispatches_to_native_and_keeps_async_parser(self):
        backend=Mock(return_value=str(self.source))
        with patch.dict(_original,{'file_askopenfilename':backend}):self.app.import_file()
        self.assertTrue(self.app.busy);self.wait()
        self.assertEqual(len(self.app.session.current),2)
        self.assertEqual(backend.call_args.kwargs['title'],'打开本地表格')
        self.assertIn(('CSV','*.csv'),backend.call_args.kwargs['filetypes'])
        self.assertIsNone(self.app._file_dialog_history.path)

    def test_batch_selection_reaches_existing_merge_configuration(self):
        backend=Mock(return_value=(str(self.source),str(self.second)))
        with patch.dict(_original,{'file_askopenfilenames':backend}):self.app.import_batch()
        self.wait();self.assertIsNotNone(self.app.batch_dialog)
        self.assertEqual(len(self.app.batch_dialog.inspection['paths']),2)
        self.app.batch_dialog.confirm();self.wait()
        self.assertEqual(len(self.app.session.current),3)

    def test_repeated_install_and_four_themes_keep_original_native_dispatch(self):
        original=dict(_original)
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
            self.app.set_theme(theme);install()
            backend=Mock(return_value='')
            for kind in ('askopenfilename','askopenfilenames','asksaveasfilename','askdirectory'):
                with patch.dict(_original,{'file_'+kind:backend}):getattr(filedialog,kind)(parent=self.root)
            self.assertEqual(backend.call_count,4)
            self.assertFalse(any(isinstance(w,tk.Toplevel) for w in self.root.winfo_children()))
        self.assertIs(_original['file_askopenfilename'],original['file_askopenfilename'])

    def test_nested_dialog_owner_is_preserved_and_cancel_keeps_data(self):
        self.app._loaded(pd.DataFrame({'id':[1]}),'current.csv');before=self.app.session.current
        self.app.open_database();win=self.app.database_dialog.win;backend=Mock(return_value='')
        with patch.dict(_original,{'file_askopenfilename':backend}):self.app.database_dialog.choose_file()
        self.assertIs(backend.call_args.kwargs['parent'],win)
        self.assertIs(self.app.session.current,before)


if __name__=='__main__':unittest.main(verbosity=2)
