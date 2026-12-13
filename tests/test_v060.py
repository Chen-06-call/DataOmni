"""群体均值先聚合再归一化、旧聚类保留、界面/导出回归。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataclasses import replace
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_iris
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core import model_trainer as trainer
from src.core.chart_generator import generate_chart
from src.core.data_session import DataSession
from src.core.report_exporter import ReportExporter
from src.ui.main_gui import DataOmniApp


def fixture():
    data = pd.DataFrame({"聚类标签": [0, 0, 1, 1, 2, 2],
                         "特征：年龄": [20., 30., 40., 50., 60., 70.],
                         "特征：收入": [5000., 7000., 20000., 24000., 40000., 50000.],
                         "特征：消费": [100., 300., 500., 900., 1200., 1800.]})
    return trainer.ModelResult("聚类", "K-Means", pd.DataFrame(), data, feature_names=["年龄", "收入", "消费"])


class ClusterProfileTests(unittest.TestCase):
    def test_exact_means_then_per_feature_minmax_not_sample_scaling(self):
        result = fixture(); before = result.predictions.copy()
        profile = trainer.compute_cluster_profile(result)
        expected = pd.DataFrame([[25., 6000., 200.], [45., 22000., 700.], [65., 45000., 1500.]],
                                columns=result.feature_names, index=pd.Index([0,1,2], name="聚类标签"))
        assert_frame_equal(profile.means, expected)
        np.testing.assert_allclose(profile.normalized.loc[0], [0,0,0])
        np.testing.assert_allclose(profile.normalized.loc[2], [1,1,1])
        np.testing.assert_allclose(profile.normalized.loc[1], [.5,16000/39000,500/1300])
        self.assertEqual(profile.counts.tolist(), [2,2,2])
        self.assertNotAlmostEqual(profile.normalized.loc[0, "年龄"], (25-20)/(70-20))
        assert_frame_equal(result.predictions, before)

    def test_text_category_boolean_ignored_with_explicit_notes(self):
        result = fixture()
        result.predictions["特征：渠道"] = pd.Categorical(["a","b"]*3)
        result.predictions["特征：名称"] = pd.Series(["甲","乙"]*3, dtype="string")
        result.predictions["特征：布尔"] = [True,False]*3
        result.feature_names += ["渠道", "名称", "布尔"]
        profile = trainer.compute_cluster_profile(result)
        self.assertEqual(profile.ignored_features, ["渠道", "名称", "布尔"])
        self.assertEqual(list(profile.means), ["年龄", "收入", "消费"])
        self.assertTrue(any("已忽略" in note and "渠道" in note for note in profile.notes))

    def test_missing_nonfinite_and_constant_features(self):
        result = fixture(); result.predictions.loc[0,"特征：年龄"] = np.nan
        result.predictions.loc[2,"特征：收入"] = np.inf
        result.predictions["特征：常量"] = 7.
        result.predictions["特征：不可计算"] = [np.nan,np.nan,1.,2.,3.,4.]
        result.feature_names += ["常量", "不可计算"]
        profile = trainer.compute_cluster_profile(result)
        self.assertEqual(profile.means.loc[0,"年龄"],30.)
        self.assertEqual(profile.means.loc[1,"收入"],24000.)
        self.assertTrue((profile.normalized["常量"]==0).all())
        self.assertIn("不可计算",profile.ignored_features)
        self.assertTrue(np.isfinite(profile.normalized.to_numpy()).all())
        self.assertTrue(any("缺失" in note for note in profile.notes))

    def test_duplicate_sample_index_does_not_misalign_labels(self):
        result=fixture(); expected=trainer.compute_cluster_profile(result)
        result.predictions.index=["same"]*6
        assert_frame_equal(trainer.compute_cluster_profile(result).means, expected.means)

    def test_invalid_results_and_insufficient_numeric_features(self):
        result=fixture()
        cases=[replace(result,task="回归"),replace(result,predictions=pd.DataFrame()),
               replace(result,feature_names=["年龄","收入"]),replace(result,feature_names=["年龄","不存在","消费"]),
               replace(result,predictions=result.predictions.assign(聚类标签=0))]
        invalid=result.predictions.copy();invalid.loc[0,"聚类标签"]=np.nan
        cases.append(replace(result,predictions=invalid))
        for value in cases:
            with self.assertRaises(ValueError):trainer.compute_cluster_profile(value)

    def test_reuse_radar_polygons_legend_and_exports_report(self):
        result=fixture();profile,figure=trainer.generate_cluster_profile(result)
        axis=figure.axes[0]
        self.assertEqual(axis.name,"polar");self.assertEqual(len(axis.lines),3)
        for line,row in zip(axis.lines,profile.normalized.to_numpy()):
            np.testing.assert_allclose(line.get_ydata(),np.r_[row,row[0]])
            self.assertEqual(line.get_xdata()[0],line.get_xdata()[-1])
        self.assertEqual(len({line.get_color() for line in axis.lines}),3)
        self.assertTrue(any("群体 1" in t.get_text() for t in figure.legends[0].texts))
        FigureCanvasAgg(figure).draw()
        result.figures["群体画像雷达图"]=figure
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            for ext in ("png","jpg","svg"):
                paths=trainer.export_figures(result,folder/ext,ext)
                self.assertTrue(all(p.stat().st_size>1000 for p in paths))
            session=DataSession();session.load(pd.DataFrame({"a":[1,2,3]}),"示例")
            report=ReportExporter(session,chart_paths=[folder/"png/群体画像雷达图.png"],model_result=result)
            self.assertTrue(report.export(folder/"profile.docx").exists())
            self.assertIn("群体画像",report.export(folder/"profile.md").read_text(encoding="utf-8"))
        # 通用雷达图仍采用其旧口径，绘制共用组件但不改变输入。
        data=pd.DataFrame({"a":[1.,2.,3.],"b":[2.,3.,4.],"c":[1.,4.,8.]})
        self.assertEqual(generate_chart(data,"radar","",features=list(data)).axes[0].name,"polar")

    def test_real_kmeans_snapshot_and_existing_outputs_unchanged(self):
        data=load_iris(as_frame=True).frame
        result=trainer.train_clustering(data,list(data.columns[:-1]),3)
        predictions=result.predictions.copy();metrics=result.metrics.copy();model=result.model
        before={name:figure for name,figure in result.figures.items()}
        profile,_figure=trainer.generate_cluster_profile(result)
        self.assertEqual(profile.means.shape,(3,4))
        self.assertEqual(int(profile.counts.sum()),150)
        self.assertIs(result.model,model);self.assertEqual(result.figures,before)
        assert_frame_equal(result.predictions,predictions);assert_frame_equal(result.metrics,metrics)


class ClusterProfileGuiTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk();self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
        with patch("src.ui.main_gui.load_theme",return_value="ibm_light"):
            self.app=DataOmniApp(self.root,ui_scale=1)
        self.panel=self.app.model_panel;self.root.update()

    def tearDown(self):
        self.app.close();self.assertFalse(self.errors,self.errors)

    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def load_cluster(self):
        data=load_iris(as_frame=True).frame
        self.app._loaded(data,"Iris");self.app.tabs.select(self.app.model_tab)
        self.panel.task_var.set("聚类");self.panel._select_all()
        self.panel.features.selection_clear(list(data.columns).index("target"))
        self.panel.start();self.wait()

    def test_button_disabled_until_cluster_and_invalidated_on_data_change(self):
        self.assertTrue(self.panel.profile_button.instate(["disabled"]))
        self.load_cluster();self.assertFalse(self.panel.profile_button.instate(["disabled"]))
        self.panel.task_var.set("分类");self.root.update()
        self.assertFalse(self.panel.profile_button.winfo_ismapped())
        self.panel.task_var.set("聚类");self.root.update()
        self.assertTrue(self.panel.profile_button.winfo_ismapped())
        self.app._loaded(pd.DataFrame({"x":[1.,2.,3.]}),"new")
        self.assertTrue(self.panel.profile_button.instate(["disabled"]))

    def test_background_generation_repeat_theme_and_existing_export(self):
        self.load_cluster();panel=self.panel;result=panel.result
        prediction=result.predictions.copy();metrics=result.metrics.copy();frame=self.app.session.current
        original_scatter=result.figures["聚类结果"]
        panel.profile_button.invoke();self.assertTrue(self.app.busy)
        self.assertTrue(panel.profile_button.instate(["disabled"]))
        self.wait();self.assertEqual(panel.figure_var.get(),"群体画像雷达图")
        self.assertAlmostEqual(panel.result_canvas.yview()[1],1.,places=2)
        self.assertIs(result.figures["聚类结果"],original_scatter)
        self.assertEqual(len(result.figures),3)
        old=panel.figure;panel.profile_button.invoke();self.wait()
        self.assertIsNot(panel.figure,old);self.assertEqual(len(result.figures),3)
        self.assertFalse(old.axes)
        for theme in ("ibm_light","ibm_dark","warm_light","warm_dark"):
            self.app.set_theme(theme);self.root.update();panel.canvas.draw()
        assert_frame_equal(result.predictions,prediction);assert_frame_equal(result.metrics,metrics)
        self.assertIs(self.app.session.current,frame)
        with tempfile.TemporaryDirectory() as directory:
            for fmt in ("PNG","JPG","SVG"):
                panel.format_var.set(fmt)
                with patch("src.ui.model_gui.filedialog.askdirectory",return_value=directory):
                    panel.save_figures();self.wait()
                self.assertTrue((Path(directory)/("群体画像雷达图."+fmt.lower())).exists())

    def test_insufficient_features_failure_preserves_cluster_and_canvas(self):
        self.app._loaded(pd.DataFrame({"x":[1.,2.,3.,10.,11.,12.],"y":[2.,3.,4.,11.,12.,13.]}),"two")
        self.panel.task_var.set("聚类");self.panel.k_var.set("2");self.panel._select_all()
        self.panel.start();self.wait();result,figure=self.panel.result,self.panel.figure
        with patch.object(self.app,"error") as error:
            self.panel.profile_button.invoke();self.wait();error.assert_called_once()
        self.assertIs(self.panel.result,result);self.assertIs(self.panel.figure,figure)
        self.assertNotIn("群体画像雷达图",result.figures)
        self.assertIn("3–16",self.panel.note_var.get())
        self.assertFalse(self.panel.profile_button.instate(["disabled"]))

    def test_mixed_result_numeric_filter_and_layout(self):
        self.app._loaded(pd.DataFrame({"a":[1,2,3]}),"external")
        result=fixture();result.predictions["特征：渠道"]=["A","B"]*3;result.feature_names.append("渠道")
        self.panel.task_var.set("聚类");self.panel._show_result(result)
        self.panel.profile_button.invoke();self.wait()
        self.assertIn("渠道",self.panel.note_var.get());self.assertIn("已忽略",self.panel.note_var.get())
        self.assertEqual(self.app.status_var.get(),"生成聚类群体画像完成")
        self.app.tabs.select(self.app.model_tab)
        for geometry in ("1040x700","1440x900","1920x1080"):
            self.root.state("normal")
            self.root.geometry(geometry);self.root.update()
            button=self.panel.profile_button
            self.assertTrue(button.winfo_ismapped())
            self.assertLessEqual(button.winfo_rootx()+button.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width())


if __name__=="__main__":unittest.main(verbosity=2)
