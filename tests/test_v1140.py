"""New 1.14 checks; the removed historical 456-test suite is not reconstructed."""
from pathlib import Path
import gc, tempfile, threading, time, tkinter as tk, unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core.chart_generator import generate_chart, save_chart
from src.core.model_trainer import evaluate_kmeans, train_clustering
from src.paths import PROJECT_ROOT, EXAMPLES_DIR


def iris():
    return pd.read_csv(EXAMPLES_DIR/'iris.csv')


class MultifeatureTests(unittest.TestCase):
    def setUp(self):
        self.frame=iris();self.features=list(self.frame.columns[:4]);self.category=self.frame.columns[-1]
        self.before=self.frame.copy(deep=True);self.figures=[]
    def tearDown(self):
        assert_frame_equal(self.frame,self.before)
        for f in self.figures:f.clear()
    def draw(self,kind,**kwargs):
        p=dict(x=self.category,features=self.features,hue=self.category,palette='tab10')
        p.update(kwargs);fig=generate_chart(self.frame,kind,**p);self.figures.append(fig);FigureCanvasAgg(fig).draw();return fig
    def test_box_melt_count_and_legend(self):
        fig=self.draw('multi_box');self.assertEqual(fig.dataomni_long_count,600)
        self.assertEqual(len(fig.axes[0].get_legend().texts),3);self.assertEqual(len(fig.axes[0].patches),15)
    def test_box_median_and_outliers_visible(self):
        fig=self.draw('multi_box');self.assertGreater(len(fig.axes[0].lines),30)
        self.assertTrue(any(line.get_marker() for line in fig.axes[0].lines))
    def test_box_preserves_arbitrary_names(self):
        self.frame=self.frame.rename(columns={self.features[0]:'数值',self.category:'特征'})
        self.features=list(self.frame.columns[:4]);self.category='特征';self.before=self.frame.copy(deep=True)
        self.assertEqual(self.draw('multi_box').dataomni_long_count,600)
    def test_missing_per_feature_and_duplicate_index(self):
        self.frame.index=[0]*len(self.frame);self.frame.loc[self.frame.index[:0],self.features[0]]=0
        self.frame.iloc[0,0]=np.nan;self.before=self.frame.copy(deep=True)
        self.assertEqual(self.draw('multi_box').dataomni_long_count,599)
    def test_hist_bins_shared_within_feature_and_one_legend(self):
        fig=self.draw('multi_hist',bins=12,facet_layout='2x2')
        self.assertEqual(len(fig.axes),4);self.assertEqual(len(fig.legends),1)
        for ax in fig.axes:self.assertEqual(len(ax.patches),36)
    def test_hist_count_conservation(self):
        fig=self.draw('multi_hist',bins=10)
        for ax in fig.axes:self.assertEqual(sum(p.get_height() for p in ax.patches),150)
    def test_hist_shared_axis_opt_in(self):
        fig=self.draw('multi_hist',share_x=True,share_y=True)
        self.assertTrue(fig.axes[0].get_shared_x_axes().joined(fig.axes[0],fig.axes[1]))
    def test_hist_single_row_layout(self):
        fig=self.draw('multi_hist',facet_layout='1xN');self.assertEqual(fig.axes[0].get_subplotspec().get_gridspec().nrows,1)
    def test_invalid_grid_capacity(self):
        frame=self.frame.assign(extra=self.frame[self.features[0]])
        with self.assertRaisesRegex(ValueError,'最多容纳'):
            generate_chart(frame,'multi_hist',self.category,features=self.features+['extra'],hue=self.category,facet_layout='2x2')
    def test_numeric_category_rejected(self):
        with self.assertRaisesRegex(ValueError,'分类'):
            self.draw('multi_box',hue=self.features[0])
    def test_text_feature_rejected(self):
        with self.assertRaisesRegex(ValueError,'数值'):
            self.draw('multi_hist',features=[self.features[0],self.category])
    def test_min_features_and_unknown_fields(self):
        for features in ([self.features[0]],[self.features[0],'missing']):
            with self.assertRaises(ValueError):self.draw('multi_box',features=features)
    def test_invalid_bins_alpha_and_mode(self):
        for kwargs in ({'bins':1},{'bins':True},{'alpha':0},{'alpha':float('nan')},{'multi_mode':'bad'}):
            with self.assertRaises(ValueError):self.draw('multi_hist',**kwargs)
    def test_nonfinite_feature_rejected(self):
        self.frame[self.features[0]]=np.inf;self.before=self.frame.copy(deep=True)
        with self.assertRaisesRegex(ValueError,'有限数值'):self.draw('multi_box')
    def test_missing_category_rejected(self):
        self.frame[self.category]=None;self.before=self.frame.copy(deep=True)
        with self.assertRaisesRegex(ValueError,'全部缺失'):self.draw('multi_hist')
    def test_category_limit(self):
        self.frame[self.category]=[str(i) for i in range(len(self.frame))];self.before=self.frame.copy(deep=True)
        with self.assertRaisesRegex(ValueError,'30'):self.draw('multi_hist')
    def test_aggregation_matches_pandas(self):
        for aggregation in ('mean','sum','median','count','max','min'):
            with self.subTest(aggregation=aggregation):
                fig=self.draw('multi_y',aggregation=aggregation)
                expected=self.frame.groupby(self.category,sort=False)[self.features].agg(aggregation)
                assert_frame_equal(fig.dataomni_summary.rename_axis(self.category),expected)
    def test_count_nonmissing_and_sum_min_count(self):
        group=self.frame[self.category].iloc[0];self.frame.loc[self.frame[self.category]==group,self.features[0]]=np.nan
        self.before=self.frame.copy(deep=True)
        self.assertEqual(self.draw('multi_y',aggregation='count').dataomni_summary.iloc[0,0],0)
        self.assertTrue(pd.isna(self.draw('multi_y',aggregation='sum').dataomni_summary.iloc[0,0]))
    def test_multi_y_same_categories_and_shared_x(self):
        fig=self.draw('multi_y',share_y=False)
        self.assertTrue(fig.axes[0].get_shared_x_axes().joined(fig.axes[0],fig.axes[1]))
        self.assertEqual([t.get_text() for t in fig.axes[0].get_xticklabels()],[t.get_text() for t in fig.axes[1].get_xticklabels()])
    def test_combined_bar_line_and_box(self):
        for kind in ('bar','line','box'):
            fig=self.draw('multi_y',multi_mode='combined',metric_kind=kind)
            self.assertEqual(len(fig.axes),1);self.assertEqual(len(fig.legends[0].texts),4)
    def test_multi_y_hist_facets(self):
        fig=self.draw('multi_y',metric_kind='hist');self.assertEqual(len(fig.axes),4)
        with self.assertRaisesRegex(ValueError,'分面'):self.draw('multi_y',metric_kind='hist',multi_mode='combined')
    def test_units_warning(self):
        self.frame[self.features[0]]*=10000;self.before=self.frame.copy(deep=True)
        self.assertIn('量纲',self.draw('multi_y',multi_mode='combined').dataomni_chart_notice)
    def test_custom_colors(self):
        fig=self.draw('multi_hist',colors=['#ff0000','#00ff00','#0000ff'])
        self.assertEqual(fig.axes[0].patches[0].get_facecolor()[:3],(1.,0.,0.))
    def test_cancellation_between_panels(self):
        calls=[]
        with self.assertRaisesRegex(ValueError,'取消'):
            self.draw('multi_hist',cancelled=lambda:len(calls)>=1,progress=lambda *v:calls.append(v))
    def test_kmeans_scan_deterministic_and_range(self):
        a=evaluate_kmeans(self.frame,self.features,max_k=5);b=evaluate_kmeans(self.frame,self.features,max_k=5)
        assert_frame_equal(a,b);self.assertEqual(a.k.tolist(),[1,2,3,4,5]);self.assertTrue(pd.isna(a.silhouette.iloc[0]))
        self.assertTrue(a.inertia.is_monotonic_decreasing);self.assertTrue(a.silhouette.iloc[1:].between(-1,1).all())
    def test_kmeans_invalid_and_cancel(self):
        for k in (1,31,2.5,True):
            with self.assertRaises(ValueError):evaluate_kmeans(self.frame,self.features,max_k=k)
        with self.assertRaisesRegex(ValueError,'取消'):
            evaluate_kmeans(self.frame,self.features,cancelled=lambda:True)
    def test_train_retains_elbow_and_adds_dual_axes(self):
        result=train_clustering(self.frame,self.features,k=3,max_k=5)
        self.figures.extend(result.figures.values())
        self.assertIn('肘部法则',result.figures);dual=result.figures['肘部法则 + 轮廓系数']
        self.assertEqual(len(dual.axes),2);self.assertEqual(dual.axes[1].lines[0].get_marker(),'s')
        self.assertEqual(dual.axes[1].lines[0].get_linestyle(),'--')
        np.testing.assert_allclose(result.figures['肘部法则'].axes[0].lines[0].get_ydata(),result.kmeans_evaluation.inertia)
    def test_png_jpg_svg_and_report(self):
        from src.core.data_session import DataSession
        from src.core.report_exporter import ReportExporter
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿') as temp:
            folder=Path(temp);fig=self.draw('multi_hist')
            for ext in ('png','jpg','svg'):
                p=save_chart(fig,folder/f'chart.{ext}');self.assertGreater(p.stat().st_size,1000)
            session=DataSession();session.load(self.frame,'Iris')
            exporter=ReportExporter(session,chart_paths=[('分类分面',folder/'chart.png')])
            for ext in ('docx','md'):self.assertTrue(exporter.export(folder/f'report.{ext}').is_file())
    def test_multiview_batch_composition(self):
        from src.core.multi_views import generate_views
        views=generate_views(self.frame,[{'name':kind,'kind':kind,'params':dict(x=self.category,features=self.features,hue=self.category)} for kind in ('multi_box','multi_hist','multi_y')],compose=True)
        self.figures.extend(v.figure for v in views);self.assertEqual(len(views),4)
    def test_dashboard_multifeature_section(self):
        from src.core.chart_generator import generate_interactive_dashboard
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿') as temp:
            p=generate_interactive_dashboard(self.frame,dict(features=self.features,category=self.category,open_browser=False,output=str(Path(temp)/'dashboard.html')))
            self.assertTrue('多特征分类分面直方图' in p.read_text(encoding='utf-8'))


