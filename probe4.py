import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.5)
root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
app.tabs.select(app.model_tab); root.update()
p = app.model_panel
# walk up from result_content to scroll inner
cur = p.result_content
for _ in range(8):
    print(type(cur).__name__, cur.winfo_name(), "reqh=", cur.winfo_reqheight(), "h=", cur.winfo_height(), "grid:", cur.grid_info())
    cur = cur.master
# check scrollregion
print("scrollregion", p.result_canvas.cget("scrollregion"), "canvas h", p.result_canvas.winfo_height())
# check inner frame parent of panel
par = p.parent
print("panel parent:", type(par).__name__, par.winfo_name(), "reqh", par.winfo_reqheight())
cur=par
while cur and cur is not root:
    print(" up:", type(cur).__name__, cur.winfo_name(), cur.winfo_reqheight())
    cur=cur.master
