"""Capture actual 1440x900 Tk workflows and export reproducible business reports."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import gc
import json
import tempfile
import time
import tkinter as tk
from unittest.mock import patch
import numpy as np
import pandas as pd
from PIL import ImageGrab
from src.core.file_converter import export_data
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


def example_transactions():
    rng=np.random.default_rng(1120)
    rows=[];reference=pd.Timestamp('2026-12-15')
    for i in range(1,61):
        band=(i-1)//10
        count=[18,12,3,2,16,2][band]
        recency=[0,7,3,50,120,230][band]+int(rng.integers(0,8))
        latest=reference-pd.Timedelta(days=recency)
        for j in range(count):
            date=latest-pd.Timedelta(days=int(j*10+rng.integers(0,6)))
            amount=round(float(rng.uniform(500,1800) if band in (0,4) else rng.uniform(50,500)),2)
            rows.append([f'C{i:03}',date.strftime('%Y-%m-%d'),amount,['线上','门店','社群'][i%3]])
    rows.append(['C999','无效日期',199.,'门店'])
    return pd.DataFrame(rows,columns=['customer_id','交易日期','交易金额','渠道'])


def main():
    out=ROOT/'草稿/release-1.12.0';out.mkdir(parents=True,exist_ok=True)
    screenshots=[];errors=[];reports=[]
    with tempfile.TemporaryDirectory(dir=out) as temp, \
         patch('src.ui.ui_theme.preference_path',return_value=Path(temp)/'preferences.json'), \
         patch('src.ui.main_gui.messagebox.showerror',side_effect=lambda title,msg,**kw:errors.append(str(msg))), \
         patch('src.ui.main_gui.messagebox.showinfo'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1)
        root.report_callback_exception=lambda *e:errors.append(str(e))
        root.state('normal');root.geometry('1440x900+20+20');root.update()
        def wait():
            deadline=time.monotonic()+90
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update();assert not errors,errors
        def capture(name,popup=None):
            root.update();time.sleep(.25);root.update()
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900),image.size
            if popup is not None:
                popup.update();overlay=ImageGrab.grab(window=popup.winfo_id())
                image.paste(overlay,(popup.winfo_rootx()-root.winfo_rootx(),popup.winfo_rooty()-root.winfo_rooty()))
            image.save(out/name);screenshots.append(name)
        try:
            data=example_transactions();source=out/'示例交易.csv';export_data(data,source)
            app.load_path(source);wait()
            p=app.advanced_panel;app.tabs.select(app.advanced_tab);p.pages.select(p.rfm_tab)
            p.rfm_customer_var.set('customer_id');p.rfm_date_var.set('交易日期');p.rfm_amount_var.set('交易金额')
            p.rfm_reference_var.set('2026-12-15');p.rfm_button.invoke();wait()
            capture('01_rfm_summary_1440x900.png')
            p.rfm_tables.select(1);capture('02_rfm_detail_1440x900.png')
            for ext in ('csv','xlsx'):
                path=out/('RFM客户明细.'+ext)
                with patch('src.ui.advanced_algorithms.filedialog.asksaveasfilename',return_value=str(path)):
                    p.rfm_export_button.invoke();wait()
            export_data(p.rfm_result.summary,out/'RFM分层汇总.xlsx')
            for ext in ('png','jpg','svg'):
                with patch('src.ui.advanced_algorithms.filedialog.asksaveasfilename',return_value=str(out/('RFM分层图.'+ext))):
                    p.rfm_save_button.invoke();wait()
            p.pages.select(p.timeseries_tab);p.ts_date_var.set('交易日期');p.ts_value_var.set('交易金额')
            p.ts_frequency_var.set('月');p.ts_agg_var.set('求和');p.ts_ma_var.set('3');p.ts_button.invoke();wait()
            capture('03_timeseries_1440x900.png')
            with patch('src.ui.advanced_algorithms.filedialog.asksaveasfilename',return_value=str(out/'月度交易汇总.xlsx')):
                p.ts_export_button.invoke();wait()
            with patch('src.ui.advanced_algorithms.filedialog.asksaveasfilename',return_value=str(out/'月度交易趋势.png')):
                p.ts_save_button.invoke();wait()
            for template in ('标准版','精简版','详细版'):
                for ext in ('docx','md'):
                    app.export_report();root.update()
                    app.report_template_var.set(template)
                    for key,var in app.report_section_vars.items():var.set(key in ('overview','business'))
                    if template=='详细版' and ext=='docx':capture('04_report_config_1440x900.png',app.report_config_window)
                    path=out/(f'DataOmni业务分析_{template}.{ext}')
                    with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(path)):
                        app.report_apply_button.invoke();wait()
                    assert path.is_file();reports.append(path.name)
            p.pages.select(p.rfm_tab);p.rfm_tables.select(0)
            for theme in THEMES:
                app.set_theme(theme);app.open_report_config()
                capture(f'05_report_theme_{theme}_1440x900.png',app.report_config_window)
                app.report_config_window.destroy()
            result=dict(screenshots=screenshots,reports=reports,transactions=len(data),customers=len(p.rfm_result.detail),
                        invalid_dates=p.rfm_result.invalid_dates,summary=p.rfm_result.summary.to_dict(orient='records'),
                        trend_periods=len(p.ts_result.table),errors=errors)
            (out/'screenshots.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(result,ensure_ascii=False,indent=2))
        finally:
            app.close(force=True);gc.collect()


if __name__=='__main__':main()
