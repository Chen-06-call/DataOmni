"""1.3.0 分类频次口径与真实 Tk 全局对齐/可选 Y 状态。"""
import gc
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
from pandas.testing import assert_frame_equal
from src.core.chart_generator import generate_chart,save_chart
from src.ui.main_gui import DataOmniApp

class FrequencyTests(unittest.TestCase):
    def test_four_kinds_counts_order_missing_unchanged(self):
        data=pd.DataFrame({"kind":["剧情","喜剧","剧情",None,"动作","喜剧","剧情"]})
        before=data.copy(deep=True)
        for kind in ("bar","barh","pie","donut"):
            fig=generate_chart(data,kind,"kind")
            self.assertEqual(fig.dataomni_category_frequencies.to_dict(),{"剧情":3,"喜剧":2,"动作":1})
            self.assertIn("缺失",fig._supxlabel.get_text())
            if kind in ("bar","barh"):
                values=[p.get_height() if kind=="bar" else p.get_width() for p in fig.axes[0].patches]
                self.assertEqual(values,[3,2,1])
            else:
                wedges=fig.axes[0].patches
                self.assertAlmostEqual((wedges[0].theta2-wedges[0].theta1)/360,.5,places=5)
            fig.clear()
        assert_frame_equal(data,before)

    def test_50_categories_full_51_top20(self):
        for n in (50,51):
            data=pd.DataFrame({"kind":[f"类别{i:02d}" for i in range(n) for _ in range(i+1)]})
            for kind in ("bar","barh","pie","donut"):
                fig=generate_chart(data,kind,"kind",y="")
                counts=fig.dataomni_category_frequencies
                self.assertEqual(len(counts),50 if n==50 else 20)
                self.assertEqual(counts.iloc[0],n)
                if n==51:
                    self.assertIn("分类过多，已仅展示 Top 20",fig._supxlabel.get_text())
                    if kind in ("pie","donut"): self.assertIn("分母",fig._supxlabel.get_text())
                fig.clear()

    def test_y_selected_keeps_numeric_aggregation(self):
        data=pd.DataFrame({"kind":["a","a","b"],"value":[100.,200.,500.]})
        for kind in ("bar","barh","pie","donut"):
            fig=generate_chart(data,kind,"kind","value",aggregation="sum")
            self.assertFalse(hasattr(fig,"dataomni_category_frequencies"))
            if kind in ("bar","barh"):
                values=[p.get_height() if kind=="bar" else p.get_width() for p in fig.axes[0].patches]
                self.assertEqual(values,[500.,300.])
            fig.clear()

    def test_frequency_custom_colors_and_exports(self):
        data=pd.DataFrame({"kind":["a","b","a"]})
        with tempfile.TemporaryDirectory() as directory:
            for kind in ("bar","barh","pie","donut"):
                fig=generate_chart(data,kind,"kind",colors=["#123456","#abcdef"])
                for ext in ("png","jpg","svg"):
                    path=Path(directory)/f"{kind}.{ext}"
                    save_chart(fig,path)
                    self.assertGreater(path.stat().st_size,1000)
                fig.clear()

    def test_grouped_frequency_uses_top20(self):
        data=pd.DataFrame({"kind":[f"k{i}" for i in range(60)],"group":["A","B"]*30})
        for kind in ("bar","barh"):
            fig=generate_chart(data,kind,"kind",hue="group")
            self.assertEqual(len(fig.dataomni_category_frequencies),20)
            self.assertIn("Top 20",fig.dataomni_chart_notice)
            self.assertTrue((fig.dataomni_category_frequencies==1).all())
            fig.clear()

    def test_all_missing_invalid_x_errors(self):
        for data,x in ((pd.DataFrame({"kind":[None,None]}),"kind"),(pd.DataFrame({"kind":["a"]}),"missing")):
            with self.assertRaises(ValueError): generate_chart(data,"bar",x)

