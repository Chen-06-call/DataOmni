"""PCA 数值口径、输入保护、导出报告与实际 Tk 后台任务。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gc,tempfile,time,unittest,tkinter as tk
from unittest.mock import patch
import numpy as np,pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_iris
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from matplotlib.backends.backend_agg import FigureCanvasAgg
from docx import Document
from src.core.chart_generator import perform_pca_and_plot,save_chart
from src.core.report_exporter import ReportExporter,ReportChart
from src.core.data_session import DataSession
from src.ui.main_gui import DataOmniApp

def data():
    iris=load_iris(as_frame=True);frame=iris.data.copy();frame['品种']=[iris.target_names[i] for i in iris.target];return frame

class PcaTests(unittest.TestCase):
    def test_standardized_2d_matches_sklearn_without_mutation(self):
        df=data();before=df.copy(deep=True);cols=list(df.columns[:4]);fig,ratio=perform_pca_and_plot(df,cols,color_col='品种')
        expected=PCA(n_components=2,random_state=42).fit_transform(StandardScaler().fit_transform(df[cols]))
        np.testing.assert_allclose(fig.dataomni_pca['scores'],expected)
        np.testing.assert_allclose(ratio,[.72962445,.22850762],rtol=1e-6)
        self.assertIn('72.96%',fig.axes[0].get_xlabel());self.assertIn('95.81%',fig.dataomni_chart_notice)
        self.assertEqual(len(fig.axes[0].collections),3);assert_frame_equal(df,before);fig.clear()
    def test_3d_axes_and_explained_ratio(self):
        df=data();fig,ratio=perform_pca_and_plot(df,list(df.columns[:4]),3,'品种')
        self.assertEqual(fig.axes[0].name,'3d');self.assertEqual(len(ratio),3);self.assertIn('主成分3',fig.axes[0].get_zlabel())
        self.assertAlmostEqual(ratio.sum(),.994821290450,places=6);FigureCanvasAgg(fig).draw();fig.clear()
    def test_invalid_features_and_dimensions(self):
        df=data();cols=list(df.columns)
        for features,n,pattern in [([cols[0]],2,'至少需要 2'),([cols[0],cols[1]],3,'至少需要 3'),([cols[0],cols[0]],2,'重复'),(['wrong',cols[1]],2,'不存在'),([cols[0],'品种'],2,'数值'),(cols[:3],4,'仅支持'),(cols[:3],True,'仅支持')]:
            with self.assertRaisesRegex(ValueError,pattern):perform_pca_and_plot(df,features,n)
    def test_missing_inf_duplicate_indices_and_missing_color(self):
        df=data().iloc[:8].copy();cols=list(df.columns[:4]);df.index=[1]*8;df.iloc[1,0]=np.nan;df.iloc[3,1]=np.inf;df.iloc[4,-1]=None
        fig,ratio=perform_pca_and_plot(df,cols,color_col='品种');self.assertEqual(fig.dataomni_pca['valid_positions'].tolist(),[0,2,4,5,6,7])
        self.assertIn('略过缺失/非有限值 2',fig._supxlabel.get_text());self.assertIn('（分组缺失）',[v.get_text() for v in fig.axes[0].get_legend().get_texts()]);fig.clear()
    def test_all_constant_and_insufficient_rows(self):
        with self.assertRaisesRegex(ValueError,'没有有效变化'):perform_pca_and_plot(pd.DataFrame({'a':[1,1,1],'b':[2,2,2]}),['a','b'])
        with self.assertRaisesRegex(ValueError,'至少需要 2 行'):perform_pca_and_plot(pd.DataFrame({'a':[1,np.nan],'b':[2,3]}),['a','b'])
        with self.assertRaises(ValueError):perform_pca_and_plot(pd.DataFrame(),['a','b'])
    def test_numeric_group_and_limit(self):
        df=data();df['cluster']=[0,1,2]*50;fig,_=perform_pca_and_plot(df,list(df.columns[:4]),color_col='cluster');self.assertEqual(len(fig.axes[0].collections),3);fig.clear()
        df['cluster']=range(150)
        with self.assertRaisesRegex(ValueError,'超过 30'):perform_pca_and_plot(df,list(df.columns[:4]),color_col='cluster')
        with self.assertRaisesRegex(ValueError,'不存在'):perform_pca_and_plot(df,list(df.columns[:4]),color_col='missing')
    def test_large_data_fits_all_draws_capped(self):
        df=pd.DataFrame(np.random.default_rng(42).normal(size=(21001,3)),columns=list('abc'))
        fig,_=perform_pca_and_plot(df,list('abc'));self.assertEqual(len(fig.dataomni_pca['scores']),21001);self.assertEqual(len(fig.dataomni_pca['draw_positions']),20000);fig.clear()
    def test_both_dimensions_export_and_reports(self):
        df=data();session=DataSession();session.load(df,'Iris.csv')
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for n in (2,3):
                fig,_=perform_pca_and_plot(df,list(df.columns[:4]),n,'品种')
                for ext in ('png','jpg','svg'):
                    path=folder/f'pca{n}.{ext}';save_chart(fig,path,dpi=90);self.assertGreater(path.stat().st_size,1000)
                exporter=ReportExporter(session,chart_paths=[ReportChart(fig.dataomni_report_name,folder/f'pca{n}.png')])
                word=exporter.export(folder/f'pca{n}.docx');md=exporter.export(folder/f'pca{n}.md')
                doc=Document(word);self.assertEqual(len(doc.inline_shapes),1);self.assertIn('方差解释率','\n'.join(p.text for p in doc.paragraphs));self.assertIn('方差解释率',md.read_text(encoding='utf-8'));fig.clear()

class PcaUiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900');self.root.update()
        self.errors=[];self.root.report_callback_exception=lambda *args:self.errors.append(str(args));self.df=data();self.app._loaded(self.df,'Iris.csv')
        self.app.open_pca();self.dialog=self.app.pca_dialog;self.root.update()
    def wait(self):
        deadline=time.monotonic()+40
        while self.app.busy:self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def tearDown(self):
        self.wait()
        if self.dialog.win.winfo_exists():self.dialog.close()
        self.app.close();gc.collect();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors,self.errors)
    def test_controls_async_result_and_variance_status(self):
        self.assertEqual(len(self.dialog.features.selected()),4);self.assertIn('品种',self.dialog.features.reasons)
        self.dialog.color_var.set('品种');self.dialog.generate_button.invoke();self.assertTrue(self.app.busy);self.assertIn('正在计算降维',self.app.status_var.get());self.wait()
        self.assertIn('95.81%',self.app.status_var.get());self.assertTrue(hasattr(self.app.figure,'dataomni_pca'));assert_frame_equal(self.df,self.app.session.current)
    def test_3d_and_preview_not_overwritten(self):
        self.dialog.dimension_var.set('3D');self.dialog.generate_button.invoke();self.wait();fig=self.app.figure
        self.app._preview_chart();self.assertIs(self.app.figure,fig);self.assertEqual(fig.axes[0].name,'3d')
        for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):self.app.set_theme(theme);self.root.update()
        self.assertIs(self.app.figure,fig)
    def test_friendly_error_and_recovery(self):
        self.dialog.features.clear()
        with patch('src.ui.main_gui.messagebox.showerror') as error:self.dialog.generate_button.invoke();self.assertIn('至少需要 2',str(error.call_args))
        self.dialog.features.select_all();self.dialog.color_var.set('missing')
        with patch('src.ui.main_gui.messagebox.showerror') as error:self.dialog.generate_button.invoke();self.wait();self.assertIn('颜色分组字段不存在',str(error.call_args))
        self.assertEqual(str(self.dialog.generate_button['state']),'normal');assert_frame_equal(self.df,self.app.session.current)
    def test_report_button_uses_pca_name_and_embedded_image(self):
        self.dialog.generate_button.invoke();self.wait();self.dialog.close()
        for ext in ('docx','md'):
            path=self.folder/f'report.{ext}'
            with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(path)),patch('src.ui.main_gui.messagebox.showinfo'):
                self.app.export_report();self.app.report_apply_button.invoke();self.wait()
            if ext=='docx':self.assertEqual(len(Document(path).inline_shapes),1);self.assertIn('PCA 2D','\n'.join(p.text for p in Document(path).paragraphs))
            else:self.assertIn('PCA 2D',path.read_text(encoding='utf-8'))
    def test_close_while_running_and_reopen(self):
        self.dialog.generate_button.invoke();self.dialog.close();self.wait();self.assertTrue(hasattr(self.app.figure,'dataomni_pca'))
        self.app.open_pca();self.dialog=self.app.pca_dialog;self.assertTrue(self.dialog.win.winfo_exists())
if __name__=='__main__':unittest.main()
