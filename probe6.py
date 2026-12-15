import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.25)
root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
app.tabs.select(app.model_tab); root.update()
print("root",root.winfo_height(),"model_tab h",app.model_tab.winfo_height(),"y",app.model_tab.winfo_rooty())
p=app.model_panel
for name in ("task_combo","features","start_button","note_text","chart_frame","figure_combo","metric_holder"):
    w=getattr(p,name,None)
    if w: print(f"{name:20s} y={w.winfo_rooty()} h={w.winfo_height()} bottom={w.winfo_rooty()+w.winfo_height()}")
