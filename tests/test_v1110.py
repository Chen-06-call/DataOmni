"""1.11.0 engineering: workflow/state transactions, held-out explanations and local recovery."""
import gc,json,os,subprocess,sys,tempfile,threading,time,tkinter as tk,unittest
from tkinter import ttk
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from unittest.mock import patch
import numpy as np,pandas as pd
from pandas.testing import assert_frame_equal
from src.core.data_session import DataSession
from src.core.workflow_templates import TemplateStore,recipe,replay_pipeline,validate_steps,validate_style,apply_figure_style
from src.core.user_workspace import UserWorkspace
from src.core.sampling import sample_data,export_split
from src.core import data_cleaner as cleaner
from src.core.model_trainer import train_regression,train_classification,explain_model
from src.ui.main_gui import DataOmniApp

def frame():
    return pd.DataFrame({'id':range(60),'age':np.arange(60,dtype=float)+20,'income':np.arange(60,dtype=float)*100+1000,
                         'group':['甲','乙','丙']*20,'region':['东','西']*30,'tags':['a,b']*60,'phone':['13912345678']*60},index=[5]*60)

def steps():
    return [recipe('重复值去重',[],{}),recipe('缺失值处理',['age'],{'策略':'median'}),
            recipe('异常值处理',['income'],{'方法':'iqr','操作':'median'}),
            recipe('多值字段拆分',['tags'],{'分隔符':',','去除括号/引号':True}),
            recipe('特征工程/连续值分箱',['age'],{'分箱数量':3,'区间标签':True,'新列':'年龄段'}),
            recipe('特征工程/特征交叉',['group','region'],{'新列':'群体地区'}),
            recipe('数据脱敏',['phone'],{'保留前':3,'保留后':4})]

class EngineeringCoreTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'草稿');self.folder=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_pipeline_all_steps_atomic_and_undo(self):
        session=DataSession();f=frame();f.iloc[0,1]=np.nan;session.load(f,'new.csv')
        replay_pipeline(session,steps(),'完整清洗')
        self.assertEqual(len(session.current),120);self.assertIn('群体地区',session.current);self.assertIn('年龄段',session.current)
        self.assertEqual(session.current.phone.iloc[0],'139****5678');self.assertFalse(session.current.age.isna().any())
        self.assertEqual(len(session.pipeline_steps),7);self.assertTrue(any('7/7' in h for h in session.history))
        session.undo();assert_frame_equal(session.current,f);self.assertEqual(session.pipeline_steps,[])
    def test_pipeline_failure_and_cancel_preserve_current(self):
        session=DataSession();session.load(frame(),'new.csv');original=session.current
        broken=steps()+[recipe('缺失值处理',['absent'],{'策略':'mean'})]
        with self.assertRaisesRegex(ValueError,'当前缺少'):replay_pipeline(session,broken,'bad')
        self.assertIs(session.current,original);self.assertFalse(session.operation_records)
        with self.assertRaisesRegex(ValueError,'取消'):replay_pipeline(session,steps(),'cancel',cancelled=lambda:True)
        self.assertIs(session.current,original)
    def test_template_store_roundtrip_override_delete_validation(self):
        store=TemplateStore(self.folder);store.save('cleaning','电影清洗',steps())
        self.assertEqual(store.get('cleaning','电影清洗'),steps())
        with self.assertRaisesRegex(ValueError,'同名'):store.save('cleaning','电影清洗',steps())
        store.save('cleaning','电影清洗',steps()[:2],overwrite=True);self.assertEqual(len(store.get('cleaning','电影清洗')),2)
        store.delete('cleaning','电影清洗');self.assertFalse(store.names('cleaning'))
        with self.assertRaises(ValueError):store.save('cleaning','unknown',[recipe('unsupported',[],{})])
    def test_recorded_steps_and_undo_consistency(self):
        s=DataSession();s.load(frame(),'s');s.commit(cleaner.remove_duplicates(s.current),'去重',operation_type='重复值去重')
        s.commit(cleaner.mask_columns(s.current,['phone'],3,4),'脱敏',operation_type='数据脱敏',fields=['phone'],parameters={'保留前':3,'保留后':4})
        self.assertEqual(len(s.pipeline_steps),2);s.undo();self.assertEqual(len(s.pipeline_steps),1)
        s.reset();self.assertFalse(s.pipeline_steps)
    def test_rename_replay_preserves_original_headers(self):
        s=DataSession();s.load(frame(),'s');s.rename_headers({'age':'年龄'})
        saved=s.pipeline_steps;new=DataSession();new.load(frame(),'n');replay_pipeline(new,saved,'rename');new.restore_headers()
        self.assertIn('age',new.current);self.assertNotIn('年龄',new.current)
    def test_style_roundtrip_color_size_export_dpi(self):
        from src.core.chart_generator import generate_chart,save_chart
        style=validate_style(dict(title='收入分析',xlabel='年龄',ylabel='收入',color='#da1e28',width=9,height=5,dpi=240))
        store=TemplateStore(self.folder);store.save('styles','红色简报',style)
        f=generate_chart(frame(),'scatter','age','income',style=store.get('styles','红色简报'))
        self.assertEqual(f.get_size_inches().tolist(),[9,5]);self.assertEqual(f.dataomni_export_dpi,240)
        self.assertEqual(f._suptitle.get_text(),'收入分析')
        for ext in ('png','jpg','svg'):save_chart(f,self.folder/f'chart.{ext}');self.assertTrue((self.folder/f'chart.{ext}').is_file())
        f.clear()
        with self.assertRaises(ValueError):validate_style({'color':'wrong'})
    def test_random_and_stratified_sampling_reproducible_exact(self):
        f=frame();before=f.copy(deep=True)
        a=sample_data(f,count=17,seed=5);assert_frame_equal(a,sample_data(f,count=17,seed=5))
        b=sample_data(f,count=17,seed=5,stratify='group');self.assertEqual(len(b),17);self.assertEqual(b.group.nunique(),3)
        self.assertEqual(len(sample_data(f,fraction=.25)),15);assert_frame_equal(f,before)
    def test_sampling_rare_null_and_bad_input(self):
        f=frame();f.loc[:,'group']=['x']*58+['rare',None]
        s=sample_data(f,count=3,stratify='group');self.assertEqual(s.group.fillna('NULL').nunique(),3)
        for kwargs in ({'count':0},{'count':61},{'count':2,'stratify':'group'},{'fraction':2},{'count':3,'seed':-1}):
            with self.assertRaises(ValueError):sample_data(f,**kwargs)
    def test_real_split_preserves_positions_and_export_metadata(self):
        f=frame();result=train_regression(f,'income',['age'],random_state=23)
        positions=result.split_info
        assert_frame_equal(result.test_data,f.iloc[positions['test_positions']])
        self.assertFalse(set(positions['test_positions'])&set(positions['train_positions']))
        paths,record=export_split(result,self.folder/'train.csv',self.folder/'test.xlsx')
        self.assertTrue(all(p.exists() for p in paths));self.assertEqual(record['random_seed'],23);self.assertEqual(record['test_size'],.2)
        self.assertEqual(len(pd.read_csv(paths[0]))+len(pd.read_excel(paths[1])),60)
        self.assertTrue((self.folder/'train.csv.split.json').is_file())
        for fig in result.figures.values():fig.clear()
    def test_coefficients_permutation_and_pdp_on_held_out_data(self):
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        f=frame();result=train_regression(f,'income',['age','id'])
        self.assertIn('线性模型系数',result.figures);before=result.explain_X.copy()
        charts=explain_model(result,['id']);self.assertEqual(set(charts),{'置换重要性','部分依赖 PDP'})
        for fig in charts.values():FigureCanvasAgg(fig).draw();fig.clear()
        assert_frame_equal(result.explain_X,before)
        for fig in result.figures.values():fig.clear()
    def test_classification_explanation_and_split_labels(self):
        result=train_classification(frame(),'group',['age','region'])
        self.assertIn('线性模型系数',result.figures);self.assertIn('group',result.test_data)
        figures=explain_model(result,['age']);self.assertEqual(len(figures),2)
        for fig in [*figures.values(),*result.figures.values()]:fig.clear()
    def test_workspace_roundtrip_full_state_and_authentication(self):
        store=UserWorkspace(self.folder);s=DataSession();s.load(frame(),'d');s.rename_headers({'age':'年龄'})
        s.apply_filter([{'column':'年龄','operator':'>=','value':30}]);store.save(store.snapshot(s,{'kind':'scatter'}))
        restored=store.load();assert_frame_equal(restored['session'].current,s.current)
        restored['session'].undo();self.assertIn('年龄',restored['session'].current)
        data=store.recovery_path.read_bytes();store.recovery_path.write_bytes(data[:-1]+bytes([data[-1]^1]))
        with self.assertRaisesRegex(ValueError,'校验'):store.load()
        store.discard();self.assertFalse(store.recovery_path.exists())
    def test_recent_files_de_duplicate_sheet_clear(self):
        store=UserWorkspace(self.folder);a=self.folder/'a.csv';a.write_text('x\n1');b=self.folder/'b.xlsx';b.write_bytes(b'x')
        store.add_recent(a);store.add_recent(b,'第二页');store.add_recent(a)
        self.assertEqual(len(store.recent()),2);self.assertEqual(store.recent()[1]['sheet'],'第二页')
        store.clear_recent();self.assertFalse(store.recent())
    def test_friendly_errors_and_private_diagnostics(self):
        from src.ui.friendly_errors import friendly_error,log_exception
        self.assertIn('Excel',friendly_error(PermissionError('internal')))
        self.assertIn('表头',friendly_error(KeyError('age')))
        exc=RuntimeError('secret technical detail');self.assertNotIn('secret',friendly_error(exc));log_exception(exc,self.folder)
        self.assertIn('secret technical detail',(self.folder/'diagnostics.log').read_text(encoding='utf-8'))
    def test_no_heavy_modules_imported_for_initial_window(self):
        code="import sys,tkinter as tk; from src.ui.main_gui import DataOmniApp; r=tk.Tk(); a=DataOmniApp(r,ui_scale=1); assert not any(n in sys.modules for n in ('sklearn','seaborn','plotly','snownlp','wordcloud','mlxtend')); a.close(force=True)"
        subprocess.run([sys.executable,'-X','utf8','-c',code],cwd=ROOT,check=True,timeout=30,capture_output=True)


class EngineeringUiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'草稿');self.folder=Path(self.tmp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900');self.root.update()
        self.errors=[];self.root.report_callback_exception=lambda *a:self.errors.append(str(a));self.dialog=patch('src.ui.main_gui.messagebox.showerror');self.error=self.dialog.start()
        self.app._loaded(frame(),'test.csv')
    def wait(self):
        until=time.monotonic()+50
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),until)
        self.root.update()
    def tearDown(self):
        if not self.app.closed:self.wait();self.app.close(force=True)
        gc.collect();self.dialog.stop();self.pref.stop();self.tmp.cleanup();self.assertFalse(self.errors,self.errors)
    def test_ui_pipeline_save_load_replay_and_undo(self):
        a=self.app;a.deduplicate();self.wait();a.open_clean_templates();a.pipeline_name.set('日常清洗');a.pipeline_save_button.invoke()
        self.assertIn('日常清洗',a.template_store.names('cleaning'))
        a.pipeline_replay_button.invoke();self.wait();self.error.assert_not_called();self.assertIn('重放',a.status_var.get());a.undo();self.wait()
        self.assertEqual(len(a.session.current),60)
    def test_style_apply_batch_snapshot_and_reports(self):
        a=self.app;a.open_styles();a.chart_title_var.set('模板图表');a.chart_width_var.set('9');a.style_edit_name.set('周报');a.style_save_button.invoke()
        a.chart_title_var.set('其他');a.apply_selected_style();self.assertEqual(a.chart_title_var.get(),'模板图表')
        a.kind_var.set('柱状图');a.x_var.set('group');a.y_var.set('');a.multi_views.add_current();a.multi_views.generate();self.wait()
        self.assertEqual(a.figure.dataomni_style['width'],9);self.assertEqual(a.figure.dataomni_style['title'],'模板图表')
        from src.core.chart_generator import save_chart
        save_chart(a.figure,self.folder/'styled.png',dpi=100)
        from PIL import Image
        with Image.open(self.folder/'styled.png') as image:self.assertGreater(image.width,800)
    def test_sampling_ui_export_and_undo(self):
        a=self.app;a.open_sampling();mode,unit,amount,seed,group=a.sample_variables
        mode.set('分层抽样');unit.set('样本数');amount.set('12');group.set('group');seed.set('7')
        a.sample_load_button.invoke();self.wait();self.assertEqual(len(a.session.current),12);a.undo();self.wait();self.assertEqual(len(a.session.current),60)
        with patch('src.ui.engineering_tools.filedialog.asksaveasfilename',return_value=str(self.folder/'sample.csv')):
            a.sample_export_button.invoke();self.wait()
        self.assertEqual(len(pd.read_csv(self.folder/'sample.csv')),12)
    def test_model_explanation_ui_and_real_split_export(self):
        a=self.app;p=a.model_panel;p.task_var.set('回归');p.target_var.set('income');p.features.clear()
        p.features.selection_set(p.features.names.index('age'));p.start();self.wait();p.open_explanation()
        p.pdp_fields.selection_set(0);p.explain_generate_button.invoke();self.wait();self.error.assert_not_called()
        self.assertIn('部分依赖 PDP',p.result.figures)
        with patch('src.ui.engineering_tools.filedialog.asksaveasfilename',side_effect=[str(self.folder/'train.csv'),str(self.folder/'test.csv')]):a.export_model_split();self.wait()
        self.assertTrue((self.folder/'train.csv.split.json').exists())
    def test_recovery_prompt_restore_and_discard(self):
        a=self.app;a.deduplicate();self.wait();a.chart_title_var.set('未完成的图')
        a.workspace.save(a.workspace.snapshot(a.session,a.recovery_config()));before=a.session.current.copy()
        a.session.load(pd.DataFrame({'other':[1]}),'different');a.refresh();a.start_recovery();self.root.update()
        a.recovery_restore_button.invoke();self.wait();self.error.assert_not_called();assert_frame_equal(a.session.current,before)
        self.assertEqual(a.chart_title_var.get(),'未完成的图');self.assertEqual(len(a.session.pipeline_steps),1)
        a.start_recovery();a.recovery_discard_button.invoke();self.assertFalse(a.workspace.recovery_path.exists())
    def test_exit_async_save_and_next_launch_state(self):
        a=self.app;a.persistent=True;a.chart_title_var.set('退出保存');a.close()
        until=time.monotonic()+20
        while not a.closed:self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),until)
        saved=a.workspace.load();self.assertEqual(saved['config']['style']['title'],'退出保存');assert_frame_equal(saved['session'].current,frame())
    def test_checkpoint_abrupt_stop_restore_disable(self):
        a=self.app;a.persistent=True;a.checkpoint()
        until=time.monotonic()+10
        while not a.workspace.recovery_path.exists():self.root.update();time.sleep(.02);self.assertLess(time.monotonic(),until)
        snapshot=a.workspace.load();assert_frame_equal(snapshot['session'].current,a.session.current)
        a.disable_recovery();until=time.monotonic()+10
        while a.workspace.recovery_path.exists():self.root.update();time.sleep(.02);self.assertLess(time.monotonic(),until)
    def test_four_theme_toplevel_menu_and_settings_switch(self):
        a=self.app;a.open_clean_templates();a.open_styles();a.open_sampling();a.open_recent()
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
            a.set_theme(theme);self.root.update()
            for win in a._engineering_windows:self.assertEqual(win.cget('background'),a.colors['canvas'])
            a.open_chart_toolbox();self.assertEqual(a.chart_toolbox.cget('background'),a.colors['canvas']);a.chart_toolbox.destroy()
        a.open_settings();page=a.settings_frame;page.auto_restore.set(False);page.save();self.assertFalse(a.preferences['auto_restore'])
    def test_themed_confirm_dialog_is_readable_and_returns(self):
        from src.ui.themed_dialogs import modal
        a=self.app
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
            a.set_theme(theme)
            def accept():
                wins=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)]
                win=wins[-1];self.assertEqual(win.cget('background'),a.colors['canvas'])
                for child in win.winfo_children():
                    for row in child.winfo_children():
                        for b in row.winfo_children():
                            if isinstance(b,ttk.Button) and b.cget('text')=='是':b.invoke();return
            self.root.after(80,accept);self.assertTrue(modal(a,'确认清洗','将清洗当前数据，是否继续？','askyesno'))

    def test_theme_file_open_multi_save_and_color_dialog(self):
        from src.ui.themed_files import ColorPicker
        from src.ui.themed_dialogs import _original
        from src.ui.themed_dialogs import install
        install()
        from tkinter import filedialog
        from unittest.mock import Mock
        a=self.app
        source=self.folder/'source.csv';frame().to_csv(source,index=False)
        second=self.folder/'second.csv';frame().to_csv(second,index=False)
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
            a.set_theme(theme)
            native=Mock(return_value=str(source.resolve()))
            with patch.dict(_original,{'file_askopenfilename':native}):
                self.assertEqual(filedialog.askopenfilename(parent=a.root,initialdir=self.folder,filetypes=[('CSV','*.csv')]),str(source.resolve()))
            self.assertIs(native.call_args.kwargs['parent'],a.root)
            color=ColorPicker(a,'#0f62fe');self.assertEqual(color.win.cget('background'),a.colors['canvas']);color.value.set('#24a148');color.accept();self.assertEqual(color.result[1],'#24a148')
        with patch.dict(_original,{'file_askopenfilenames':Mock(return_value=(str(source),str(second)))}):
            self.assertEqual(len(filedialog.askopenfilenames(parent=a.root,filetypes=[('CSV','*.csv')])),2)
        with patch.dict(_original,{'file_asksaveasfilename':Mock(return_value=str(self.folder/'exported.xlsx'))}):
            self.assertTrue(filedialog.asksaveasfilename(parent=a.root,filetypes=[('CSV','*.csv'),('Excel','*.xlsx')],defaultextension='.csv').endswith('.xlsx'))

if __name__=='__main__':unittest.main()
