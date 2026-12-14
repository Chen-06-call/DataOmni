"""Genuine 1440x900 Tk batch views, cache navigation and composed grid evidence."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gc,json,tempfile,time,tkinter as tk
from unittest.mock import patch
from PIL import ImageGrab
import pandas as pd
from src.ui.main_gui import DataOmniApp
from src.paths import EXAMPLES_DIR
from src.core.chart_generator import save_chart


def main():
    out=ROOT/'草稿/release-1.10.1';out.mkdir(parents=True,exist_ok=True)
    evidence={'screenshots':[],'sample':'bundled Iris, 150 real records'}
    with tempfile.TemporaryDirectory(dir=out) as folder,patch('src.ui.ui_theme.preference_path',return_value=Path(folder)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update()
        errors=[];root.report_callback_exception=lambda *a:errors.append(str(a))
        def fail(title,message,**kwargs):raise RuntimeError(f'{title}: {message}')
        error_patch=patch('src.ui.main_gui.messagebox.showerror',side_effect=fail);error_patch.start()
        def wait():
            deadline=time.monotonic()+60
            while app.busy or app._retired_jobs:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name):
            root.update();time.sleep(.15);root.update()
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900)
            image.save(out/name);evidence['screenshots'].append(name)
        try:
            frame=pd.read_csv(EXAMPLES_DIR/'iris.csv');app._loaded(frame,'Iris 鸢尾花.csv')
            x,y,z,_,group=frame.columns
            app.left_notebook.select(app.viz_tab);app.kind_var.set('柱状图');app.x_var.set(group);app.y_var.set('')
            mv=app.multi_views
            mv.add_current();mv.configs[0]['name']='01 · 品种数量'
            app.kind_var.set('小提琴图');app.x_var.set(group);app.y_var.set(z);mv.add_current();mv.configs[1]['name']='02 · 花瓣长度分布'
            mv.add_spec('pca',{'feature_cols':list(frame.columns[:4]),'n_components':2,'color_col':group},'PCA 品种投影')
            mv._refresh_configs();mv.compose.set(True);mv.layout.set('2x2')
            # Scroll existing form to actual batch controls, without changing the layout.
            canvas=mv.frame.master.master
            root.update();canvas.yview_moveto(max(0,(mv.frame.winfo_y()-65)/mv.frame.master.winfo_height()));root.update()
            mv.generate();wait();assert len(mv.views)==4
            identities=[id(v.figure) for v in mv.views]
            mv.show(1);root.update();capture('01_batch_cached_view_1440x900.png')
            mv.show(3);root.update();capture('02_grid_2x2_1440x900.png')
            for ext in ('png','jpg','svg'):save_chart(app.figure,out/f'iris_multi_grid.{ext}',dpi=240)
            mv.show(2);root.update();capture('03_independent_pca_1440x900.png')
            mv.show(0);mv.include.set(True);mv.pin_report();mv.show(3)
            for ext in ('docx','md'):
                with patch('src.ui.main_gui.filedialog.asksaveasfilename',return_value=str(out/f'multi_view_report.{ext}')),patch('src.ui.main_gui.messagebox.showinfo'):
                    app.export_report();wait()
            # A real clipboard copy, in addition to the regression callback test.
            import ctypes
            app.copy_chart();wait()
            evidence['copy_status']=app.status_var.get()
            assert ctypes.windll.user32.IsClipboardFormatAvailable(8),evidence
            assert identities==[id(v.figure) for v in mv.views]
            assert not errors,errors
            evidence.update(view_names=[v.name for v in mv.views],same_figures=True,clipboard=True,callback_errors=errors,
                            grid=mv.views[-1].figure.dataomni_multi_grid)
        finally:app.close(force=True);gc.collect();error_patch.stop()
    (out/'screenshots.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
