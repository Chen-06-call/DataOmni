import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.5)
root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
app.tabs.select(app.model_tab); root.update()
p = app.model_panel
# find panel frame and children
def show(w, d=0, maxd=4):
    if d>maxd: return
    gi=w.grid_info()
    print("  "*d + f"{type(w).__name__}#{w.winfo_name()} row={gi.get('row')} col={gi.get('column')} reqh={w.winfo_reqheight()} reqw={w.winfo_reqwidth()} h={w.winfo_height()}")
    for c in w.winfo_children():
        if c.winfo_manager()=='grid': show(c,d+1,maxd)
show(p.parent)  # the inner frame inside canvas? parent is scroll inner
