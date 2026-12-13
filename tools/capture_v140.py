"""1.4.0 实际按钮驱动保存、异步预测与原生错误弹窗截图。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gc,json,tempfile,time,subprocess,ctypes
from ctypes import wintypes
from unittest.mock import patch
import tkinter as tk
import pandas as pd
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.paths import EXAMPLES_DIR
from src.core.model_trainer import load_model,predict_new_data
from src.core.file_converter import export_data

def main():
    out=ROOT/'草稿/release-1.4.0';screens=out/'screenshots';screens.mkdir(parents=True,exist_ok=True)
    evidence={'screenshots':[],'sample':'bundled public Iris; first 12 rows used as a separate unlabeled prediction file, not an independent accuracy benchmark'}
    with tempfile.TemporaryDirectory(dir=out) as directory,patch('src.ui.ui_theme.preference_path',return_value=Path(directory)/'preferences.json'):
        root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args))
        root.state('normal');root.geometry('1440x900+20+20');root.update()
        def wait():
            deadline=time.monotonic()+45
            while app.busy:root.update();time.sleep(.01);assert time.monotonic()<deadline
            root.update()
        def capture(name):
            for _ in range(3):root.update();time.sleep(.05)
            image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900);image.save(screens/name);evidence['screenshots'].append(str(screens/name))
        try:
            data=pd.read_csv(EXAMPLES_DIR/'iris.csv');app._loaded(data,'内置 Iris 训练示例.csv');panel=app.model_panel
            app.tabs.select(app.model_tab);panel.target_var.set(data.columns[-1]);panel._select_all()
            panel.start_button.invoke();wait();assert panel.result is not None
            assert str(panel.save_model_button['state'])=='normal';capture('01_trained_save_model_1440x900.png')
            model=out/'iris_model.pkl'
            with patch('src.ui.model_gui.filedialog.asksaveasfilename',return_value=str(model)),patch('src.ui.model_gui.messagebox.showinfo'):
                panel.save_model_button.invoke();wait()
            new=data.iloc[:12,:-1].copy();new_path=out/'iris_new_data.xlsx';new.to_excel(new_path,index=False)
            with patch('src.ui.model_gui.filedialog.askopenfilename',side_effect=[str(model),str(new_path)]),patch('src.ui.model_gui.messagebox.askyesno',return_value=True) as confirm:
                panel.load_model_button.invoke();assert app.busy;wait()
                assert '预测成功，共生成 12 条预测结果' in str(confirm.call_args)
            assert 'Prediction' in app.session.current;assert len(app.session.current)==12
            app.preview_range_var.set('前50行');root.update();app.data_tree.xview_moveto(1);root.update()
            capture('02_new_data_prediction_1440x900.png')
            output=out/'prediction_results.xlsx';export_data(app.session.current,output)
            evidence['prediction']={'rows':len(app.session.current),'labels':app.session.current.Prediction.tolist(),'exported':str(output)}
            missing=out/'missing_features.csv';new.drop(columns=[new.columns[0]]).to_csv(missing,index=False)
            user=ctypes.windll.user32;user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
            payload={'root':root.winfo_id(),'thread':user.GetWindowThreadProcessId(root.winfo_id(),None),'title':'操作未完成','bounds':[root.winfo_rootx(),root.winfo_rooty()],'image':str(screens/'03_missing_features_error_1440x900.png')}
            payload_path=out/'native-dialog-payload.json';payload_path.write_text(json.dumps(payload),encoding='utf-8')
            helper=subprocess.Popen([sys.executable,'-X','utf8','-B',str(ROOT/'tools/capture_native_dialog.py'),str(payload_path)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            before=app.session.current.copy(deep=True)
            with patch('src.ui.model_gui.filedialog.askopenfilename',side_effect=[str(model),str(missing)]),patch('src.ui.model_gui.messagebox.askyesno',return_value=True):
                panel.load_model_button.invoke();wait()
            stdout,stderr=helper.communicate(timeout=40);assert helper.returncode==0,stderr.decode('utf-8',errors='replace')
            assert '缺少模型所需特征列' in app.status_var.get();pd.testing.assert_frame_equal(before,app.session.current)
            evidence['screenshots'].append(payload['image']);evidence['missing_error']=app.status_var.get();evidence['callback_errors']=errors
            assert not errors
            (out/'ui-evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(evidence,ensure_ascii=False,indent=2))
        finally:app.close();gc.collect()
if __name__=='__main__':main()
