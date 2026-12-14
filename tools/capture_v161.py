"""1.6.0 使用内置 Iris 真实配置、组合和双图截图及导出报告证据。"""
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
    out=ROOT/'草稿/release-1.6.1';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    evidence={'sample':'bundled public Iris; count and mean petal length, not invented movie ratings','screenshots':[]}
    with tempfile.TemporaryDirectory(dir=out) as folder,patch('src.ui.ui_theme.preference_path',return_value=Path(folder)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update();errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        def wait():
            deadline=time.monotonic()+45
            while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name,dialog=None):
            for _ in range(3):root.update();time.sleep(.05)
            base=ImageGrab.grab(window=root.winfo_id());assert base.size==(1440,900)
            if dialog:
                image=ImageGrab.grab(window=dialog.win.winfo_id());offset=(dialog.win.winfo_rootx()-root.winfo_rootx(),dialog.win.winfo_rooty()-root.winfo_rooty());base.paste(image,offset)
                (screens/name).with_suffix('.json').write_text(json.dumps({'method':'actual root and configuration HWND captures at actual screen coordinates','offset':offset,'size':image.size}),encoding='utf-8')
            base.save(screens/name);evidence['screenshots'].append(str(screens/name))
        def save_reports(label):
            for ext in ('png','jpg','svg'):save_chart(app.figure,out/f'{label}.{ext}',dpi=240)
            exporter=ReportExporter(app.session,chart_paths=[ReportChart(app.figure.dataomni_report_name,out/f'{label}.png')])
            doc=exporter.export(out/f'{label}_report.docx');exporter.export(out/f'{label}_report.md');assert len(Document(doc).inline_shapes)==1
        try:
            data=pd.read_csv(EXAMPLES_DIR/'iris.csv');app._loaded(data,'内置 Iris 数据.csv');app.left_notebook.select(app.viz_tab);app.chart_palette_var.set('viridis')
            x,y,z,color,group=list(data.columns)
            app.kind_var.set('组合叠加图');app.open_composite();d=app.composite_dialog
            # 展示真正的 ttk 下拉弹出列表，按实际 HWND 与坐标捕获。
            root.update();combo=d.left.kind_combo
            root.tk.call('ttk::combobox::Post',str(combo));root.update()
            pop=root.tk.call('ttk::combobox::PopdownWindow',str(combo))
            base=ImageGrab.grab(window=root.winfo_id())
            shot=ImageGrab.grab(window=d.win.winfo_id());base.paste(shot,(d.win.winfo_rootx()-root.winfo_rootx(),d.win.winfo_rooty()-root.winfo_rooty()))
            hwnd=int(str(root.tk.call('winfo','id',pop)),0)
            shot=ImageGrab.grab(window=hwnd)
            offset=(int(root.tk.call('winfo','rootx',pop))-root.winfo_rootx(),int(root.tk.call('winfo','rooty',pop))-root.winfo_rooty())
            base.paste(shot,offset);base.save(screens/'01_seven_types_dropdown_1440x900.png')
            evidence['screenshots'].append(str(screens/'01_seven_types_dropdown_1440x900.png'))
            root.tk.call('ttk::combobox::Unpost',str(combo));root.update()
            evidence['types']=list(combo['values'])
            d.left.kind.set('箱线图');d.left.x.set(group);d.left.y.set(z)
            d.right.kind.set('散点图');d.right.x.set(group);d.right.y.set(z);d.dual_y.set(False)
            d.generate_button.invoke();wait();dots=next(c for c in app.figure.axes[0].collections if c.get_zorder()==3)
            evidence['jitter_points']=len(dots.get_offsets());assert evidence['jitter_points']==150;d.close()
            capture('02_box_scatter_jitter_1440x900.png');save_reports('iris_box_jitter')
            app.open_composite();d=app.composite_dialog
            d.left.kind.set('柱状图');d.left.x.set(group);d.left.y.set(z);d.left.aggregation.set('平均值')
            d.right.kind.set('折线图');d.right.x.set(group);d.right.y.set(y);d.right.aggregation.set('平均值');d.dual_y.set(True)
            d.generate_button.invoke();wait();assert len(app.figure.axes)==2;d.close()
            capture('03_bar_line_dual_y_1440x900.png');save_reports('iris_bar_line')
            for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):app.set_theme(theme);root.update()
            app.set_theme('ibm_light');pd.testing.assert_frame_equal(data,app.session.current);assert not errors;evidence['callback_errors']=errors;evidence['data_unchanged']=True
            (out/'ui-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(evidence,ensure_ascii=False,indent=2))
        finally:app.close();gc.collect()
if __name__=='__main__':main()
