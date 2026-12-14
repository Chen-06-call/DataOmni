"""Capture genuine Tk views and native OLE callback fixture with isolated preferences."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gc
import json
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
from PIL import ImageGrab
import pandas as pd
from src.ui.main_gui import DataOmniApp
from tests.native_drop_fixture import FileDataObject


def main():
    out=ROOT/'草稿/release-1.10.0';out.mkdir(parents=True,exist_ok=True)
    screens=[];record={'native_drag_fixture':'CF_HDROP IDataObject -> registered Windows IDropTarget callbacks'}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch('src.ui.ui_theme.preference_path',return_value=Path(directory)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20')
        errors=[];root.report_callback_exception=lambda *a:errors.append(str(a))
        def wait():
            deadline=time.monotonic()+40
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,popup=None):
            root.update();time.sleep(.15);root.update()
            image=ImageGrab.grab(window=root.winfo_id())
            if popup is not None:
                popup.update(); overlay=ImageGrab.grab(window=popup.winfo_id())
                offset=(popup.winfo_rootx()-root.winfo_rootx(),popup.winfo_rooty()-root.winfo_rooty())
                image.paste(overlay,offset)
            assert image.size==(1440,900),image.size
            image.save(out/name);screens.append(name)
        try:
            frame=pd.DataFrame({'订单编号':range(10001,12506),
                                '销售额':[float(50+(i*17)%450) for i in range(2505)],
                                '产品类型':[['办公','数码','家居','文创'][i%4] for i in range(2505)],
                                '地区':[['华东','华南','华北'][i%3] for i in range(2505)]})
            path=out/'销售分析_2505行.csv';frame.to_csv(path,index=False,encoding='utf-8-sig')
            native=FileDataObject(app.file_drop,[path]);assert native.enter()==1
            root.update();capture('01_native_drag_hover_1440x900.png')
            assert native.drop()==1;root.update();wait()
            assert len(app.session.current)==2505
            app.preview_range_var.set('前50行');capture('02_dropped_data_1440x900.png')
            nav=app.preview_navigation;nav.sort('销售额');wait()
            nav.hidden={'地区'};nav.decorate();nav.open_columns();root.update()
            nav.column_window.geometry(f'420x400+{root.winfo_rootx()+930}+{root.winfo_rooty()+130}')
            capture('03_sort_columns_1440x900.png',nav.column_window);nav.column_window.destroy()
            nav.hidden.clear();nav.decorate();app.open_filter();root.update()
            app.filter_window.geometry(f'780x460+{root.winfo_rootx()+450}+{root.winfo_rooty()+250}')
            row=app.filter_rows[0];row['column'].set('销售额');row['operator'].set('between');row['value'].set('300');row['upper'].set('450')
            capture('04_filter_conditions_1440x900.png',app.filter_window)
            app.filter_apply_button.invoke();wait();capture('05_filtered_subset_1440x900.png')
            record['filter_counts']={'before':2505,'after':len(app.session.current)}
            app.open_pivot();p=app.pivot_panel
            for var,value in zip(p.variables,['产品类型','地区','销售额']):var.set(value)
            p.aggregation.set('均值');p.generate();wait();capture('06_pivot_table_1440x900.png')
            p.heatmap();wait();capture('07_pivot_heatmap_1440x900.png')
            # Existing export/report path remains the workbench Figure.
            from src.core.chart_generator import save_chart
            save_chart(app.figure,out/'pivot_heatmap.svg')
            from src.core.report_exporter import ReportExporter, ReportChart
            png=out/'pivot_heatmap.png';save_chart(app.figure,png)
            ReportExporter(app.session,chart_paths=[png]).export(out/'pivot_analysis_report.docx')
            with patch('src.ui.table_tools.messagebox.askyesno',return_value=True):app.clear_filters();wait()
            app.tabs.select(app.preview_tab);app.preview_tabs.select(app.preview_data_tab)
            app.preview_range_var.set('全部');nav.turn(2);capture('08_page_3_beyond_1000_1440x900.png')
            assert min(app.preview_interactions.row_positions.values())==2000
            record['paging']={'source_rows':2505,'last_page_rows':len(app.data_tree.get_children()),'first_source_position':2000}
            gate=threading.Event()
            app.run_job('PCA 长任务取消演示',lambda:gate.wait(4),lambda _:None)
            for _ in range(3):root.update();time.sleep(.1)
            capture('09_task_progress_cancel_1440x900.png');app.cancel_task();gate.set();wait()
            record['cancelled_without_commit']=len(app.session.current)==2505
            assert not errors,errors
            record.update(screenshots=screens,callback_errors=errors)
            (out/'screenshots.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:app.close(force=True);gc.collect()
    print(json.dumps(record,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
