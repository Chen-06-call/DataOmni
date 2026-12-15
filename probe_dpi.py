import tkinter as tk
from unittest.mock import patch
from src.ui.main_gui import DataOmniApp

root = tk.Tk()
with patch('src.ui.ui_theme.load_theme', return_value='ibm_light'):
    app = DataOmniApp(root, ui_scale=1.5)
root.state("normal")
root.geometry(f"{app.px(1040)}x{app.px(700)}")
app.tabs.select(app.model_tab)
root.update()
print("root", root.winfo_width(), root.winfo_height())
panel = app.model_panel
for name in ("task_combo","algorithm_combo","target_combo","features","start_button",
             "export_metric_button","export_prediction_button","save_figures_button",
             "format_combo","note_text","chart_frame","figure_combo"):
    w = getattr(panel, name)
    print(f"{name:26s} x={w.winfo_rootx()} y={w.winfo_rooty()} w={w.winfo_width()} h={w.winfo_height()} mapped={w.winfo_ismapped()}")
for w in [panel.features, panel.note_text, panel.chart_frame]:
    chain=[]
    cur=w
    while cur and cur is not root:
        gi=cur.grid_info()
        chain.append(f"{type(cur).__name__}#{cur.winfo_name()}[r{gi.get('row')},c{gi.get('column')} reqh={cur.winfo_reqheight()}]")
        cur=cur.master
    print("---", w.winfo_name()); print("\n".join(chain[:8]))
