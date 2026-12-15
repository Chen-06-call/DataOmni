"""Multi-view batch atomicity, Figure ownership, grids, UI cache lifecycle and reports."""
import gc
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile
import threading
import time
import tkinter as tk
import unittest
import weakref
from copy import deepcopy
from unittest.mock import patch
import pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from docx import Document
from src.core.multi_views import generate_views, compose_views, grid_shape, ViewGenerationCancelled
from src.core.chart_generator import CHART_TYPES, save_chart
from src.ui.main_gui import DataOmniApp


def sample():
    return pd.DataFrame({'x':[float(i) for i in range(36)],'y':[float(i%9+1) for i in range(36)],
                         'z':[float(i%7) for i in range(36)],'group':['甲','乙','丙']*12,
                         'text':['数据 分析 可视化 精彩 实用']*36})


def specs():
    return [{'name':'分类数量','kind':'bar','params':{'x':'group'}},
            {'name':'数值关系','kind':'scatter','params':{'x':'x','y':'y'}},
            {'name':'趋势','kind':'line','params':{'x':'x','y':'z'}}]


class BatchCoreTests(unittest.TestCase):
    def test_batch_order_progress_and_no_dataframe_mutation(self):
        frame=sample();before=frame.copy(deep=True);progress=[]
        views=generate_views(frame,specs(),progress=lambda *p:progress.append(p))
        self.assertEqual([v.name for v in views],[s['name'] for s in specs()])
        self.assertEqual(progress[-1],(3,3,'完成'));assert_frame_equal(frame,before)
        for view in views:view.figure.clear()

    def test_layout_capacities(self):
        for n,layout,shape in [(3,'自动',(2,2)),(8,'自动',(3,3)),(2,'1x2',(1,2)),(3,'2x2',(2,2)),(5,'1xN',(1,5))]:
            self.assertEqual(grid_shape(n,layout),shape)
        for n,layout in [(0,'自动'),(9,'自动'),(3,'1x2'),(5,'2x2'),(2,'wrong')]:
            with self.assertRaises(ValueError):grid_shape(n,layout)

    def test_cancel_mid_batch_releases_unpublished_figures(self):
        import src.core.multi_views as module
        generated=[];real=module.render_view
        def render(*args):
            view=real(*args);generated.append(view);return view
        with patch.object(module,'render_view',side_effect=render):
            with self.assertRaises(ViewGenerationCancelled):
                generate_views(sample(),specs(),cancelled=lambda:len(generated)>=1)
        self.assertEqual(len(generated),1);self.assertFalse(generated[0].figure.axes)

    def test_failure_is_atomic(self):
        import src.core.multi_views as module
        generated=[];real=module.render_view
        def render(frame,spec):
            if generated:raise ValueError('bad field')
            view=real(frame,spec);generated.append(view);return view
        with patch.object(module,'render_view',side_effect=render):
            with self.assertRaisesRegex(ValueError,'bad field'):generate_views(sample(),specs())
        self.assertFalse(generated[0].figure.axes)

    def test_grid_preserves_axes_and_original_exports(self):
        views=generate_views(sample(),specs());axes=[list(v.figure.axes) for v in views]
        grid=compose_views(views,'2x2');self.assertEqual(len(grid.figure.axes),3)
        self.assertEqual(grid.figure.dataomni_multi_grid['columns'],2)
        with tempfile.TemporaryDirectory() as folder:
            for ext in ('png','jpg','svg'):
                target=Path(folder)/f'grid.{ext}';save_chart(grid.figure,target,dpi=140)
                self.assertGreater(target.stat().st_size,1000)
            self.assertIn('<image', (Path(folder)/'grid.svg').read_text(encoding='utf-8'))
        for view,original in zip(views,axes):
            self.assertEqual(view.figure.axes,original);FigureCanvasAgg(view.figure).draw();view.figure.clear()
        grid.figure.clear()

    def test_combo_pca_wordcloud_compatibility(self):
        configs=[{'name':'组合','kind':'combo','params':{'x':'','primary':{'kind':'box','x':'group','y':'y'},'secondary':{'kind':'scatter','x':'group','y':'y'},'dual_y':False}},
                 {'name':'PCA','kind':'pca','params':{'feature_cols':['x','y','z'],'color_col':'group'}},
                 {'name':'词云','kind':'wordcloud','params':{'x':'text','max_words':30}}]
        views=generate_views(sample(),configs,compose=True)
        self.assertEqual(len(views),4);self.assertTrue(views[0].figure.dataomni_composite['jitter'])
        self.assertTrue(hasattr(views[1].figure,'dataomni_pca'))
        self.assertTrue(hasattr(views[2].figure,'dataomni_text_analysis'))
        for view in views:view.figure.clear()

    def test_legacy_entry_and_function_removed(self):
        from src.core import composite_charts
        self.assertNotIn('双图对比拼图',CHART_TYPES)
        self.assertFalse(hasattr(composite_charts,'generate_subplot_chart'))


class BatchUiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1)
        self.root.state('normal');self.root.geometry('1440x900');self.root.update()
        self.errors=[];self.root.report_callback_exception=lambda *a:self.errors.append(str(a))
        self.error_patch=patch('src.ui.main_gui.messagebox.showerror');self.error=self.error_patch.start()
        self.app._loaded(sample(),'sample');self.mv=self.app.multi_views

    def wait(self):
        deadline=time.monotonic()+45
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def tearDown(self):
        self.wait();self.app.close(force=True);gc.collect();self.error_patch.stop();self.pref.stop();self.temp.cleanup()
        self.assertFalse(self.errors,self.errors)

    def batch(self,compose=False):
        for s in specs():self.mv.add_spec(s['kind'],s['params'],s['name'])
        self.mv.compose.set(compose);self.mv.layout.set('2x2');self.mv.generate();self.wait()
        self.error.assert_not_called()

    def test_snapshot_selected_configs_and_limits(self):
        params={'x':'group','colors':['red','blue']};self.mv.add_spec('bar',params)
        params['colors'].append('green');self.assertEqual(len(self.mv.configs[0]['params']['colors']),2)
        self.mv.add_spec('scatter',{'x':'x','y':'y'});self.mv.checks.selection_clear(1)
        self.mv.generate();self.wait();self.assertEqual(len(self.mv.views),1)
        for _ in range(6):self.mv.add_spec('bar',{'x':'group'})
        with self.assertRaisesRegex(ValueError,'最多'):self.mv.add_spec('bar',{'x':'group'})

    def test_cached_switch_identity_canvas_eviction_no_regeneration(self):
        self.batch(True);figures=[v.figure for v in self.mv.views];refs=[]
        with patch('src.core.multi_views.render_view',side_effect=AssertionError('must not regenerate')):
            for i in [3,0,1,2,3,2,1,0]*2:
                old=self.app.canvas;refs.append(weakref.ref(old));old_widget=old.get_tk_widget()
                self.mv.show(i);self.root.update()
                self.assertIs(self.app.figure,figures[i]);self.assertFalse(old_widget.winfo_exists())
                del old,old_widget
        gc.collect();self.assertTrue(all(ref() is None for ref in refs))
        self.app._preview_chart();self.assertIs(self.app.figure,figures[0])
        self.assertTrue(all(f.axes for f in figures));self.assertEqual(self.mv.page.get(),'1 / 4')

    def test_delete_clear_and_single_chart_coexistence(self):
        self.batch(True);discarded=self.mv.views[0].figure;self.mv.delete()
        self.assertFalse(discarded.axes);self.assertEqual(len(self.mv.views),3)
        self.app.kind_var.set('散点图');self.app.x_var.set('x');self.app.y_var.set('y');self.app.draw_chart()
        single=self.app.figure;self.mv.clear();self.assertIs(self.app.figure,single);self.assertTrue(single.axes)
        self.assertFalse(self.mv.views)

    def test_failure_and_cancel_preserve_previous_batch_and_session(self):
        self.batch();old=list(self.mv.views);before=self.app.session.current
        self.mv.configs[0]['params']['x']='missing';self.mv.generate();self.wait()
        self.assertEqual(self.mv.views,old);self.assertIs(self.app.session.current,before)
        self.mv.configs[0]['params']['x']='group';gate=threading.Event()
        import src.ui.multi_view_panel as module
        real=module.generate_views
        def delayed(*a,**kw):gate.wait(4);return real(*a,**kw)
        with patch.object(module,'generate_views',side_effect=delayed):
            self.mv.generate();self.assertTrue(self.app.busy);self.app.cancel_task();gate.set();self.wait()
        self.assertEqual(self.mv.views,old);self.assertIs(self.app.figure,old[0].figure)
        self.assertIs(self.app.session.current,before)

    def test_data_change_invalidation_keeps_pagination(self):
        self.batch(True);old=[v.figure for v in self.mv.views]
        large=pd.concat([sample()]*50,ignore_index=True);self.app._loaded(large,'new.csv');self.wait()
        self.assertFalse(self.mv.views);self.assertFalse(self.mv.configs);self.assertTrue(all(not f.axes for f in old))
        self.app.preview_range_var.set('全部');self.app.preview_navigation.turn(1)
        self.assertEqual(len(self.app.data_tree.get_children()),800)

    def test_report_pin_active_no_duplicates_and_copy(self):
        self.batch(True);self.mv.include.set(True);self.mv.pin_report();self.mv.show(3)
        with patch('src.ui.main_gui.copy_figure_to_clipboard') as copy:
            self.app.copy_chart();self.wait();copy.assert_called_once()
            self.assertIn('剪贴板',self.app.status_var.get())
        for ext in ('docx','md'):
            path=self.folder/f'report.{ext}'
            with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(path)),patch('src.ui.main_gui.messagebox.showinfo'):
                self.app.export_report();self.app.report_apply_button.invoke();self.wait()
            if ext=='docx':self.assertEqual(len(Document(path).inline_shapes),2)
            else:
                text=path.read_text(encoding='utf-8');self.assertIn('综合拼图',text);self.assertIn(self.mv.views[0].name,text)

    def test_combo_and_pca_dialog_batch_entries(self):
        self.app.kind_var.set('组合叠加图');self.app.open_composite();d=self.app.composite_dialog
        d.left.x.set('x');d.left.y.set('y');d.right.x.set('x');d.right.y.set('z');d.batch_button.invoke();d.close()
        self.app.open_pca();d=self.app.pca_dialog;d.batch_button.invoke();d.close()
        self.assertEqual([s['kind'] for s in self.mv.configs],['combo','pca'])
        self.mv.generate();self.wait();self.assertEqual(len(self.mv.views),2);self.error.assert_not_called()

    def test_real_clipboard_independent_and_grid(self):
        import ctypes
        self.batch(True)
        for index in (0,3):
            self.mv.show(index);self.app.copy_chart();self.wait()
            self.error.assert_not_called()
            self.assertTrue(ctypes.windll.user32.IsClipboardFormatAvailable(8))
            self.assertIn('剪贴板',self.app.status_var.get())

    def test_themes_and_preserved_navigation_state(self):
        self.batch(True);figures=[v.figure for v in self.mv.views]
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
            self.app.set_theme(theme);self.mv.show(3);self.root.update()
            self.assertEqual(self.app.figure.get_facecolor(),figures[0].get_facecolor())
            self.app.open_settings();self.app.settings_frame.back_button.invoke();self.root.update()
            self.assertIs(self.app.figure,figures[3]);self.assertEqual(len(self.mv.views),4)

    def test_chart_uses_result_height_and_table_tools_restore(self):
        self.batch(True)
        for geometry in ('1040x700','1440x900'):
            self.root.geometry(geometry);self.root.update()
            self.assertFalse(self.app.preview_heading.winfo_ismapped())
            canvas=self.app.canvas.get_tk_widget();self.assertTrue(canvas.winfo_ismapped())
            self.assertGreater(canvas.winfo_height(),200)
        self.app.preview_tabs.select(self.app.preview_data_tab);self.root.update()
        self.assertTrue(self.app.preview_heading.winfo_ismapped())


if __name__=='__main__':unittest.main()
