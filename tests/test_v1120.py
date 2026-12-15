"""Business computations, report inclusion boundaries, and actual asynchronous Tk workflows."""
from pathlib import Path
import gc
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal
from PIL import Image
from docx import Document

from src.core.business_analysis import calculate_rfm, resample_time_series
from src.core.data_session import DataSession
from src.core.file_converter import export_data
from src.core.report_exporter import ReportChart, ReportExporter
from src.paths import PROJECT_ROOT
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


def transactions():
    return pd.DataFrame({'customer':['A','A','B','B','C','D'],
                         'date':['2026-01-01','2026-01-10','2026-01-03','2026-01-15','bad','2026-02-01'],
                         'amount':[100.,200.,300.,50.,999.,400.]},index=[3]*6)


class BusinessCoreTests(unittest.TestCase):
    def test_rfm_exact_totals_reference_and_input_unchanged(self):
        frame=transactions();before=frame.copy(deep=True)
        result=calculate_rfm(frame,'customer','date','amount',reference_date='2026-01-20')
        detail=result.detail.set_index('customer')
        self.assertEqual(detail.loc['A',['R','F','M']].tolist(),[10,2,300.])
        self.assertEqual(detail.loc['B',['R','F','M']].tolist(),[5,2,350.])
        self.assertEqual(result.invalid_dates,1)
        self.assertEqual(result.summary['客户数'].sum(),2)
        self.assertAlmostEqual(result.summary['占比'].sum(),1.)
        for c in ('R_score','F_score','M_score'):self.assertTrue(detail[c].between(1,5).all())
        self.assertGreaterEqual(detail.loc['B','R_score'],detail.loc['A','R_score'])
        assert_frame_equal(frame,before);result.figure.clear()

    def test_rf_without_amount_ties_and_default_max_date(self):
        result=calculate_rfm(transactions().drop(columns='amount'),'customer','date')
        self.assertFalse(result.used_amount);self.assertNotIn('M',result.detail)
        self.assertIn('RF_score',result.detail);self.assertNotIn('M_score',result.detail)
        self.assertEqual(result.reference_date,pd.Timestamp('2026-02-01'))
        self.assertTrue(result.detail['RF_score'].between(2,10).all());result.figure.clear()

    def test_single_customer_equal_scores(self):
        frame=pd.DataFrame({'id':['x']*3,'date':['2026-01-01']*3,'amount':[1]*3})
        result=calculate_rfm(frame,'id','date','amount')
        self.assertEqual(result.detail.iloc[0]['RFM_score'],9)
        self.assertEqual(result.detail.iloc[0]['F'],3);result.figure.clear()

    def test_dates_chinese_compact_datetime_and_missing_ids(self):
        frame=pd.DataFrame({'id':['a','b','c',' ',None],
                            'date':['2026年1月2日',20260103,pd.Timestamp('2026-01-04'),'2026-01-04','2026-01-04']})
        result=calculate_rfm(frame,'id','date')
        self.assertEqual(result.detail.set_index('id')['R'].to_dict(),{'a':2,'b':1,'c':0})
        self.assertTrue(any('客户标识' in n for n in result.notes));result.figure.clear()

    def test_friendly_rfm_errors(self):
        for args,pattern in [((transactions(),'missing','date'),'缺少客户'),
                             ((transactions(),'customer','amount'),'日期'),
                             ((transactions(),'customer','date',None,'bad'),'基准日期'),
                             ((transactions(),'customer','date',None,'2000-01-01'),'没有有效交易')]:
            with self.subTest(args=args[1:]),self.assertRaisesRegex(ValueError,pattern):calculate_rfm(*args)
        frame=transactions();frame['amount']=frame.amount.astype(object);frame.loc[frame.customer=='A','amount']='invalid'
        with self.assertRaisesRegex(ValueError,'金额.*数值'):calculate_rfm(frame,'customer','date','amount')

    def test_resample_sum_mean_count_and_moving_average(self):
        frame=transactions();before=frame.copy(deep=True)
        for agg,expected in [('求和',[650.,400.]),('均值',[162.5,400.]),('计数',[4,1]),('最大值',[300.,400.]),('最小值',[50.,400.])]:
            result=resample_time_series(frame,'date','amount','月',agg,2)
            self.assertEqual(result.table['数值'].tolist(),expected)
            self.assertEqual(result.table['移动平均'].iloc[-1],sum(expected)/2)
            self.assertEqual(result.invalid_dates,1);result.figure.clear()
        assert_frame_equal(frame,before)

    def test_resample_all_frequencies_and_record_count(self):
        for frequency in ('日','周','月','季度','年'):
            result=resample_time_series(transactions(),'date',frequency=frequency)
            self.assertEqual(result.table['数值'].sum(),5)
            self.assertEqual(result.aggregation,'计数');result.figure.clear()

    def test_resample_invalid_values_and_validation(self):
        frame=transactions();frame['amount']=frame.amount.astype(object);frame.iloc[0,2]='bad'
        result=resample_time_series(frame,'date','amount')
        self.assertTrue(any('非数值' in n for n in result.notes));result.figure.clear()
        for kwargs in ({'frequency':'bad'},{'moving_average':1},{'moving_average':'bad'},{'moving_average':10001}):
            with self.assertRaises(ValueError):resample_time_series(frame,'date','amount',**kwargs)


class ReportSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.tmp.name)
        self.session=DataSession();self.session.load(transactions(),'transactions.csv')
        self.image=self.folder/'chart.png';Image.new('RGB',(240,120),'#0f62fe').save(self.image)

    def tearDown(self):self.tmp.cleanup()

    def contents(self,exporter,name):
        doc=Document(exporter.export(self.folder/(name+'.docx')))
        text='\n'.join(p.text for p in doc.paragraphs)+'\n'+'\n'.join(c.text for t in doc.tables for r in t.rows for c in r.cells)
        return doc,text,exporter.export(self.folder/(name+'.md')).read_text(encoding='utf-8')

    def test_business_only_exports_correct_image_and_excludes_other_sections(self):
        result=calculate_rfm(transactions(),'customer','date','amount')
        exporter=ReportExporter(self.session,sections={'business'},content_selection={'business:0:table','business:0:figure'},
                                business_results=[{'title':'RFM 客户分层','summary':'隐藏摘要','table':result.summary,'detail':result.detail}],
                                chart_paths=[ReportChart('选中业务图',self.image,'business:0:figure','business'),
                                             ReportChart('排除图',self.image,'chart:current','charts')])
        doc,text,md=self.contents(exporter,'business')
        for content in (text,md):
            self.assertIn('客户数',content);self.assertNotIn('隐藏摘要',content);self.assertNotIn('客户明细',content)
            self.assertNotIn('数据概览',content);self.assertNotIn('排除图',content);self.assertIn('选中业务图',content)
        self.assertEqual(len(doc.inline_shapes),1);self.assertEqual(len(list(self.folder.glob('business_assets_*/*.png'))),1)
        result.figure.clear()

    def test_model_and_advanced_figures_and_explicit_empty_selection(self):
        exporter=ReportExporter(self.session,sections={'model','advanced'},model_metrics={'准确率':.9},
                                chart_paths=[ReportChart('模型解释图',self.image,None,'model'),ReportChart('异常图',self.image,None,'advanced')])
        doc,text,md=self.contents(exporter,'models')
        self.assertEqual(len(doc.inline_shapes),2)
        for content in (text,md):self.assertIn('模型解释图',content);self.assertIn('异常图',content)
        empty=ReportExporter(self.session,sections={'charts','business'},content_selection=set(),
                             business_results=[{'title':'被取消的业务','summary':'秘密摘要'}],
                             chart_paths=[ReportChart('被取消的图',self.image,'chart:current')])
        doc,text,md=self.contents(empty,'empty')
        self.assertFalse(doc.inline_shapes)
        for content in (text,md):self.assertNotIn('秘密摘要',content);self.assertNotIn('被取消的图',content)

    def test_templates_apply_different_table_limits(self):
        rows=pd.DataFrame({'id':range(110)})
        for template,limit in [('精简版',20),('标准版',100),('详细版',110)]:
            exporter=ReportExporter(self.session,template=template,sections={'business'},business_results=[{'table':rows}])
            doc,text,md=self.contents(exporter,template)
            self.assertEqual(len(doc.tables[0].rows),limit+1)
            self.assertIn(template,md)


class BusinessGuiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿');self.folder=Path(self.tmp.name)
        self.prefs=patch('src.ui.ui_theme.preference_path',return_value=self.folder/'preferences.json');self.prefs.start()
        self.root=tk.Tk();self.errors=[];self.root.report_callback_exception=lambda *e:self.errors.append(str(e))
        self.app=DataOmniApp(self.root,ui_scale=1);self.app._loaded(transactions(),'transactions.csv');self.root.update()
        self.panel=self.app.advanced_panel

    def tearDown(self):
        self.app.close(force=True);gc.collect();self.prefs.stop();self.tmp.cleanup();self.assertFalse(self.errors)

    def wait(self):
        deadline=time.monotonic()+30
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def run_business(self):
        p=self.panel;p.rfm_customer_var.set('customer');p.rfm_date_var.set('date');p.rfm_amount_var.set('amount')
        p.rfm_button.invoke();self.wait()
        p.ts_date_var.set('date');p.ts_value_var.set('amount');p.ts_ma_var.set('2');p.ts_button.invoke();self.wait()

    def test_async_business_results_export_and_invalidation(self):
        original=self.app.session.current;self.run_business();p=self.panel
        self.assertIs(self.app.session.current,original)
        self.assertTrue(p.rfm_summary_tree.get_children());self.assertTrue(p.ts_tree.get_children())
        for table in (p.rfm_result.detail,p.ts_result.table):
            for ext in ('csv','xlsx'):
                path=export_data(table,self.folder/('table.'+ext));self.assertTrue(path.is_file())
        self.assertEqual(len(p.report_items()),2)
        self.app._loaded(transactions(),'reimport.csv');self.wait()
        self.assertIsNone(p.rfm_result);self.assertIsNone(p.ts_result);self.assertFalse(p.report_items())
        self.assertTrue(p.ts_save_button.instate(['disabled']))

    def test_report_preview_live_selection_reopen_and_recovery(self):
        self.run_business();app=self.app;app.open_report_config()
        self.assertIn('RFM',app.report_preview.get('1.0','end'))
        app.report_template_var.set('精简版')
        for flag in app.report_content_vars.values():flag.set(False)
        self.assertNotIn('RFM 客户分层：汇总表',app.report_preview.get('1.0','end'))
        app.report_apply_button.invoke()
        self.assertEqual(app.report_content_selection,set())
        self.assertEqual(app.recovery_config()['report_content_selection'],[])
        app.open_report_config();self.assertTrue(all(not flag.get() for flag in app.report_content_vars.values()))
        self.assertIn('20 行',app.report_preview.get('1.0','end'));app.report_config_window.destroy()

    def test_four_theme_business_charts_and_dialog(self):
        self.run_business();app=self.app
        app.tabs.select(app.advanced_tab);self.panel.pages.select(self.panel.rfm_tab)
        for theme in THEMES:
            app.set_theme(theme);app.open_report_config();self.root.update()
            from matplotlib.colors import to_hex
            self.assertEqual(to_hex(self.panel.rfm_result.figure.get_facecolor()),app.colors['canvas'])
            self.assertEqual(app.report_preview.cget('background'),app.colors['canvas'])
            app.report_config_window.destroy()


if __name__=='__main__':unittest.main(verbosity=2)