class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.pref=patch("src.ui.ui_theme.preference_path",return_value=Path(self.temp.name)/"preferences.json")
        self.pref.start()
        self.root=tk.Tk();self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
        self.app=DataOmniApp(self.root,ui_scale=1)
        self.root.state("normal");self.root.geometry("1440x900")
        self.data=pd.DataFrame({"类型":["剧情","喜剧","剧情","动作"],"票价":[30.,40.,50.,60.]})
        self.app._loaded(self.data,"movies")
        self.root.update()

    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def tearDown(self):
        self.wait();self.app.close();gc.collect();self.pref.stop();self.temp.cleanup()
        self.assertFalse(self.errors,self.errors)

    def alignment(self,value):
        self.app.alignment_var.set(value)
        self.app.alignment_combo.event_generate("<<ComboboxSelected>>")
        self.root.update()

    def test_three_alignments_restore_type_and_widths(self):
        tree=self.app.data_tree
        widths=[tree.column(c,"width") for c in tree["columns"]]
        for choice,anchor in (("全局居中","center"),("全局靠左","w"),("全局靠右","e")):
            self.alignment(choice)
            self.assertTrue(all(str(tree.column(c,"anchor"))==anchor for c in tree["columns"]))
            self.assertEqual(widths,[tree.column(c,"width") for c in tree["columns"]])
            self.assertTrue(all(str(tree.heading(c,"anchor"))=="center" for c in tree["columns"]))
        self.alignment("按列类型")
        self.assertEqual(str(tree.column("c0","anchor")),"w")
        self.assertEqual(str(tree.column("c1","anchor")),"e")
        assert_frame_equal(self.data,self.app.session.current)

    def test_alignment_survives_refresh_search_theme(self):
        self.alignment("全局靠右")
        self.app.preview_range_var.set("前50行")
        self.app.search_var.set("剧情");self.app.search_global();self.wait()
        self.app.set_theme("ibm_dark")
        self.assertTrue(all(str(self.app.data_tree.column(c,"anchor"))=="e" for c in self.app.data_tree["columns"]))
        self.assertLessEqual(len(self.app.data_tree.get_children()),1000)

    def test_blank_y_dropdown_label_and_draw(self):
        self.app.kind_var.set("柱状图")
        self.app.x_var.set("类型")
        self.assertEqual(self.app.y_var.get(),"")
        self.assertEqual(self.app.y_combo.display_var.get(),"（不选：自动统计频次）")
        self.app.y_combo.open();self.root.update()
        self.assertEqual(self.app.y_combo.popup_buttons[0].cget("text"),"（不选：自动统计频次）")
        self.app.y_combo.popup_buttons[0].invoke()
        self.app.draw_chart();self.root.update()
        self.assertEqual(self.app.figure.dataomni_category_frequencies.to_dict(),{"剧情":2,"喜剧":1,"动作":1})
        self.assertIn("频次",self.app.status_var.get())

    def test_import_refresh_preserves_optional_y(self):
        self.app.kind_var.set("饼图")
        self.app.y_var.set("")
        self.app._loaded(self.data,"again")
        self.assertEqual(self.app.y_var.get(),"")
        self.app.refresh()
        self.assertEqual(self.app.y_var.get(),"")
        self.app.kind_var.set("散点图")
        self.assertEqual(self.app.y_var.get(),"票价")

    def test_top20_status_preview_and_four_themes(self):
        data=pd.DataFrame({"类型":[f"分类{i}" for i in range(60)]})
        self.app._loaded(data,"top20")
        self.app.kind_var.set("柱状图");self.app.x_var.set("类型");self.app.y_var.set("")
        self.app.draw_chart();self.root.update()
        self.assertEqual(len(self.app.figure.dataomni_category_frequencies),20)
        self.assertIn("Top 20",self.app.status_var.get())
        for theme in ("ibm_light","ibm_dark","warm_light","warm_dark"):
            self.app.set_theme(theme);self.root.update()
        self.app._preview_chart()
        self.assertIn("Top 20",self.app.status_var.get())

if __name__=="__main__":unittest.main()
