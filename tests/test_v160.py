"""1.6.0 聚合数值、组合轴、异步配置与导出回归。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gc,tempfile,time,tkinter as tk,unittest
from unittest.mock import patch
import numpy as np,pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from docx import Document
from src.core.chart_generator import aggregate_chart_data,generate_chart,generate_combo_chart,save_chart
from src.ui.main_gui import DataOmniApp

def data():return pd.DataFrame({'x':[1.,1.,2.,3.,4.,5.],'g':['A','A','B','B','B','C'],'y':[1.,3.,4.,6.,8.,10.],'z':[10.,20.,30.,40.,50.,60.],'c':[2.,3.,4.,5.,6.,7.]})
def specs():return {'kind':'scatter','x':'x','y':'y','color_col':'c'}, {'kind':'line','x':'x','y':'z','aggregation':'mean'}

class CompositeTests(unittest.TestCase):
    def test_aggregations_with_groups_and_unchanged(self):
        df=data();before=df.copy(deep=True)
        for agg in ('mean','sum','min','max','median','count','平均值','最大值'):
            actual=aggregate_chart_data(df,'g','y',agg,hue='x')
            method={'平均值':'mean','最大值':'max'}.get(agg,agg)
            expected=df.groupby(['g','x'],sort=False,observed=True).y.agg(method).reset_index()
            self.assertEqual(actual.value.tolist(),expected.y.tolist())
        count=aggregate_chart_data(df,'g');self.assertEqual(count.value.tolist(),[2,3,1]);assert_frame_equal(df,before)
    def test_count_missing_vs_records_and_color_mean(self):
        df=data();df.loc[0,'y']=np.nan
        self.assertEqual(aggregate_chart_data(df,'g','y','count').value.tolist(),[1,3,1])
        self.assertEqual(aggregate_chart_data(df,'g').value.tolist(),[2,3,1])
        table=aggregate_chart_data(df,'x','z','mean',color_col='c');self.assertEqual(table.color.iloc[0],2.5)
    def test_combo_twin_colorbar_legend_means(self):
        a,b=specs();fig=generate_combo_chart(data(),a,b,dual_y=True,mean_line=True)
        self.assertEqual(len(fig.axes),3);self.assertEqual(len(fig.legends[0].get_texts()),4)
        np.testing.assert_allclose(fig.dataomni_composite['means'],[data().y.mean(),data().z.mean()])
        self.assertEqual(len([l for ax in fig.axes for l in ax.lines if l.get_linestyle()=='--']),2)
        FigureCanvasAgg(fig).draw();fig.clear()
    def test_single_axis_and_chinese_aggregation(self):
        a,b=specs();a.pop('color_col');a['aggregation']='平均值';fig=generate_combo_chart(data(),a,b,dual_y=False)
        self.assertEqual(len(fig.axes),1);self.assertEqual(fig.dataomni_composite['primary'].value.tolist(),[2,4,6,8,10]);fig.clear()
    def test_reference_mean_uses_original_record_weights(self):
        a={'kind':'bar','x':'g','y':'y','aggregation':'mean'}
        b={'kind':'line','x':'g','y':'z','aggregation':'max'}
        fig=generate_combo_chart(data(),a,b,mean_line=True)
        self.assertAlmostEqual(fig.dataomni_composite['means'][0],data().y.mean())
        self.assertNotAlmostEqual(fig.dataomni_composite['means'][0],data().groupby('g').y.mean().mean());fig.clear()
    def test_invalid_fields_and_types(self):
        a,b=specs()
        for spec in ({**a,'x':'wrong'},{**a,'y':'g'},{**a,'aggregation':'bad'},{**a,'hue':'g'},{**a,'kind':'pie'}):
            with self.assertRaises(ValueError):generate_combo_chart(data(),spec,b)
        with self.assertRaises(ValueError):generate_chart(data(),'combo','')
        # 横向条形在新版本允许组合；此处仍锁住混合数值/分类坐标的不合法配置。
        with self.assertRaises(ValueError):generate_combo_chart(data(),{'kind':'barh','x':'g'},b)
    def test_empty_missing_and_duplicate_index(self):
        df=data();df.index=[1]*6;df.loc[:,'y']=np.nan
        with self.assertRaisesRegex(ValueError,'没有可绘制'):aggregate_chart_data(df,'x','y','mean')
        with self.assertRaises(ValueError):aggregate_chart_data(pd.DataFrame(),'x')
        with self.assertRaises(ValueError):aggregate_chart_data(pd.DataFrame([[1,2]],columns=['x','x']),'x')
    def test_ordinary_charts_max_min_still_work(self):
        for kind in ('bar','barh','pie','donut'):
            fig=generate_chart(data(),kind,'g','y',aggregation='最大值');self.assertTrue(fig.axes);fig.clear()
        fig=generate_chart(data(),'line','x','y',aggregation='min');self.assertEqual(fig.axes[0].lines[0].get_ydata().tolist(),[1,4,6,8,10]);fig.clear()
    def test_all_formats_and_reports(self):
        a,b=specs();figs=[generate_combo_chart(data(),a,b,mean_line=True)]
        from src.core.data_session import DataSession
        from src.core.report_exporter import ReportExporter,ReportChart
        session=DataSession();session.load(data(),'sample')
        with tempfile.TemporaryDirectory() as folder:
            for i,fig in enumerate(figs):
                for ext in ('png','jpg','svg'):
                    path=Path(folder)/f'chart{i}.{ext}';save_chart(fig,path);self.assertGreater(path.stat().st_size,1000)
                report=ReportExporter(session,chart_paths=[ReportChart(fig.dataomni_report_name,Path(folder)/f'chart{i}.png')]);word=report.export(Path(folder)/f'r{i}.docx');md=report.export(Path(folder)/f'r{i}.md');self.assertEqual(len(Document(word).inline_shapes),1);self.assertIn(fig.dataomni_report_name,md.read_text(encoding='utf-8'));fig.clear()

class CompositeUITests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.pref=patch('src.ui.ui_theme.preference_path',return_value=Path(self.temp.name)/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900');self.root.update();self.app._loaded(data(),'sample');self.errors=[];self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
    def wait(self):
        end=time.monotonic()+35
        while self.app.busy:self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),end)
        self.root.update()
    def tearDown(self):
        self.wait();self.app.close();gc.collect();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors,self.errors)
    def open(self,kind):
        self.app.kind_var.set(kind);self.app.open_composite();self.dialog=self.app.composite_dialog;self.root.update();return self.dialog
    def test_dropdown_and_independent_parameters_async(self):
        d=self.open('组合叠加图');d.left.x.set('x');d.left.y.set('y');d.left.color.set('c');d.right.x.set('x');d.right.y.set('z');d.mean_line.set(True)
        before=self.app.session.current.copy(deep=True);d.generate_button.invoke();self.assertTrue(self.app.busy);self.assertIn('Loading',self.app.status_var.get());self.wait()
        self.assertEqual(len(self.app.figure.axes),3);assert_frame_equal(before,self.app.session.current)
    def test_error_recovery_and_close_worker(self):
        d=self.open('组合叠加图');d.left.y.set('g')
        with patch('src.ui.main_gui.messagebox.showerror') as error:d.generate_button.invoke();self.wait();self.assertIn('数值字段',str(error.call_args))
        self.assertEqual(str(d.generate_button['state']),'normal');d.left.y.set('y');d.generate_button.invoke();d.close();self.wait();self.assertTrue(hasattr(self.app.figure,'dataomni_composite'))
    def test_color_field_type_guard_and_changed_kind(self):
        d=self.open('组合叠加图');color_picker=next(w for w,role in d.left.pickers if role=='color')
        self.assertIn('g',color_picker.reasons)
        d.left.color.set('c');d.left.kind.set('柱状图')
        self.assertIsNone(d.left.snapshot()['color_col'])
        hue_picker=next(w for w,role in d.left.pickers if role=='hue');self.assertTrue(hue_picker.enabled)
    def test_real_report_export(self):
        d=self.open('组合叠加图');d.left.kind.set('柱状图');d.left.x.set('g');d.right.x.set('g');d.right.y.set('y');d.generate_button.invoke();self.wait();d.close()
        for ext in ('docx','md'):
            path=Path(self.temp.name)/f'report.{ext}'
            with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(path)),patch('src.ui.main_gui.messagebox.showinfo'):
                self.app.export_report();self.wait()
            self.assertTrue(path.exists())
if __name__=='__main__':unittest.main()
