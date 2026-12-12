"""实拍三簇群体画像及新按钮；Iris 公开样本，不改源文件或用户主题。"""
from pathlib import Path
import sys
import json
import time
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import tkinter as tk
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.core.file_converter import read_file
from src.paths import EXAMPLES_DIR


def main():
    out=ROOT/"草稿/release-0.6.0/screenshots";out.mkdir(parents=True,exist_ok=True)
    root=tk.Tk();errors=[];images=[]
    root.report_callback_exception=lambda *args:errors.append(str(args))
    with patch("src.ui.main_gui.load_theme",return_value="ibm_light"):
        app=DataOmniApp(root,ui_scale=1)
    def wait():
        deadline=time.monotonic()+30
        while app.busy:
            root.update();time.sleep(.01);assert time.monotonic()<deadline
        root.update()
    def capture(name):
        for _ in range(4):root.update();time.sleep(.1)
        image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900),image.size
        image.save(out/name);images.append(str(out/name))
    try:
        root.geometry("1440x900+15+15")
        data=read_file(EXAMPLES_DIR/"iris.csv")
        app._loaded(data,"公开 Iris 聚类画像")
        panel=app.model_panel;app.tabs.select(app.model_tab)
        panel.task_var.set("聚类");panel.k_var.set("3");panel._select_all()
        panel.start_button.invoke();wait()
        assert len(panel.result.figures)==2
        capture("01_clustering_button_1440x900.png")
        panel.profile_button.invoke();wait()
        assert panel.figure_var.get()=="群体画像雷达图"
        assert len(panel.figure.axes[0].lines)==3
        capture("02_cluster_profile_1440x900.png")
        profile=panel.result.cluster_profile
        profile.means.to_csv(out.parent/"cluster-means.csv",encoding="utf-8-sig")
        profile.normalized.to_csv(out.parent/"cluster-normalized.csv",encoding="utf-8-sig")
        app.set_theme("ibm_dark");root.update()
        capture("03_cluster_profile_dark_1440x900.png")
        for geometry in ("1040x700","1120x760","1440x900","1920x1080"):
            root.geometry(geometry);root.update()
            button=panel.profile_button
            assert button.winfo_ismapped()
            assert button.winfo_rootx()+button.winfo_width()<=root.winfo_rootx()+root.winfo_width()
            assert button.winfo_rooty()+button.winfo_height()<=root.winfo_rooty()+root.winfo_height()
        assert not errors,errors
        record={"images":images,"source":"assets/examples/iris.csv and iris.source.json", "clusters":3,
                "features":list(profile.means.columns),"counts":profile.counts.to_dict(),
                "means":profile.means.to_dict("index"),"normalized":profile.normalized.to_dict("index"),
                "normalization":"per feature across cluster means; constant=0; finite observed values only",
                "callback_errors":errors,"widths":[1040,1120,1440,1920]}
        (out.parent/"screenshots.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    finally:app.close()


if __name__=="__main__":main()
