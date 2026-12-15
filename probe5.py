import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp
for scale in (1.25,1.5):
    root = tk.Tk()
    with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
        app = DataOmniApp(root, ui_scale=scale)
    root.state("normal"); root.geometry(f"{app.px(1040)}x{app.px(700)}")
    app.tabs.select(app.model_tab); root.update()
    print(f"=== scale {scale} root {root.winfo_height()}")
    t=app.tabs; print("tabs y",t.winfo_rooty(),"h",t.winfo_height())
    mt=app.model_tab; print("model_tab y",mt.winfo_rooty(),"h",mt.winfo_height(),"reqh",mt.winfo_reqheight())
    # notebook page = model_tab's child? model_tab IS page frame
    for ch in mt.winfo_children():
        print("  child",type(ch).__name__,ch.winfo_name(),"y",ch.winfo_rooty(),"h",ch.winfo_height(),"reqh",ch.winfo_reqheight())
    p=app.model_panel
    print("panel.parent(inner) reqh",p.parent.winfo_reqheight())
    app.close(); root.destroy()
