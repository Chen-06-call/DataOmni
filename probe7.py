import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.25)
root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
root.update()
# find workbench_frame rows
wf=None
def find(w):
    global wf
    if type(w).__name__=='WorkbenchFrame': wf=w
    for c in w.winfo_children(): find(c)
find(root)
for ch in wf.winfo_children():
    gi=ch.grid_info()
    if gi.get('row') is not None:
        print(f"row{gi['row']} {type(ch).__name__}#{ch.winfo_name()} y={ch.winfo_rooty()} h={ch.winfo_height()} reqh={ch.winfo_reqheight()}")
print("body h", app.body.winfo_height(), "right h", app.right.winfo_height(), "tabs h", app.tabs.winfo_height())
app.close()
