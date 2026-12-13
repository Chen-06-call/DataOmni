"""1.3.0：真实 Tk 全局对齐、无 Y 频次图和 Top20 截图；不修改真实用户配置。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import gc,json,tempfile,time
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.core.chart_generator import save_chart

def main():
    out=ROOT/"草稿/release-1.3.0";screens=out/"screenshots"
    screens.mkdir(parents=True,exist_ok=True)
    evidence={"source":"人工构造电影教学数据，不是真实电影市场统计","screenshots":[]}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch("src.ui.ui_theme.preference_path",return_value=Path(directory)/"preferences.json"):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        root.state("normal");root.geometry("1440x900+20+20");root.update()
        def capture(name):
            for _ in range(3):root.update();time.sleep(.06)
            image=ImageGrab.grab(window=root.winfo_id())
            assert image.size==(1440,900),image.size
            image.save(screens/name);evidence["screenshots"].append(str(screens/name))
        def align(value):
            app.alignment_var.set(value);app.alignment_combo.event_generate("<<ComboboxSelected>>")
            root.update()
        try:
            kinds=["剧情"]*9+["喜剧"]*7+["动作"]*5+["科幻"]*4+["动画"]*3+["纪录片"]*2
            data=pd.DataFrame({"影片编号":range(1001,1031),"影片名称":[f"教学电影 {i:02d}" for i in range(1,31)],
                               "电影类型":kinds,"示例票价":[30+(i%5)*5 for i in range(30)]})
            app._loaded(data,"电影类型频次教学.csv")
            app.preview_range_var.set("前50行");root.update()
            for name,mode,anchor in (("01_center_alignment_1440x900.png","全局居中","center"),
                                     ("02_right_alignment_1440x900.png","全局靠右","e")):
                align(mode)
                assert all(str(app.data_tree.column(c,"anchor"))==anchor for c in app.data_tree["columns"])
                capture(name)
            evidence["alignment_modes"]=["全局居中","全局靠右"]
            app.left_notebook.select(app.viz_tab);app.kind_var.set("柱状图")
            app.x_var.set("电影类型");app.y_var.set("")
            assert app.y_combo.display_var.get()=="（不选：自动统计频次）"
            app.draw_button.invoke();root.update()
            expected=data["电影类型"].value_counts()
            pd.testing.assert_series_equal(app.figure.dataomni_category_frequencies,expected)
            capture("03_category_frequency_bar_1440x900.png")
            save_chart(app.figure,out/"movie_frequency.png",dpi=200)
            evidence["frequencies"]=expected.to_dict()
            for kind in ("条形图","饼图","环形图"):
                app.kind_var.set(kind);app.y_var.set("");app.draw_chart();root.update()
                assert app.figure.dataomni_category_frequencies.to_dict()==expected.to_dict()
                save_chart(app.figure,out/f"{kind}.png")
            high=pd.DataFrame({"电影类型":[f"类型{i:02d}" for i in range(60) for _ in range(i+1)]})
            app._loaded(high,"高基数分类教学.csv")
            app.kind_var.set("柱状图");app.x_var.set("电影类型");app.y_var.set("")
            app.draw_chart();root.update()
            assert len(app.figure.dataomni_category_frequencies)==20
            assert "Top 20" in app.status_var.get()
            capture("04_category_top20_1440x900.png")
            evidence["top20"]={"all_categories":60,"displayed":20,"notice":app.status_var.get()}
            for mode,anchor in (("全局居中","center"),("全局靠右","e")):
                align(mode)
                for theme in ("ibm_light","ibm_dark","warm_light","warm_dark"):
                    app.set_theme(theme);root.update()
                    assert all(str(app.data_tree.column(c,"anchor"))==anchor for c in app.data_tree["columns"])
            app.set_theme("ibm_light")
            for size in ("1040x700","1440x900"):
                root.geometry(size);root.update()
                app.preview_tabs.select(app.preview_data_tab);root.update()
                for widget in (app.alignment_combo,app.search_button,app.data_tree):
                    assert widget.winfo_rootx()+widget.winfo_width()<=root.winfo_rootx()+root.winfo_width()
                    assert widget.winfo_rooty()+widget.winfo_height()<=root.winfo_rooty()+root.winfo_height()
            evidence["callback_errors"]=errors;assert not errors,errors
            (out/"ui-evidence.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf-8")
            print(json.dumps(evidence,ensure_ascii=False,indent=2))
        finally:
            app.close();gc.collect()
if __name__=="__main__":main()
