"""Capture real Tk workflows and exported charts without modifying user preferences."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,tempfile,time,tkinter as tk
from unittest.mock import patch
import pandas as pd
from PIL import ImageGrab,Image,ImageDraw,ImageFont
from src.paths import EXAMPLES_DIR
from src.ui.main_gui import DataOmniApp
from src.core.chart_generator import save_chart
from src.core.model_trainer import train_clustering


def main():
    out=ROOT/'docs/evidence/1.14.0';out.mkdir(parents=True,exist_ok=True)
    errors=[];shots=[]
    with tempfile.TemporaryDirectory(dir=ROOT/'草稿') as temp,patch('src.ui.ui_theme.preference_path',return_value=Path(temp)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1)
        root.report_callback_exception=lambda *v:errors.append(str(v))
        root.state('normal');root.geometry('1440x900+10+10');root.update()
        def wait():
            deadline=time.monotonic()+90
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update();assert not errors,errors
        def capture(name):
            root.update();time.sleep(.15);root.update()
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900)
            image.save(out/name);shots.append(name)
        try:
            frame=pd.read_csv(EXAMPLES_DIR/'iris.csv');features=list(frame.columns[:4]);category=frame.columns[-1]
            app._loaded(frame,'Iris · UCI 公开示例');root.update();app.select_module('可视化')
            for name,label in [('01_grouped_box','多特征分组箱线图'),('02_facet_hist','多特征分面直方图'),('04_multi_y','多 Y 指标分面图')]:
                app.kind_var.set(label);app.x_var.set(category);app.hue_var.set(category);app.viz_features.select_all()
                app.facet_layout_var.set('2x2');app.draw_chart();wait()
                app.viz_page.master.yview_moveto(.30);root.update()
                capture(name+'_1440x900.png')
                for ext in ('png','jpg','svg'):save_chart(app.figure,out/f'{name}.{ext}',dpi=180)
                app.multi_views.add_current()
            app.multi_views.compose.set(True);app.multi_views.generate();wait();capture('05_multiview_1440x900.png')
            app.multi_views.show(3);root.update();capture('06_grid_1440x900.png')
            app.select_module('建模');panel=app.model_panel
            app.run_job('示例 K-Means',lambda:train_clustering(frame,features,k=3,max_k=7),panel._show_result);wait()
            panel.task_var.set('聚类');panel.figure_var.set('肘部法则 + 轮廓系数');panel._show_figure();root.update()
            capture('03_kmeans_dual_1440x900.png')
            for ext in ('png','jpg','svg'):save_chart(panel.figure,out/f'03_kmeans_dual.{ext}',dpi=180)
            panel.cache_current_figure();root.update();capture('07_model_cached_1440x900.png')
            app.open_report_config();root.update();app.report_config_window.destroy()
            assert not errors,errors
        finally:app.close(force=True)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    board=Image.new('RGB',(1600,1050),'#e9edf0');draw=ImageDraw.Draw(board)
    for i,(name,title) in enumerate([('01_grouped_box.png','多特征分组箱线图'),('02_facet_hist.png','按品种着色 · 2×2 直方图'),('03_kmeans_dual.png','肘部法 + 轮廓系数双轴'),('04_multi_y.png','共享分类 X · 多 Y 指标分面')]):
        x=i%2*800;y=i//2*525
        img=Image.open(out/name).convert('RGB');img.thumbnail((770,465));board.paste(img,(x+15+(770-img.width)//2,y+45))
        draw.text((x+18,y+10),title,font=font,fill='#182923')
    board.save(out/'overview.png')
    (out/'screenshots.json').write_text(json.dumps({'dimensions':[1440,900],'screenshots':shots,'errors':errors,'method':'actual Tk callbacks; isolated preferences; public Iris dataset'},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Four requested chart examples, multi-view/grid/cache screenshots and exports completed')


if __name__=='__main__':main()
