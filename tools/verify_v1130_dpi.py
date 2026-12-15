"""Verify UI scaling without changing Windows display settings; capture real Tk windows."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,tempfile,time,tkinter as tk
from unittest.mock import patch
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp


def main():
    out=ROOT/'草稿/release-1.13.0/dpi';out.mkdir(parents=True,exist_ok=True)
    checks=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp,patch('src.ui.ui_theme.preference_path',return_value=Path(tmp)/'preferences.json'):
        for scale in (1,1.25,1.5,2):
            root=tk.Tk();app=DataOmniApp(root,ui_scale=scale);errors=[]
            root.report_callback_exception=lambda *e:errors.append(str(e))
            root.state('normal');root.geometry(f'{app.px(1040)}x{app.px(700)}+0+0');root.update()
            try:
                for layout in ('A','B','C'):
                    app.set_layout(layout);app.select_module('建模');root.update()
                    for name in ('task_combo','algorithm_combo','target_combo','features','start_button','export_metric_button','chart_frame'):
                        w=getattr(app.model_panel,name);x=w.winfo_rootx()-root.winfo_rootx();y=w.winfo_rooty()-root.winfo_rooty()
                        assert w.winfo_ismapped() and x>=0 and y>=0,(scale,layout,name,x,y)
                        assert x+w.winfo_width()<=root.winfo_width()+1 and y+w.winfo_height()<=root.winfo_height()+1,(scale,layout,name)
                    root.update();image=ImageGrab.grab(window=root.winfo_id());name=f'model_{layout}_{int(scale*100)}.png';image.save(out/name)
                    checks.append({'scale':scale,'layout':layout,'bounds':'ok','actual_pixels':[root.winfo_width(),root.winfo_height()],'screenshot':name})
                # Actual desktop size at this UI scale; property content remains scrollable.
                root.state('zoomed');app.select_module('数据');root.update()
                for w in (app.data_tree,app.preview_navigation.bar,app.search_button):
                    assert w.winfo_ismapped()
                    assert w.winfo_rootx()+w.winfo_width()<=root.winfo_rootx()+root.winfo_width()+1
                ImageGrab.grab(window=root.winfo_id()).save(out/f'maximized_{int(scale*100)}.png')
                assert not errors,errors
            finally:app.close(force=True)
    (out/'dpi-validation.json').write_text(json.dumps({'method':'app ui_scale and Tk scaling; Windows settings unchanged','checks':checks,'errors':[]},indent=2),encoding='utf-8')
    print('12 layout/scale model checks and 4 maximized data checks passed')

if __name__=='__main__':main()
