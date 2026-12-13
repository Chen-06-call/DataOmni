"""1.4.0 完整预处理/标签保存与真实 Tk 异步预测回归。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile,time,unittest,tkinter as tk,gc
from unittest.mock import patch
import joblib,numpy as np,pandas as pd
from pandas.testing import assert_frame_equal
from src.core import model_trainer as trainer
from src.ui.main_gui import DataOmniApp


def sample():
    return pd.DataFrame({'age':range(50),'group':['A','B']*25,'outcome':['留存','流失']*25,'value':np.arange(50)*3.+2})

class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'模型.pkl';self.data=sample()
    def tearDown(self): self.tmp.cleanup();gc.collect()
    def train(self,task='分类',algo=None):
        if task=='分类':return trainer.train_classification(self.data,'outcome',['age','group'],algo or '逻辑回归')
        return trainer.train_regression(self.data,'value',['age'],algo or '线性回归')
    def test_four_algorithms_roundtrip_and_reorder(self):
        for task,algorithms in [('分类',['逻辑回归','随机森林分类']),('回归',['线性回归','随机森林回归'])]:
            for algo in algorithms:
                result=self.train(task,algo);trainer.save_model(result,self.path)
                bundle=trainer.load_model(self.path)
                new=self.data.iloc[:7][['group','age']].copy();new.index=[1]*7;before=new.copy(deep=True)
                out=trainer.predict_new_data(bundle,new)
                raw=result.model.predict(trainer._clean_features(new[result.feature_names]))
                expected=[result.class_labels[int(v)] for v in raw] if task=='分类' else raw
                self.assertEqual(out['Prediction'].tolist(),list(expected));self.assertEqual(list(out.index),[1]*7)
                assert_frame_equal(new,before)
                self.assertEqual(bundle['features'],result.feature_names)
                self.assertNotIn('predictions',bundle);self.assertNotIn('figures',bundle)
    def test_numeric_labels_preserved(self):
        self.data['outcome']=[3,7]*25
        result=self.train();trainer.save_model(result,self.path)
        out=trainer.predict_new_data(trainer.load_model(self.path),self.data.iloc[:4])
        self.assertTrue(set(out.Prediction)<= {3,7})
    def test_missing_columns_named(self):
        result=self.train();trainer.save_model(result,self.path)
        with self.assertRaisesRegex(ValueError,'age、group'):trainer.predict_new_data(trainer.load_model(self.path),pd.DataFrame({'other':[1]}))
    def test_numeric_strings_and_invalid_types(self):
        result=self.train('回归');trainer.save_model(result,self.path);bundle=trainer.load_model(self.path)
        out=trainer.predict_new_data(bundle,pd.DataFrame({'age':['10',None,'20']}));self.assertEqual(len(out),3)
        for values in (['wrong'],[True]):
            with self.assertRaisesRegex(ValueError,'age.*数值'):trainer.predict_new_data(bundle,pd.DataFrame({'age':values}))
    def test_unknown_category_and_missing_imputation(self):
        result=self.train();trainer.save_model(result,self.path)
        out=trainer.predict_new_data(trainer.load_model(self.path),pd.DataFrame({'age':[None,10],'group':['new',None]}))
        self.assertEqual(len(out),2);self.assertFalse(out.Prediction.isna().any())
    def test_numeric_categories_follow_training_type(self):
        self.data['group']=['1','2']*25
        result=self.train();trainer.save_model(result,self.path)
        bundle=trainer.load_model(self.path)
        new=pd.DataFrame({'age':[1,2],'group':[1,2]})
        out=trainer.predict_new_data(bundle,new)
        expected=result.model.predict(trainer._clean_features(new.assign(group=['1','2'])))
        self.assertEqual(out.Prediction.tolist(),[result.class_labels[int(v)] for v in expected])
    def test_corrupt_wrong_format_and_metadata(self):
        for content in (b'not a pickle',b''):
            self.path.write_bytes(content)
            with self.assertRaisesRegex(ValueError,trainer.MODEL_FILE_ERROR):trainer.load_model(self.path)
        joblib.dump({'anything':1},self.path)
        with self.assertRaisesRegex(ValueError,trainer.MODEL_FILE_ERROR):trainer.load_model(self.path)
        trainer.save_model(self.train(),self.path);bundle=trainer.load_model(self.path);bundle['features'].reverse();joblib.dump(bundle,self.path)
        with self.assertRaisesRegex(ValueError,trainer.MODEL_FILE_ERROR):trainer.load_model(self.path)
    def test_empty_duplicate_and_collision(self):
        trainer.save_model(self.train(),self.path);bundle=trainer.load_model(self.path)
        for frame,pattern in ((pd.DataFrame(),'为空'),(pd.DataFrame([[1,2]],columns=['age','age']),'重复'),(self.data.assign(Prediction='original'),'已存在 Prediction')):
            before=frame.copy(deep=True)
            with self.assertRaisesRegex(ValueError,pattern):trainer.predict_new_data(bundle,frame)
            assert_frame_equal(frame,before)
    def test_atomic_save_failure_keeps_old_file(self):
        result=self.train();self.path.write_bytes(b'old file')
        def fail(*args,**kwargs):raise OSError('disk full')
        with patch.object(trainer.joblib,'dump',side_effect=fail),self.assertRaises(OSError):trainer.save_model(result,self.path)
        self.assertEqual(self.path.read_bytes(),b'old file');self.assertEqual(list(Path(self.tmp.name).iterdir()),[self.path])
    def test_reject_cluster_comparison_and_suffix(self):
        cluster=trainer.train_clustering(self.data,['age'],2)
        with self.assertRaisesRegex(ValueError,'单模型'):trainer.save_model(cluster,self.path)
        comparison=trainer.train_models(self.data,'value',['age'],['线性回归','随机森林回归'],'回归')
        with self.assertRaisesRegex(ValueError,'单模型'):trainer.save_model(comparison,self.path)
        with self.assertRaisesRegex(ValueError,'pkl'):trainer.save_model(self.train(),self.path.with_suffix('.txt'))

class OfflineUITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.directory=Path(self.tmp.name)
        self.pref=patch('src.ui.ui_theme.preference_path',return_value=self.directory/'preferences.json');self.pref.start()
        self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
        self.root.state('normal');self.root.geometry('1440x900');self.root.update()
        self.panel=self.app.model_panel;self.data=sample();self.path=self.directory/'model.pkl';self.csv=self.directory/'new.csv'
        self.new=self.data.iloc[:6][['group','age']];self.new.to_csv(self.csv,index=False)
        self.result=trainer.train_classification(self.data,'outcome',['age','group'])
        trainer.save_model(self.result,self.path)
    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy:self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()
    def tearDown(self):
        self.wait();self.app.close();gc.collect();self.pref.stop();self.tmp.cleanup();self.assertFalse(self.errors,self.errors)
    def predict(self,accept=True,trust=True):
        with patch('src.ui.model_gui.filedialog.askopenfilename',side_effect=[str(self.path),str(self.csv)]),patch('src.ui.model_gui.messagebox.askyesno',side_effect=[trust,accept]):
            self.panel.load_model_button.invoke()
            if trust:
                self.assertTrue(self.app.busy);self.assertIn('Loading',self.app.status_var.get());self.assertEqual(str(self.panel.load_model_button['state']),'disabled');self.wait()
    def test_empty_workbench_can_load_and_predict(self):
        self.assertIsNone(self.app.session.current);self.assertEqual(str(self.panel.load_model_button['state']),'normal')
        self.predict();self.assertIn('Prediction',self.app.session.current);self.assertEqual(len(self.app.session.current),6)
        self.assertIn('预测成功',self.app.status_var.get());self.assertIsNone(self.panel.result)
    def test_cancel_keeps_existing_state(self):
        self.app._loaded(self.data,'original');self.panel._show_result(self.result)
        before=self.app.session.current.copy(deep=True);self.predict(accept=False)
        assert_frame_equal(before,self.app.session.current);self.assertIs(self.panel.result,self.result)
    def test_trust_cancel_does_not_load(self):
        with patch('src.ui.model_gui.filedialog.askopenfilename',return_value=str(self.path)) as dialog,patch('src.ui.model_gui.messagebox.askyesno',return_value=False):
            self.panel.load_model_button.invoke();dialog.assert_called_once();self.assertFalse(self.app.busy)
    def test_save_button_and_async_save(self):
        self.assertEqual(str(self.panel.save_model_button['state']),'disabled')
        self.app._loaded(self.data,'training');self.panel._show_result(self.result)
        self.assertEqual(str(self.panel.save_model_button['state']),'normal')
        with patch('src.ui.model_gui.filedialog.asksaveasfilename',return_value=str(self.directory/'saved.pkl')),patch('src.ui.model_gui.messagebox.showinfo'):
            self.panel.save_model_button.invoke();self.assertTrue(self.app.busy);self.wait()
        self.assertTrue((self.directory/'saved.pkl').exists())
    def test_missing_feature_error_recovers(self):
        self.app._loaded(self.data,'original');before=self.app.session.current.copy(deep=True)
        pd.DataFrame({'wrong':[1]}).to_csv(self.csv,index=False)
        with patch('src.ui.main_gui.messagebox.showerror') as error:self.predict();self.assertIn('age、group',str(error.call_args))
        assert_frame_equal(before,self.app.session.current);self.assertEqual(str(self.panel.load_model_button['state']),'normal')
    def test_large_prediction_keeps_preview_cap(self):
        pd.concat([self.new]*1001,ignore_index=True).to_csv(self.csv,index=False)
        self.predict()
        self.assertEqual(len(self.app.session.current),6006)
        self.app.preview_range_var.set('全部');self.root.update()
        self.assertLessEqual(len(self.app.data_tree.get_children()),1000)
    def test_corrupt_error_and_file_cancel(self):
        self.path.write_bytes(b'bad')
        with patch('src.ui.main_gui.messagebox.showerror') as error:self.predict();self.assertIn(trainer.MODEL_FILE_ERROR,str(error.call_args))
        with patch('src.ui.model_gui.filedialog.askopenfilename',return_value=''):
            self.panel.load_model_button.invoke();self.assertFalse(self.app.busy)

if __name__=='__main__':unittest.main()
