"""Capture actual Tk engineering workflows with isolated user preferences."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gc,json,tempfile,time,tkinter as tk
from tkinter import ttk
from unittest.mock import patch
import numpy as np,pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.core.workflow_templates import replay_pipeline,recipe
from src.core.chart_generator import save_chart
from src.core import data_cleaner as cleaner

def main():
    out=ROOT/'草稿/release-1.11.0';out.mkdir(parents=True,exist_ok=True);screens=[];errors=[]
    with tempfile.TemporaryDirectory(dir=out) as folder,patch('src.ui.ui_theme.preference_path',return_value=Path(folder)/'preferences.json'),patch('src.ui.main_gui.messagebox.showerror',side_effect=lambda title,msg,**kw:errors.append(str(msg))):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update()
        root.report_callback_exception=lambda *a:errors.append(str(a))
        original_error=app.error
        def record_error(exc):
            import traceback
            with (out/'capture-errors.log').open('a',encoding='utf-8') as stream:stream.write(''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
            original_error(exc)
        app.error=record_error
        def wait():
            until=time.monotonic()+60
            while app.busy or app._retired_jobs:root.update();time.sleep(.01);assert time.monotonic()<until
            root.update()
        def capture(name,popup=None):
            root.update();time.sleep(.18);root.update()
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900)
            if popup is not None:
                for win in (popup if isinstance(popup,list) else [popup]):
                    win.update();overlay=ImageGrab.grab(window=win.winfo_id());image.paste(overlay,(win.winfo_rootx()-root.winfo_rootx(),win.winfo_rooty()-root.winfo_rooty()))
            image.save(out/name);screens.append(name)
        try:
            n=180
            data=pd.DataFrame({'订单号':range(1,n+1),'年龄':np.tile(np.arange(20,50),6).astype(float),
                               '消费金额':np.arange(n)*13.5+200,'客户类型':['新客户','回头客','会员']*60,
                               '地区':['华东','华南']*90,'兴趣标签':['阅读,旅行','运动,音乐','数码,摄影']*60,
                               '联系电话':['13912345678']*n})
            data.loc[5,'年龄']=np.nan
            source=out/'体验数据.csv';data.to_csv(source,index=False,encoding='utf-8-sig')
            app._loaded(data,'客户数据.csv');app.left_notebook.select(app.clean_tab)
            cleaning=[recipe('重复值去重',[],{}),recipe('缺失值处理',['年龄'],{'策略':'median'}),
                      recipe('多值字段拆分',['兴趣标签'],{'分隔符':',','去除括号/引号':True}),
                      recipe('特征工程/连续值分箱',['年龄'],{'分箱数量':3,'区间标签':True,'新列':'年龄段'}),
                      recipe('数据脱敏',['联系电话'],{'保留前':3,'保留后':4})]
            replay_pipeline(app.session,cleaning,'演示步骤');app.refresh();app.open_clean_templates();app.pipeline_name.set('客户数据标准清洗');app.pipeline_save_button.invoke()
            capture('01_pipeline_save_1440x900.png',app.pipeline_window)
            app.pipeline_window.destroy();app._loaded(data,'新客户数据.csv');app.open_clean_templates();app.pipeline_name.set('客户数据标准清洗');app.pipeline_replay_button.invoke();wait()
            capture('02_pipeline_replay_1440x900.png',app.pipeline_window);app.pipeline_window.destroy()
            app.preview_navigation.hidden={'联系电话','订单号'};app.preview_navigation.decorate()
            app.left_notebook.select(app.viz_tab);app.kind_var.set('柱状图');app.x_var.set('客户类型');app.y_var.set('消费金额');app.chart_palette_var.set('viridis');app.chart_title_var.set('客户群体 · 平均消费')
            app.chart_width_var.set('10');app.chart_height_var.set('5.5');app.open_styles();app.style_edit_name.set('业务周报 · 绿色');app.style_save_button.invoke();app.draw_chart();wait()
            capture('03_chart_style_template_1440x900.png',app.style_window);app.style_window.destroy()
            save_chart(app.figure,out/'styled_chart.png',dpi=180)
            app.open_chart_toolbox();capture('04_chart_toolbox_1440x900.png',app.chart_toolbox);app.chart_toolbox.destroy()
            app.tabs.select(app.model_tab);p=app.model_panel;p.task_var.set('回归');p.target_var.set('消费金额');p.features.clear()
            for name in ('年龄','订单号'):p.features.selection_set(p.features.names.index(name))
            p.start();wait();p.open_explanation();p.pdp_fields.selection_set(0);p.explain_generate_button.invoke();wait();p.explain_window.destroy()
            p.figure_var.set('置换重要性');p._show_figure();root.update();capture('05_model_permutation_1440x900.png')
            p.figure_var.set('线性模型系数');p._show_figure();root.update();capture('06_model_coefficients_1440x900.png')
            p.figure_var.set('部分依赖 PDP');p._show_figure();root.update();capture('07_model_pdp_1440x900.png')
            app.open_sampling();mode,unit,amount,seed,group=app.sample_variables;mode.set('分层抽样');unit.set('样本数');amount.set('90');seed.set('42');group.set('客户类型')
            with patch('src.ui.engineering_tools.filedialog.asksaveasfilename',return_value=str(out/'stratified_sample.csv')):app.sample_export_button.invoke();wait()
            with patch('src.ui.engineering_tools.filedialog.asksaveasfilename',side_effect=[str(out/'train.csv'),str(out/'test.xlsx')]):app.export_model_split(app.sampling_window);wait()
            capture('08_sampling_split_export_1440x900.png',app.sampling_window);app.sampling_window.destroy()
            for ext in ('docx','md'):
                with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(out/f'engineering_report.{ext}')),patch('src.ui.main_gui.messagebox.showinfo'):
                    app.export_report();wait()
            app.workspace.add_recent(source);app.open_recent();capture('09_recent_files_1440x900.png',app.recent_window);app.recent_window.destroy()
            app.workspace.save(app.workspace.snapshot(app.session,app.recovery_config()));app.start_recovery();capture('10_recovery_prompt_1440x900.png',app.recovery_window);app.recovery_restore_button.invoke();wait()
            assert len(app.session.current)==360
            app.open_clean_templates()
            for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
                app.set_theme(theme);root.update();capture(f'11_dialog_{theme}_1440x900.png',app.pipeline_window)
            app.pipeline_window.destroy();app.set_theme('ibm_dark')
            from src.ui.themed_files import FilePicker,ColorPicker
            for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):
                app.set_theme(theme)
                picker=FilePicker(app,'askopenfilename',initialdir=out,title='选择 CSV / Excel',filetypes=[('数据文件','*.csv *.xlsx')])
                color=ColorPicker(app,'#24a148');color.win.geometry(f'520x330+{root.winfo_rootx()+850}+{root.winfo_rooty()+440}')
                capture(f'14_file_color_{theme}_1440x900.png',[picker.win,color.win]);color.win.destroy();picker.win.destroy()
            app.set_theme('ibm_dark')
            from src.ui.themed_dialogs import modal
            def dismiss():
                win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='操作未完成')
                capture('12_friendly_error_dark_1440x900.png',win)
                def visit(w):
                    for child in w.winfo_children():
                        if isinstance(child,ttk.Button) and child.cget('text')=='确定':child.invoke();return True
                        if visit(child):return True
                visit(win)
            root.after(180,dismiss)
            from src.ui.friendly_errors import friendly_error
            modal(app,'操作未完成',friendly_error(PermissionError('raw OS detail')),'showerror')
            app.set_theme('ibm_light');app.open_settings();app.settings_frame.auto_restore.set(False)
            capture('13_recovery_setting_1440x900.png')
            assert not errors,errors
            result=dict(screenshots=screens,rows_after_replay=360,template_steps=len(cleaning),model_charts=['coefficients','permutation','PDP'],errors=errors)
            (out/'screenshots.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
        finally:app.close(force=True);gc.collect()

if __name__=='__main__':main()
