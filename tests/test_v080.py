"""分层主题、缺失清洗事务、旧配置迁移及一次启动通知验证；全部离线。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core.data_cleaner import recommend_missing, apply_missing_recommendations
from src.core.chart_generator import generate_missing_matrix, save_chart
from src.core.updater import UpdateInfo, UpdateMonitor
from src.ui.ui_theme import load_preferences, save_preferences, save_theme, THEMES
from src.ui.main_gui import DataOmniApp
from src.version import DOWNLOAD_URL


def sample():
    return pd.DataFrame({"年龄": [20.,30.,40.,50.,np.nan,30.,40.,50.,60.,np.nan],
                         "收入": [1.,1.,1.,1.,1.,1.,1.,1.,100.,np.nan],
                         "渠道": ["门店","门店",None,"网络","门店","网络","网络","门店",None,"门店"],
                         "高缺失": [1.,2.,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan]})


class MissingTests(unittest.TestCase):
    def test_rule_threshold_skew_and_mode_and_no_mutation(self):
        data=sample();before=data.copy();plan=recommend_missing(data).set_index("字段")
        self.assertEqual(plan.loc["年龄","策略"],"mean")
        self.assertEqual(plan.loc["收入","策略"],"median")
        self.assertEqual(plan.loc["渠道","填充值"],"门店")
        self.assertEqual(plan.loc["高缺失","策略"],"drop_column")
        data["边界"]=[1.,2.,3.,4.]+[np.nan]*6
        self.assertNotEqual(recommend_missing(data).set_index("字段").loc["边界","策略"],"drop_column")
        assert_frame_equal(sample(),before)

    def test_apply_nullable_and_category_keeps_row_order(self):
        data=sample();data.index=["same"]*len(data)
        data["整数"]=pd.array([1,2,3,4,None,5,6,7,8,9],dtype="Int64")
        data["渠道"]=pd.Categorical(data["渠道"])
        before=data.copy();result=apply_missing_recommendations(data)
        self.assertNotIn("高缺失",result)
        self.assertEqual(result.isna().sum().sum(),0)
        self.assertEqual(result.index.tolist(),data.index.tolist())
        assert_frame_equal(data,before)

    def test_constant_short_inf_date_and_no_missing(self):
        data=pd.DataFrame({"常量":[1.,1.,np.nan,1.],"短样本":[1.,2.,np.nan,np.nan],
                           "无穷":[1.,np.inf,np.nan,3.],"日期":pd.to_datetime(["2020-01-01",None,"2020-01-02","2020-01-03"]),
                           "完整":[1,2,3,4]})
        plan=recommend_missing(data).set_index("字段")
        self.assertEqual(plan.loc["常量","填充值"],1)
        self.assertEqual(plan.loc["短样本","策略"],"median")
        self.assertEqual(plan.loc["无穷","策略"],"manual")
        self.assertEqual(plan.loc["日期","策略"],"manual")
        self.assertEqual(plan.loc["完整","策略"],"none")
        result=apply_missing_recommendations(data)
        self.assertTrue(pd.isna(result.loc[2,"无穷"]))

    def test_invalid_and_all_dropped_transaction(self):
        for data in (pd.DataFrame(),pd.DataFrame([[1,2]],columns=["a","a"]),None):
            with self.assertRaises(ValueError):recommend_missing(data)
        data=pd.DataFrame({"all":[np.nan]*4});before=data.copy()
        self.assertEqual(recommend_missing(data).iloc[0]["策略"],"drop_column")
        with self.assertRaises(ValueError):apply_missing_recommendations(data)
        assert_frame_equal(data,before)

    def test_matrix_formats_and_deterministic_limit(self):
        data=pd.concat([sample()]*250,ignore_index=True)
        fig=generate_missing_matrix(data);FigureCanvasAgg(fig).draw()
        self.assertEqual(fig.dataomni_missing_mask.shape,(2000,4))
        self.assertTrue(fig.dataomni_missing_mask.any())
        self.assertEqual(fig.axes[0].images[0].get_array().shape,(2000,4,3))
        with tempfile.TemporaryDirectory() as directory:
            for ext in ("png","jpg","svg"):
                path=save_chart(fig,Path(directory)/("missing."+ext));self.assertGreater(path.stat().st_size,1000)
        self.assertEqual(len(recommend_missing(data)),4)

    def test_single_row_and_no_missing_matrix(self):
        for data in (pd.DataFrame({"one":[None]}),pd.DataFrame({"x":[1,2,3]})):
            fig=generate_missing_matrix(data);FigureCanvasAgg(fig).draw()
            self.assertEqual(len(fig.axes[0].get_yticks()),1 if len(data)==1 else 2)


class PreferencesTests(unittest.TestCase):
    def test_defaults_old_bad_and_unknown_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"prefs.json"
            for payload in (None,"bad","[]",'{"theme":[]}', '{"theme":{}}', '{"theme":"ibm_dark"}', '{"auto_check_updates":"false","notify_updates":null}'):
                if payload is not None:path.write_text(payload,encoding="utf-8")
                prefs=load_preferences(path)
                self.assertTrue(prefs["auto_check_updates"]);self.assertTrue(prefs["notify_updates"])
            path.write_text('{"future":42}',encoding="utf-8")
            save_preferences("warm_dark",auto_check_updates=False,notify_updates=False,path=path)
            save_theme("ibm_dark",path)
            prefs=load_preferences(path)
            self.assertFalse(prefs["auto_check_updates"]);self.assertFalse(prefs["notify_updates"])
            self.assertEqual(json.loads(path.read_text())["future"],42)

    def test_invalid_save_does_not_change_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"prefs.json";save_theme("ibm_light",path);before=path.read_bytes()
            with self.assertRaises(ValueError):save_preferences("ibm_light",notify_updates="false",path=path)
            self.assertEqual(path.read_bytes(),before)

    def test_distinct_surface_levels_four_themes(self):
        for c in THEMES.values():
            self.assertEqual(len({c[k] for k in ["workspace","canvas","toolbar","status","table_header"]}),5)
            self.assertNotEqual(c["panel_border"],c["workspace"])


class V080GuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/"preferences.json"
        self.pref=patch("src.ui.ui_theme.preference_path",return_value=self.path);self.pref.start()
        self.root=tk.Tk();self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(str(args))
        self.app=DataOmniApp(self.root,ui_scale=1);self.root.update()

    def tearDown(self):
        self.app.close();self.pref.stop();self.temp.cleanup();self.assertFalse(self.errors,self.errors)

    def wait(self,predicate=None,seconds=10):
        predicate=predicate or (lambda:not self.app.busy)
        deadline=time.monotonic()+seconds
        while not predicate():
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),deadline)
        self.root.update()

    def test_diagnose_adopt_one_undo_and_logs(self):
        data=sample();self.app._loaded(data,"demo")
        panel=self.app.missing_panel;self.app.diagnose_button.invoke();self.wait()
        assert_frame_equal(data,self.app.session.current)
        self.assertEqual(len(panel.tree.get_children()),4)
        self.assertFalse(panel.apply_button.instate(["disabled"]))
        panel.apply_button.invoke();self.wait()
        self.assertEqual(len(self.app.session.operation_records),1)
        self.assertEqual(self.app.session.current.isna().sum().sum(),0)
        self.assertNotIn("高缺失",self.app.session.current)
        self.app.undo();assert_frame_equal(self.app.session.current,data)
        self.assertIsNone(panel.figure);self.assertTrue(panel.apply_button.instate(["disabled"]))

    def test_diagnose_empty_and_worker_failure_preserve(self):
        with self.assertRaises(ValueError):self.app.missing_panel.diagnose()
        data=sample();self.app._loaded(data,"demo");panel=self.app.missing_panel
        with patch("src.ui.missing_gui.generate_missing_matrix",side_effect=ValueError("test")),patch.object(self.app,"error") as error:
            panel.diagnose();self.wait();error.assert_called_once()
        assert_frame_equal(self.app.session.current,data);self.assertFalse(self.app.busy)

    def test_adopt_failure_all_columns_preserves_diagnostic_and_undo(self):
        self.app._loaded(pd.DataFrame({"all":[None]*4}),"all");panel=self.app.missing_panel
        panel.diagnose();self.wait();fig=panel.figure
        with patch.object(self.app,"error") as error:
            panel.adopt();self.wait();error.assert_called_once()
        self.assertIs(panel.figure,fig);self.assertIsNone(self.app.session.previous)

    def test_save_theme_diagnostic_and_state_retained(self):
        self.app._loaded(sample(),"demo");panel=self.app.missing_panel;panel.diagnose();self.wait()
        fig,frame=panel.figure,self.app.session.current
        for key in THEMES:
            self.app.set_theme(key);self.root.update()
            self.assertEqual(ttk.Style().lookup("Toolbar.TFrame","background"),THEMES[key]["toolbar"])
            self.assertEqual(ttk.Style().lookup("Treeview.Heading","background"),THEMES[key]["table_header"])
        self.app.open_settings();self.app.settings_frame.back()
        self.assertIs(panel.figure,fig);self.assertIs(self.app.session.current,frame)
        path=Path(self.temp.name)/"diagnosis.svg"
        with patch("src.ui.missing_gui.filedialog.asksaveasfilename",return_value=str(path)):
            panel.save();self.wait()
        self.assertTrue(path.exists())

    def test_preferences_save_cancel_and_fresh_read(self):
        page=self.app.settings_frame;self.app.open_settings()
        page.auto_check.set(False);page.notify_updates.set(False);page.cancel()
        self.assertTrue(self.app.preferences["auto_check_updates"]);self.assertFalse(self.path.exists())
        self.app.open_settings();self.assertTrue(page.auto_check.get())
        page.auto_check.set(False);page.notify_updates.set(False);page.save()
        prefs=load_preferences(self.path);self.assertFalse(prefs["auto_check_updates"]);self.assertFalse(prefs["notify_updates"])

    def test_start_disabled_manual_still_available(self):
        self.app.preferences["auto_check_updates"]=False
        self.app.start_update_check();self.assertIsNone(self.app.update_monitor)
        from src.core.updater import UpdateCheckResult
        with patch("src.core.updater.check_update_status",return_value=UpdateCheckResult("latest")) as checker:
            page=self.app.settings_frame;page.check_updates();self.wait(lambda:not page.checking)
            checker.assert_called_once();self.assertIn("当前已是最新版本",page.update_message.get())

    def test_start_two_seconds_once_and_popup_only_new(self):
        info=UpdateInfo("0.9.0","测试新版",DOWNLOAD_URL,"2026-12-12");threads=[]
        def checker():threads.append(threading.get_ident());return info
        with patch("src.core.updater.check_for_update",side_effect=checker) as check,patch("webbrowser.open") as browser:
            start=time.monotonic();self.app.start_update_check();monitor=self.app.update_monitor
            self.app.start_update_check();monitor.start()
            self.root.update();check.assert_not_called()
            self.wait(lambda:self.app.update_notice is not None)
            self.assertGreaterEqual(time.monotonic()-start,1.95)
            monitor.start();self.root.update();check.assert_called_once()
            self.assertNotEqual(threads[0],threading.get_ident());browser.assert_not_called()

    def test_notification_off_keeps_badge_and_settings_no_popup(self):
        info=UpdateInfo("0.9.0","测试新版",DOWNLOAD_URL,"2026-12-12")
        self.app.preferences["notify_updates"]=False
        with patch("src.core.updater.check_for_update",return_value=info) as check:
            self.app.start_update_check();self.wait(lambda:self.app.available_update is not None)
            self.assertIsNone(self.app.update_notice);check.assert_called_once()
        self.assertIn("0.9.0",self.app.update_badge.cget("text"))
        self.assertEqual(self.app.settings_frame.active_update,info)

    def test_latest_error_and_close_silent(self):
        with patch("src.core.updater.check_for_update",return_value=None) as check:
            self.app.start_update_check();self.wait(lambda:check.call_count>0)
            self.wait(lambda:self.app.update_monitor.after_id is None)
            self.assertIsNone(self.app.update_notice)
        monitor=UpdateMonitor(self.root,lambda _:self.fail("closed delivery"),checker=lambda:None)
        monitor.start();monitor.close();self.assertIsNone(monitor.after_id)


if __name__=="__main__":unittest.main(verbosity=2)
