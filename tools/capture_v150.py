"""PCA 2D/3D 真实配置与主窗口截图、高清图片及报告证据。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tempfile,time,json,gc
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from docx import Document
from src.ui.main_gui import DataOmniApp
from src.paths import EXAMPLES_DIR
from src.core.chart_generator import save_chart
from src.core.report_exporter import ReportExporter,ReportChart

def main():
    out=ROOT/'草稿/release-1.5.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    evidence={'sample':'bundled public Iris dataset; unsupervised standardized PCA, not classification accuracy','screenshots':[],'variance':{}}
    with tempfile.TemporaryDirectory(dir=out) as folder,patch('src.ui.ui_theme.preference_path',return_value=Path(folder)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update();errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        def wait():
            deadline=time.monotonic()+40
            while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,dialog=None):
            for _ in range(3):root.update();time.sleep(.08)
            base=ImageGrab.grab(window=root.winfo_id());assert base.size==(1440,900)
            if dialog is not None:
                shot=ImageGrab.grab(window=dialog.win.winfo_id())
                offset=(dialog.win.winfo_rootx()-root.winfo_rootx(),dialog.win.winfo_rooty()-root.winfo_rooty())
                base.paste(shot,offset)
                (screens/name).with_suffix('.json').write_text(json.dumps({'method':'actual root and actual Tk configuration HWND client captures at actual screen coordinates','offset':offset,'dialog_size':shot.size}),encoding='utf-8')
            base.save(screens/name);evidence['screenshots'].append(str(screens/name))
        try:
            data=pd.read_csv(EXAMPLES_DIR/'iris.csv');app._loaded(data,'内置 Iris 数据.csv');app.left_notebook.select(app.viz_tab);app.pca_button.invoke();dialog=app.pca_dialog
            dialog.color_var.set(data.columns[-1])
            for dimensions in (2,3):
                dialog.dimension_var.set(f'{dimensions}D');dialog.generate_button.invoke();assert app.busy;wait()
                assert '累计方差解释率' in app.status_var.get();evidence['variance'][str(dimensions)]={'ratios':app.figure.dataomni_pca['explained_variance_ratio'].tolist(),'status':app.status_var.get()}
                capture(f'0{dimensions-1}_pca_{dimensions}d_configuration_1440x900.png',dialog)
                for ext in ('png','jpg','svg'):save_chart(app.figure,out/f'pca_{dimensions}d.{ext}',dpi=240)
                exporter=ReportExporter(app.session,chart_paths=[ReportChart(app.figure.dataomni_report_name,out/f'pca_{dimensions}d.png')])
                word=exporter.export(out/f'pca_{dimensions}d_report.docx');md=exporter.export(out/f'pca_{dimensions}d_report.md')
                assert len(Document(word).inline_shapes)==1;assert '方差解释率' in md.read_text(encoding='utf-8')
            dialog.close();capture('03_pca_3d_workbench_1440x900.png')
            before=app.figure
            for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):app.set_theme(theme);root.update();assert app.figure is before
            app.set_theme('ibm_light');assert not errors;pd.testing.assert_frame_equal(data,app.session.current)
            evidence['callback_errors']=errors;evidence['data_unchanged']=True;evidence['four_themes']='passed'
            (out/'ui-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(evidence,ensure_ascii=False,indent=2))
        finally:
            if getattr(app,'pca_dialog',None) is not None and app.pca_dialog.win.winfo_exists():app.pca_dialog.close()
            app.close();gc.collect()
if __name__=='__main__':main()
