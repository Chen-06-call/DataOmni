"""1.7.0 实际 Tk 按钮生成情感结果及浏览器看板样例。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tempfile,time,json,gc
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.core.chart_generator import generate_interactive_dashboard,save_chart
from src.core.file_converter import export_data
from src.core.report_exporter import ReportExporter,ReportChart
from src.paths import EXAMPLES_DIR

def main():
 out=ROOT/'草稿/release-1.7.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
 evidence={'sample':'Chinese comments are author-written teaching examples, not a survey; Iris is the bundled public sample','screenshots':[]}
 with tempfile.TemporaryDirectory(dir=out) as folder,patch('src.ui.ui_theme.preference_path',return_value=Path(folder)/'preferences.json'):
  root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.state('normal');root.geometry('1440x900+20+20');root.update();errors=[]
  root.report_callback_exception=lambda *args:errors.append(str(args))
  def wait():
   deadline=time.monotonic()+60
   while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
   root.update()
  def capture(name):
   for _ in range(3):root.update();time.sleep(.05)
   image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900);image.save(screens/name);evidence['screenshots'].append(str(screens/name))
  try:
   iris=pd.read_csv(EXAMPLES_DIR/'iris.csv');app._loaded(iris,'Iris.csv')
   # 用真正的主界面按钮生成并打开 HTML，复制临时文件作为交付样例。
   app.dashboard_button.invoke();wait();path=app.dashboard_path
   import shutil
   shutil.copy2(path,out/'iris_dashboard.html');evidence['dashboard']={'path':str(path),'copy':str(out/'iris_dashboard.html')}
   generate_interactive_dashboard(iris,{'output':out/'iris_dashboard_dark.html','template':'plotly_dark','open_browser':False})
   comments=['这个产品很好，质量优秀，非常喜欢','服务态度差，完全不满意','体验不错，很满意','太差了，失望，不会再买','一般般','物流很快，包装精美，值得推荐','糟糕的体验，质量很差','这个功能很好用','普通的一天','非常开心，超级棒','很失望，浪费钱','一般']
   data=pd.DataFrame({'评论':comments,'编号':range(1,len(comments)+1)})
   app._loaded(data,'中文情感教学样例.csv');app.left_notebook.select(app.clean_tab);app.open_sentiment_dialog();root.update()
   dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel));panel=dialog.winfo_children()[0]
   combo=next(w for w in panel.winfo_children() if w.winfo_class()=='TCombobox');combo.set('评论')
   button=next(w for w in panel.winfo_children() if w.winfo_class()=='TButton' and w.cget('text')=='开始分析')
   button.invoke();assert app.busy;wait();evidence['sentiment_counts']=app.figure.dataomni_sentiment_counts.to_dict()
   capture('02_sentiment_distribution_1440x900.png')
   save_chart(app.figure,out/'sentiment_distribution.png',dpi=240)
   exporter=ReportExporter(app.session,chart_paths=[ReportChart('中文情感占比',out/'sentiment_distribution.png')])
   exporter.export(out/'sentiment_report.docx');exporter.export(out/'sentiment_report.md')
   export_data(app.session.current,out/'sentiment_results.xlsx')
   app.preview_tabs.select(app.preview_data_tab);app.preview_range_var.set('前50行');root.update();app.data_tree.xview_moveto(1);root.update()
   capture('03_sentiment_columns_1440x900.png')
   assert 'Sentiment_Score' in app.session.current and 'Sentiment_Label' in app.session.current
   for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):app.set_theme(theme);root.update()
   app.set_theme('ibm_light');app.undo();wait();pd.testing.assert_frame_equal(data,app.session.current)
   evidence['undo_restores_input']=True;evidence['callback_errors']=errors;assert not errors
   (out/'ui-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(evidence,ensure_ascii=False,indent=2))
  finally:app.close();gc.collect()
if __name__=='__main__':main()
