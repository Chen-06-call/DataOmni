"""七类型跨类组合、分布样本、稳定抖动和双轴层级。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile,time,gc,itertools,tkinter as tk,unittest
from unittest.mock import patch
import numpy as np,pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core.chart_generator import generate_combo_chart,generate_subplot_chart,save_chart
from src.core.composite_charts import PANEL_TYPES
from src.ui.main_gui import DataOmniApp

def sample():
 return pd.DataFrame({'group':['A']*12+['B']*12+['C']*12,'y':np.tile(np.arange(12),3)+np.repeat([1,4,8],12),'z':np.arange(36)*.5+2,'number':range(36)})
def spec(kind,y='y'):return {'kind':kind,'x':'group','y':y,'aggregation':'mean'}
class MixedTests(unittest.TestCase):
 def test_all_49_pairs_same_and_dual_axes(self):
  df=sample();before=df.copy(deep=True)
  for first,second in itertools.product(PANEL_TYPES.values(),repeat=2):
   for dual in (False,True):
    with self.subTest(first=first,second=second,dual=dual):
     fig=generate_combo_chart(df,spec(first),spec(second,'z'),dual_y=dual)
     FigureCanvasAgg(fig).draw();self.assertEqual(len(fig.axes),2 if dual else 1);fig.clear()
  assert_frame_equal(df,before)
 def test_distribution_scatter_uses_all_records_and_jitter(self):
  df=sample()
  for kind in ('box','violin'):
   for reverse in (False,True):
    for dual in (False,True):
     first,second=(spec('scatter'),spec(kind)) if reverse else (spec(kind),spec('scatter'))
     fig=generate_combo_chart(df,first,second,dual_y=dual)
     for key in ('primary','secondary'):self.assertEqual(len(fig.dataomni_composite[key]),36)
     axis=fig.axes[0] if reverse else fig.axes[-1];dots=next(c for c in axis.collections if c.get_zorder()==3)
     offsets=np.asarray(dots.get_offsets());self.assertEqual(len(offsets),36)
     np.testing.assert_allclose(offsets[:,1],df.y)
     for i in range(3):self.assertGreater(np.ptp(offsets[i*12:(i+1)*12,0]),.1)
     if dual:
      other=fig.axes[-1] if reverse else fig.axes[0];self.assertGreater(axis.get_zorder(),other.get_zorder())
     self.assertIn('抖动',fig._supxlabel.get_text());fig.clear()
 def test_jitter_repeatable_preserves_random_state(self):
  df=sample();np.random.seed(3);state=np.random.get_state()
  a=generate_combo_chart(df,spec('box'),spec('scatter'),dual_y=False)
  after=np.random.get_state();np.testing.assert_array_equal(state[1],after[1])
  b=generate_combo_chart(df,spec('box'),spec('scatter'),dual_y=False)
  da=next(c for c in a.axes[0].collections if c.get_zorder()==3);db=next(c for c in b.axes[0].collections if c.get_zorder()==3)
  np.testing.assert_allclose(da.get_offsets(),db.get_offsets());a.clear();b.clear()
 def test_distribution_alpha_zorder_and_legend(self):
  for kind in ('box','violin'):
   fig=generate_combo_chart(sample(),spec(kind),spec('scatter'),dual_y=False)
   backgrounds=[p for p in fig.axes[0].patches if p.get_visible()]+[c for c in fig.axes[0].collections if c.get_zorder()==1]
   self.assertTrue(backgrounds);self.assertTrue(all(p.get_alpha()==.6 and p.get_zorder()==1 for p in backgrounds))
   self.assertEqual(len(fig.legends[0].get_texts()),2);fig.clear()
 def test_grouped_and_sparse_violin(self):
  df=sample();df['hue']=['one','two']*18
  for kind in ('box','violin'):
   a=spec(kind);a['hue']='hue';fig=generate_combo_chart(df,a,spec('scatter'));FigureCanvasAgg(fig).draw();fig.clear()
  sparse=pd.DataFrame({'group':['a','b'],'y':[1.,2.],'z':[2.,3.]})
  fig=generate_combo_chart(sparse,spec('violin'),spec('scatter'));self.assertTrue(fig.axes[0].collections);fig.clear()
 def test_distribution_rejects_numeric_x_and_missing_y(self):
  for kind in ('box','violin'):
   with self.assertRaisesRegex(ValueError,'分类字段'):generate_combo_chart(sample(),{**spec(kind),'x':'number'},{**spec('scatter'),'x':'number'})
   with self.assertRaisesRegex(ValueError,'Y 数值'):generate_combo_chart(sample(),{**spec(kind),'y':None},spec('scatter'))
 def test_horizontal_axis_alignment_and_reference(self):
  fig=generate_combo_chart(sample(),spec('barh'),spec('box'),mean_line=True)
  self.assertTrue(fig.dataomni_composite['horizontal']);self.assertTrue(fig.axes[0].get_shared_y_axes().joined(*fig.axes))
  self.assertFalse(fig.axes[0].get_shared_x_axes().joined(*fig.axes));self.assertIn('下/上',fig._supxlabel.get_text());fig.clear()
 def test_area_exports_and_distributions_in_subplots(self):
  with tempfile.TemporaryDirectory() as temp:
   for kind in ('area','box','violin','barh'):
    fig=generate_combo_chart(sample(),spec(kind),spec('scatter'))
    for ext in ('png','jpg','svg'):save_chart(fig,Path(temp)/f'{kind}.{ext}');self.assertGreater((Path(temp)/f'{kind}.{ext}').stat().st_size,1000)
    fig.clear()
   fig=generate_subplot_chart(sample(),spec('box'),spec('violin'),share_x=True);FigureCanvasAgg(fig).draw();self.assertEqual(len(fig.axes),2);fig.clear()

class MixedUITests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.pref=patch('src.ui.ui_theme.preference_path',return_value=Path(self.tmp.name)/'preferences.json');self.pref.start()
  self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=1);self.root.state('normal');self.root.geometry('1440x900');self.root.update()
  self.app._loaded(sample(),'sample');self.app.kind_var.set('组合叠加图');self.app.open_composite();self.d=self.app.composite_dialog;self.errors=[]
  self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
 def wait(self):
  deadline=time.monotonic()+45
  while self.app.busy:self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
  self.root.update()
 def tearDown(self):
  self.wait();self.app.close();gc.collect();self.pref.stop();self.tmp.cleanup();self.assertFalse(self.errors,self.errors)
 def test_complete_list_and_dynamic_fields(self):
  for panel in (self.d.left,self.d.right):
   self.assertEqual(tuple(panel.kind_combo['values']),tuple(PANEL_TYPES))
   panel.kind.set('箱线图');x=next(w for w,r in panel.pickers if r=='x');self.assertIn('number',x.reasons);self.assertEqual(panel.x.get(),'group');self.assertEqual(panel.aggregation.get(),'不聚合');self.assertEqual(str(panel.aggregation_combo['state']),'disabled')
   panel.kind.set('面积图');self.assertEqual(str(panel.aggregation_combo['state']),'readonly');self.assertFalse(x.reasons)
 def test_real_async_box_scatter_and_four_themes(self):
  self.d.left.kind.set('箱线图');self.d.left.y.set('y');self.d.right.kind.set('散点图');self.d.right.x.set('group');self.d.right.y.set('y');self.d.dual_y.set(False)
  self.d.generate_button.invoke();self.assertTrue(self.app.busy);self.wait();self.assertTrue(self.app.figure.dataomni_composite['jitter'])
  for theme in ('ibm_light','ibm_dark','warm_light','warm_dark'):self.app.set_theme(theme);self.root.update()
 def test_bar_line_dual_axes_still_works(self):
  self.d.left.kind.set('柱状图');self.d.left.x.set('group');self.d.left.y.set('y');self.d.right.x.set('group');self.d.right.y.set('z');self.d.dual_y.set(True)
  self.d.generate_button.invoke();self.wait();self.assertEqual(len(self.app.figure.axes),2);self.assertFalse(self.app.figure.dataomni_composite['jitter'])
if __name__=='__main__':unittest.main()