class GuiTests(unittest.TestCase):
    def setUp(self):
        from src.ui.main_gui import DataOmniApp
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.errors=[];self.root.report_callback_exception=lambda *v:self.errors.append(str(v))
        self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900');self.root.update()
        self.frame=iris();self.category=self.frame.columns[-1];self.features=list(self.frame.columns[:4]);self.app._loaded(self.frame,'Iris');self.root.update()
    def wait(self):
        deadline=time.monotonic()+80
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def tearDown(self):
        self.wait();self.app.close(force=True);gc.collect();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors)
    def configure(self,label):
        app=self.app;app.select_module('可视化');app.kind_var.set(label);app.x_var.set(self.category);app.hue_var.set(self.category);app.viz_features.select_all();self.root.update()
    def test_direct_async_generation_fields_and_snapshot(self):
        for label in ('多特征分组箱线图','多特征分面直方图','多 Y 指标分面图','K-Means 双轴评估图'):
            self.configure(label);self.app.draw_chart();self.assertTrue(self.app.busy);self.wait();self.assertIsNotNone(self.app.figure)
            self.assertNotIn(self.category,self.app.viz_features.selected())
    def test_controls_and_cache_preserved_three_layout_six_themes(self):
        from src.ui.ui_theme import THEMES,LAYOUTS
        self.configure('多特征分面直方图');app=self.app
        for kind in ('multi_box','multi_hist','multi_y'):
            app.multi_views.add_spec(kind,dict(x=self.category,features=self.features,hue=self.category))
        app.multi_views.generate();self.wait();identities=[id(v.figure) for v in app.multi_views.views]
        app.facet_bins_var.set('18')
        for layout in LAYOUTS:
            for theme in THEMES:
                app.set_layout(layout);app.set_theme(theme);app.multi_views.show(1);self.root.update()
                self.assertEqual([id(v.figure) for v in app.multi_views.views],identities)
                self.assertEqual(app.facet_bins_var.get(),'18')
        app._loaded(self.frame.iloc[:100],'changed');self.wait();self.assertFalse(app.multi_views.views)
    def test_cancel_does_not_replace_active_view(self):
        self.configure('多特征分组箱线图');self.app.draw_chart();self.wait();previous=self.app.figure;gate=threading.Event()
        def delayed(*args,**kwargs):gate.wait(3);return previous
        with patch('src.ui.main_gui.generate_chart',side_effect=delayed):
            self.app.draw_chart();self.app.cancel_task();gate.set();self.wait()
        self.assertIs(self.app.figure,previous)
    def test_model_figure_to_multiview_copy(self):
        app=self.app;panel=app.model_panel
        result=train_clustering(self.frame,self.features,k=3,max_k=4);panel._show_result(result)
        panel.figure_var.set('肘部法则 + 轮廓系数');panel._show_figure();self.root.update()
        original=panel.figure;panel.cache_current_figure();self.root.update()
        self.assertIsNot(app.figure,original);self.assertTrue(app.multi_views.views[-1].report)
        app._theme_figure(app.figure)
        self.assertNotEqual(app.figure.axes[0].yaxis.label.get_color(),app.figure.axes[1].yaxis.label.get_color())
    def test_new_config_recovery_snapshot(self):
        self.configure('多 Y 指标分面图');app=self.app;app.multi_mode_var.set('多系列同图');app.metric_kind_var.set('折线图')
        config=app.recovery_config();self.assertEqual(config['values']['multi_mode_var'],'多系列同图')
        self.assertEqual(app.chart_config_snapshot()['metric_kind'],'line')


if __name__=='__main__':unittest.main(verbosity=2)
