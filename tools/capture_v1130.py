"""Real Tk screenshots and 3x6 layout/theme matrix; isolated user configuration."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import argparse,json,tempfile,time,tkinter as tk
from unittest.mock import patch
import numpy as np
import pandas as pd
from PIL import Image,ImageDraw,ImageFont,ImageGrab
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true');args=parser.parse_args()
    out=ROOT/'草稿/release-1.13.0';out.mkdir(parents=True,exist_ok=True)
    shots=[];errors=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp,patch('src.ui.ui_theme.preference_path',return_value=Path(tmp)/'preferences.json'),patch('src.ui.main_gui.messagebox.showerror',side_effect=lambda title,msg,**kw:errors.append(str(msg))):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1)
        root.report_callback_exception=lambda *e:errors.append(str(e))
        root.state('normal');root.geometry('1440x900+10+10');root.update()
        def wait():
            deadline=time.monotonic()+180
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update();assert not errors,errors
        def capture(name,popup=None):
            root.update();time.sleep(.2);root.update()
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900),image.size
            if popup is not None:
                popup.update();overlay=ImageGrab.grab(window=popup.winfo_id())
                image.paste(overlay,(popup.winfo_rootx()-root.winfo_rootx(),popup.winfo_rooty()-root.winfo_rooty()))
            image.save(out/name);shots.append(name)
        try:
            capture('import_empty_1440x900.png')
            n=2400;rng=np.random.default_rng(1130)
            frame=pd.DataFrame({'客户编号':[f'C{i:05}' for i in range(n)],'渠道':np.resize(['线上商城','直营门店','合作伙伴'],n),'交易金额':np.round(rng.uniform(90,1500,n),2),'消费次数':rng.integers(1,30,n),'满意度':np.round(rng.uniform(2,5,n),1),'日期':pd.date_range('2025-01-01',periods=n,freq='h').strftime('%Y-%m-%d')})
            source=out/'工作台演示.csv';frame.to_csv(source,index=False,encoding='utf-8-sig')
            app.load_path(source);wait();app.preview_range_var.set('前50行');root.update()
            for layout,theme in (('A','ibm_light'),('B','mist_blue'),('C','ibm_dark')):
                app.set_theme(theme);app.set_layout(layout);app.select_module('数据');root.update()
                capture(f'layout_{layout}_1440x900.png')
            if args.quick:return
            # Theme matrix and representative image board.
            for layout in ('A','B','C'):
                for theme in THEMES:
                    app.set_layout(layout);app.set_theme(theme);capture(f'matrix_{layout}_{theme}_1440x900.png')
            font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
            board=Image.new('RGB',(1500,1110),'#e9edf0');draw=ImageDraw.Draw(board)
            for i,(key,colors) in enumerate(THEMES.items()):
                x=(i%2)*750;y=(i//2)*370
                img=Image.open(out/f'matrix_A_{key}_1440x900.png').resize((720,324))
                board.paste(img,(x+15,y+38));draw.text((x+18,y+7),f'{i+1:02}  {colors["label"]}',font=font,fill='#182923')
            board.save(out/'six_themes_overview.png')
            app.set_layout('A');app.set_theme('ibm_light');app.select_module('清洗');capture('cleaning_1440x900.png')
            app.select_module('分析');app.open_pivot();root.update()
            p=app.pivot_panel;p.variables[0].set('渠道');p.variables[1].set('消费次数');p.variables[2].set('交易金额');p.aggregation.set('均值');p.generate();wait()
            capture('pivot_1440x900.png');p.heatmap();wait();capture('pivot_heatmap_1440x900.png')
            app.select_module('可视化')
            for kind,x,y in [('bar','渠道',''),('scatter','消费次数','交易金额'),('hist','交易金额','')]:
                app.multi_views.add_spec(kind,{'x':x,'y':y or None})
            app.multi_views.compose.set(True);app.multi_views.generate();wait()
            capture('multiview_1440x900.png');app.multi_views.show(len(app.multi_views.views)-1);root.update();capture('composition_1440x900.png')
            app.select_module('建模');p=app.model_panel;p.task_var.set('回归');p.target_var.set('交易金额');p.features.clear()
            for c in ('消费次数','满意度'):p.features.selection_set(p.features.names.index(c))
            p.start();wait();capture('model_1440x900.png')
            app.open_report_config();root.update();capture('report_1440x900.png',app.report_config_window);app.report_config_window.destroy()
            app.open_settings();capture('settings_1440x900.png');app.settings_frame.cancel()
            app.open_help();capture('help_1440x900.png');app.show_workbench()
            app.toggle_task_panel();capture('task_center_1440x900.png')
            import threading
            gate=threading.Event()
            app.run_job('验证后台取消（不修改数据）',lambda:gate.wait(10),lambda _:None)
            root.update();capture('task_running_1440x900.png')
            app.cancel_task();capture('task_cancelling_1440x900.png')
            gate.set();wait();capture('task_cancelled_1440x900.png')
        finally:
            (out/'screenshots.json').write_text(json.dumps({'screenshots':shots,'errors':errors,'dimensions':[1440,900],'method':'actual Tk app; isolated configuration; callbacks through existing UI controllers'},ensure_ascii=False,indent=2),encoding='utf-8')
            app.close(force=True)

if __name__=='__main__':main()
