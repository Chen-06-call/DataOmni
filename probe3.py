import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.5)
root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
app.tabs.select(app.model_tab); root.update()
p = app.model_panel
c = p.result_canvas
# content frame children
rc = p.result_content
for ch in rc.winfo_children():
    gi=ch.grid_info()
    print(f"{type(ch).__name__}#{ch.winfo_name()} row={gi.get('row')} reqh={ch.winfo_reqheight()} h={ch.winfo_height()}")
print("metric_holder reqh", p.metric_holder.winfo_reqheight(), "chart reqh", p.chart_frame.winfo_reqheight())
print("panel reqh", p.parent.winfo_reqheight(), "scroll inner", p.parent.master.winfo_reqheight() if p.parent.master else None)
# what is p.parent?
print("parent chain:", type(p.parent).__name__, type(p.parent.master).__name__)
