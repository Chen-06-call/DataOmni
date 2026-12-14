"""1.10.0 interaction, current-subset semantics, cancellation and bounded previews."""
import gc
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from src.core.table_analysis import filter_frame, create_pivot, pivot_export_frame, pivot_heatmap
from src.core.data_session import DataSession
from src.core.chart_generator import generate_chart
from src.ui.file_drop import validate_drop_paths
from src.ui.main_gui import DataOmniApp
from src.paths import PROJECT_ROOT


def fixture():
    return pd.DataFrame({'id':[5,2,4,1,3,6], 'value':[5.,2.,4.,1.,3.,np.nan],
                         'group':['A','A','B','B','A',None], 'region':['东','西','东','西','东','西']},index=[7]*6)


class TableAnalysisTests(unittest.TestCase):
    def test_all_numeric_operators_and_boundaries(self):
        f=fixture()
        for op,value,count in [('>=',3,3),('<=',3,3),('>',3,2),('<',3,2),('等于',3,1)]:
            with self.subTest(op=op):self.assertEqual(len(filter_frame(f,[{'column':'value','operator':op,'value':value}])),count)
        self.assertEqual(len(filter_frame(f,[{'column':'value','operator':'between','value':2,'upper':4}])),3)

    def test_text_literal_null_and_boolean_combinations(self):
        f=fixture()
        rules=[{'column':'group','operator':'等于','value':'A'}, {'column':'value','operator':'>=','value':4}]
        self.assertEqual(len(filter_frame(f,rules,'AND')),1)
        self.assertEqual(len(filter_frame(f,rules,'OR')),4)
        self.assertEqual(len(filter_frame(f,[{'column':'group','operator':'为空'}])),1)
        self.assertEqual(len(filter_frame(f,[{'column':'group','operator':'非空'}])),5)
        self.assertEqual(len(filter_frame(f,[{'column':'group','operator':'文本包含','value':'.'}])),0)
        self.assertEqual(len(filter_frame(f,[{'column':'group','operator':'文本包含','value':'a'}])),3)

    def test_invalid_filter_is_pure(self):
        f=fixture();before=f.copy()
        for rule in [{'column':'missing','operator':'>=','value':2}, {'column':'group','operator':'>=','value':2},
                     {'column':'value','operator':'between','value':4,'upper':2}, {'column':'value','operator':'>=','value':'bad'}]:
            with self.assertRaises(ValueError):filter_frame(f,[rule])
            assert_frame_equal(f,before)

    def test_pivot_aggregates_exports_and_heatmap(self):
        f=fixture();before=f.copy()
        for mode in ('均值','求和','计数','最大','最小'):
            table=create_pivot(f,'group','region','value',mode)
            self.assertEqual(pivot_export_frame(table).shape[1],len(table.columns)+1)
            self.assertTrue(pivot_heatmap(table).axes)
        self.assertEqual(create_pivot(f,'group','region','value','求和').loc['A','东'],8)
        assert_frame_equal(f,before)

    def test_pivot_validation(self):
        for args in [('group','group','value','均值'),('group','region','group','均值')]:
            with self.assertRaises(ValueError):create_pivot(fixture(),*args)

    def test_filter_session_restores_prefilter_cleaning_and_names(self):
        s=DataSession();s.load(fixture(),'source');s.commit(s.current.iloc[:5].copy(),'先清洗')
        base=s.current.copy();s.apply_filter([{'column':'value','operator':'>=','value':3}])
        s.rename_headers({'value':'数值'});s.clear_filter()
        assert_frame_equal(s.current,base.rename(columns={'value':'数值'}))
        s.restore_headers();assert_frame_equal(s.current,base)
        assert_frame_equal(s.original,fixture())

    def test_empty_filter_and_reapplication_are_atomic(self):
        s=DataSession();s.load(fixture(),'x')
        with self.assertRaises(ValueError):s.apply_filter([{'column':'value','operator':'>','value':100}])
        self.assertIsNone(s.filter_base)
        s.apply_filter([{'column':'value','operator':'>=','value':4}]);self.assertEqual(len(s.current),2)
        s.apply_filter([{'column':'value','operator':'>=','value':2}]);self.assertEqual(len(s.current),4)
        s.clear_filter();self.assertEqual(len(s.current),6)

    def test_filter_undo_restores_filter_state_and_header_identity(self):
        s=DataSession();s.load(fixture(),'x')
        rule=[{'column':'value','operator':'>=','value':3}]
        s.apply_filter(rule);s.undo();self.assertIsNone(s.filter_base)
        s.apply_filter(rule);s.rename_headers({'value':'数值'});s.undo()
        self.assertIn('value',s.filter_base);self.assertNotIn('数值',s.filter_base)
        subset=s.current.copy();s.clear_filter();s.undo()
        assert_frame_equal(s.current,subset);self.assertIsNotNone(s.filter_base)

    def test_manual_name_collision_with_prefilter_column_is_rejected(self):
        s=DataSession();s.load(fixture(),'x');s.apply_filter([{'column':'value','operator':'>','value':2}])
        s.commit(s.current.drop(columns=['region']),'删列')
        with self.assertRaises(ValueError):s.rename_headers({'group':'region'})
        self.assertTrue(s.filter_base.columns.is_unique)


class InteractionUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿')
        self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.error_patch=patch('tkinter.messagebox.showerror',side_effect=lambda *a,**k: self.errors.append(str(a)));self.error_patch.start()
        self.root=tk.Tk();self.errors=[];self.root.report_callback_exception=lambda *a:self.errors.append(str(a))
        self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900')
        self.app._loaded(fixture(),'fixture');self.root.update()

    def wait(self):
        end=time.monotonic()+40
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),end)
        self.root.update()

    def tearDown(self):
        self.wait();self.app.close(force=True);gc.collect();self.pref.stop();self.error_patch.stop();self.temp.cleanup()
        self.assertFalse(self.errors,self.errors)

    def test_drag_native_registration_csv_excel_and_errors(self):
        self.assertTrue(self.app.file_drop.registered)
        f=fixture();csv=self.folder/'中文 文件.csv';f.to_csv(csv,index=False)
        self.app.import_dropped([csv]);self.wait();assert_frame_equal(self.app.session.current,f.reset_index(drop=True))
        excel=self.folder/'excel.xlsx';f.to_excel(excel,index=False)
        with patch.object(self.app,'_choose_sheet') as choose:
            self.app.import_dropped([excel]);self.wait();choose.assert_called_once()
        bad=self.folder/'wrong.txt';bad.write_text('x')
        with self.assertRaisesRegex(ValueError,'格式'):validate_drop_paths([bad])
        with self.assertRaises(ValueError):validate_drop_paths([self.folder/'missing.csv'])

    def test_native_ole_hdrop_hover_and_drop_callbacks(self):
        from tests.native_drop_fixture import FileDataObject
        path=self.folder/'真实 OLE 路径.csv';fixture().to_csv(path,index=False)
        native=FileDataObject(self.app.file_drop,[path])
        self.assertEqual(native.enter(),1)
        self.assertIn('释放以导入',self.app.status_var.get())
        self.assertEqual(native.drop(),1);self.root.update();self.wait()
        self.assertEqual(self.app.session.source,str(path))
        assert_frame_equal(self.app.session.current,fixture().reset_index(drop=True))

    def test_drop_multiple_files_uses_existing_merge(self):
        paths=[]
        for i in range(2):
            p=self.folder/f'{i}.csv';fixture().to_csv(p,index=False);paths.append(p)
        self.app.import_dropped(paths);self.wait();dialog=self.app.batch_dialog
        self.assertIsNotNone(dialog);dialog.replace_confirm.set(True);dialog.confirm();self.wait()
        self.assertEqual(len(self.app.session.current),12)

    def test_sort_visibility_width_alignment_and_search_preserved(self):
        app=self.app;nav=app.preview_navigation
        app.preview_interactions.widths['id']=240
        app.data_tree.column('c0',width=240,stretch=False)
        app.alignment_var.set('全局居中');app._alignment_changed()
        app.search_var.set('A');app.search_global();self.wait()
        hits=list(app._search_positions);keyword=app._search_keyword
        nav.hidden={'region'};nav.sort('value');self.wait()
        self.assertEqual(list(app._search_positions),hits);self.assertEqual(app._search_keyword,keyword)
        self.assertEqual(app.preview_interactions.row_positions[app.data_tree.get_children()[0]],3)
        self.assertEqual(app.data_tree.column('c0','width'),240)
        self.assertTrue(all(str(app.data_tree.column(c,'anchor'))=='center' for c in app.data_tree['columns']))
        self.assertNotIn('c3',app.data_tree['displaycolumns'])
        nav.sort('value');self.wait()
        self.assertEqual(app.preview_interactions.row_positions[app.data_tree.get_children()[0]],0)
        assert_frame_equal(app.session.current,fixture())

    def test_double_click_still_renames_actual_visible_column(self):
        from types import SimpleNamespace
        app=self.app;nav=app.preview_navigation;nav.hidden={'value'};nav.decorate();self.root.update()
        item=app.data_tree.get_children()[0];x,y,w,h=app.data_tree.bbox(item,'c2')
        point=next(SimpleNamespace(x=x+10,y=yy) for yy in range(y) if app.data_tree.identify_region(x+10,yy)=='heading')
        nav.request_sort('group')
        with patch.object(app,'custom_headers') as rename:
            app._header_double_click(point);rename.assert_called_once_with(2)
        self.assertIsNone(nav.pending_sort);self.assertFalse(app.busy)

    def test_paging_over_1000_search_copy_and_full_export(self):
        app=self.app;f=pd.DataFrame({'id':range(2505),'text':['x']*2504+['needle']},index=[5]*2505)
        app._loaded(f,'large');app.preview_range_var.set('全部');nav=app.preview_navigation
        self.assertEqual(len(app.data_tree.get_children()),1000)
        nav.turn(1);self.assertEqual(min(app.preview_interactions.row_positions.values()),1000)
        nav.turn(1);self.assertEqual(len(app.data_tree.get_children()),505)
        app.search_var.set('needle');app.search_global();self.wait()
        item=app.data_tree.selection()[0];app.preview_interactions.cell=(item,'c0');app.preview_interactions.copy_cell()
        self.assertEqual(self.root.clipboard_get(),'2504')
        path=self.folder/'all.csv'
        with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(path)):
            app.export_current();self.wait()
        self.assertEqual(len(pd.read_csv(path)),2505)

    def test_filter_ui_subset_export_clear_and_no_data_loss(self):
        app=self.app;app.open_filter();r=app.filter_rows[0]
        r['column'].set('value');r['operator'].set('>=');r['value'].set('3')
        app.filter_apply_button.invoke();self.wait();self.assertEqual(len(app.session.current),3)
        self.assertEqual(len(app.preview_interactions.row_positions),3)
        self.assertIn('6 → 3',app.status_var.get())
        with patch('src.ui.table_tools.messagebox.askyesno',return_value=True):app.clear_filters();self.wait()
        assert_frame_equal(app.session.current,fixture())

    def test_pivot_ui_exports_and_chart_report_compatibility(self):
        app=self.app;app.open_pivot();p=app.pivot_panel
        for var,value in zip(p.variables,['group','region','value']):var.set(value)
        p.aggregation.set('求和');p.generate_button.invoke();self.wait()
        self.assertEqual(p.table.loc['A','东'],8)
        path=self.folder/'pivot.xlsx'
        with patch('src.ui.table_tools.filedialog.asksaveasfilename',return_value=str(path)):p.export();self.wait()
        self.assertTrue(path.exists());p.heatmap();self.wait()
        self.assertTrue(app.figure.dataomni_pivot);self.assertIsNotNone(app.canvas)

    def test_cancel_isolates_worker_commit_and_late_result(self):
        app=self.app;started=threading.Event();release=threading.Event();callback=[]
        before=app.session.current.copy();history=list(app.session.history)
        def work():
            started.set();release.wait(3)
            app.session.commit(app.session.current.iloc[:1],'should be ignored')
            return 'done'
        app.run_job('取消隔离',work,callback.append);self.assertTrue(started.wait(2))
        self.root.update();self.assertTrue(app.cancel_task_button.winfo_ismapped())
        app.cancel_task();self.assertFalse(app.busy);assert_frame_equal(app.session.current,before)
        release.set();self.wait();assert_frame_equal(app.session.current,before)
        self.assertEqual(app.session.history,history);self.assertFalse(callback)

    def test_cancel_then_new_job_ignores_old_error(self):
        app=self.app;release=threading.Event()
        def work():release.wait(2);raise ValueError('obsolete')
        app.run_job('old',work,lambda _:None);app.cancel_task();outputs=[]
        app.run_job('new',lambda:7,outputs.append);release.set()
        with patch.object(app,'error') as error:self.wait();error.assert_not_called()
        self.assertEqual(outputs,[7])

    def test_cancel_pca_then_retry(self):
        app=self.app;app.open_pca();dialog=app.pca_dialog;release=threading.Event()
        original=__import__('src.ui.pca_dialog',fromlist=['perform_pca_and_plot']).perform_pca_and_plot
        def slow(*args):release.wait(2);return original(*args)
        with patch('src.ui.pca_dialog.perform_pca_and_plot',side_effect=slow):
            dialog.generate();app.cancel_task();release.set();self.wait()
        self.assertIsNone(app.figure);self.assertTrue(dialog.generate_button.instate(['!disabled']))
        dialog.generate();self.wait();self.assertTrue(app.figure.dataomni_pca)

    def test_cancel_apriori_wordcloud_and_prediction_callbacks(self):
        app=self.app;release=threading.Event()
        p=app.advanced_panel;p.item_fields.set_fields(['group','region'],selected=['group','region'])
        with patch('src.ui.advanced_algorithms.model_trainer.mine_association_rules',side_effect=lambda *a:(release.wait(2),pd.DataFrame())[1]):
            p.mine();app.cancel_task();release.set();self.wait()
        self.assertIsNone(p.rule_table)
        release.clear()
        with patch('src.ui.main_gui.generate_wordcloud',side_effect=lambda *a,**k:(release.wait(2),generate_chart(fixture(),'hist','value'))[1]):
            app.kind_var.set('词云图 (Word Cloud)');app.text_var.set('group');app.draw_chart();app.cancel_task();release.set();self.wait()
        self.assertIsNone(app.figure)

    def test_cancel_batch_merge_and_offline_prediction(self):
        app=self.app;release=threading.Event();before=app.session.current.copy()
        paths=[]
        for i in range(2):
            p=self.folder/f'{i}.csv';fixture().to_csv(p,index=False);paths.append(p)
        app.import_dropped(paths);self.wait();dialog=app.batch_dialog;dialog.replace_confirm.set(True)
        from src.ui.batch_import_dialog import batch_import_and_merge
        def slow_merge(*a,**kw):release.wait(2);return batch_import_and_merge(*a,**kw)
        with patch('src.ui.batch_import_dialog.batch_import_and_merge',side_effect=slow_merge):
            dialog.confirm();self.assertEqual(dialog.cancel_button['text'],'取消任务')
            dialog.cancel_button.invoke();release.set();self.wait()
        assert_frame_equal(app.session.current,before);dialog.close(force=True)
        release.clear();predicted=fixture().assign(Prediction=1)
        with patch('src.ui.model_gui.filedialog.askopenfilename',side_effect=['trusted.pkl',str(paths[0])]), \
             patch('src.ui.model_gui.messagebox.askyesno',return_value=True) as confirm, \
             patch('src.ui.model_gui.trainer.load_model',return_value={}), \
             patch('src.ui.model_gui.trainer.predict_new_data',side_effect=lambda *a:(release.wait(2),predicted)[1]):
            app.model_panel.load_and_predict();app.cancel_task();release.set();self.wait()
            self.assertEqual(confirm.call_count,1)  # no post-cancel load-results prompt
        assert_frame_equal(app.session.current,before)

    def test_model_canvas_lru_bounded_and_evicted_canvas_collects(self):
        from src.core.model_trainer import ModelResult
        import weakref
        app=self.app;p=app.model_panel
        figs={f'图{i}':generate_chart(fixture(),'hist','id') for i in range(4)}
        result=ModelResult('回归','测试',pd.DataFrame({'指标':['R²'],'数值':[1.]}),pd.DataFrame(),figures=figs)
        app.tabs.select(app.model_tab);p._show_result(result);self.root.update()
        from src.ui.lazy_canvas import _binding_ids
        bindings={seq:len(_binding_ids(self.root,seq)) for seq in ('<MouseWheel>','<Destroy>')}
        original=weakref.ref(p.canvas)
        for _ in range(3):
            for name in figs:
                p.figure_var.set(name);p._show_figure();self.root.update()
                self.assertLessEqual(len(p._figure_cache),2)
        gc.collect();self.assertIsNone(original())
        self.assertTrue(all(fig.axes for fig in figs.values()))
        self.assertLessEqual(sum(isinstance(w,tk.Canvas) for w in p.chart_frame.winfo_children()),2)
        for seq,count in bindings.items():self.assertLessEqual(len(_binding_ids(self.root,seq)),count+1)

    def test_hidden_canvas_deferred_and_same_figure_reused(self):
        app=self.app;fig=generate_chart(fixture(),'scatter','id','value')
        app._present_chart(fig);self.root.update();canvas=app.canvas
        self.assertEqual(canvas.render_count,0)
        app._present_chart(fig);self.assertIs(app.canvas,canvas)
        app.preview_tabs.select(app.chart_tab);self.root.update();self.assertGreater(canvas.render_count,0)
        count=canvas.render_count
        for _ in range(5):app.preview_tabs.select(app.preview_data_tab);self.root.update();app.preview_tabs.select(app.chart_tab);self.root.update()
        self.assertIs(app.canvas,canvas);self.assertLessEqual(canvas.render_count-count,5)


if __name__=='__main__':unittest.main()
