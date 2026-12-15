"""1.13 shell bindings, state preservation, cancellation, themes and DPI acceptance."""
from pathlib import Path
import gc,json,tempfile,threading,time,tkinter as tk,unittest
from unittest.mock import patch
from tkinter import ttk
import pandas as pd
from pandas.testing import assert_frame_equal
from src.paths import PROJECT_ROOT
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES,LAYOUTS,load_preferences


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=PROJECT_ROOT/'草稿')
        self.pref=Path(self.temp.name)/'preferences.json'
        self.patch=patch('src.ui.ui_theme.preference_path',return_value=self.pref);self.patch.start()
        self.root=tk.Tk();self.errors=[]
        self.message_patch=patch("src.ui.main_gui.messagebox.showerror",side_effect=lambda title,msg,**kw:self.errors.append(str(msg)));self.message_patch.start()
        self.root.report_callback_exception=lambda *e:self.errors.append(str(e))
        self.app=DataOmniApp(self.root,ui_scale=1)
        self.root.state('normal');self.root.geometry('1440x900');self.root.update()
    def tearDown(self):
        self.app.close(force=True);gc.collect();self.message_patch.stop();self.patch.stop();self.temp.cleanup();self.assertFalse(self.errors)
    def wait(self):
        end=time.monotonic()+60
        while self.app.busy or self.app._retired_jobs:
            self.root.update();time.sleep(.01);self.assertLess(time.monotonic(),end)
        self.root.update()
    def load(self):
        self.app._loaded(pd.DataFrame({'id':range(2400),'数值':[float(i) for i in range(2400)],'类别':['甲','乙']*1200}),'acceptance.csv');self.wait()
    def test_defaults_and_independent_three_layout_six_theme_matrix(self):
        self.assertEqual((self.app.layout_key,self.app.theme_key),('A','ibm_light'))
        self.load();source=self.app.session.current
        self.app.preview_range_var.set('全部');self.root.update();self.app.preview_navigation.turn(1);self.root.update()
        self.app.preview_navigation.hidden={'类别'};self.app.preview_navigation.decorate()
        self.app.preview_interactions.widths['id']=180
        self.app.search_var.set('2300');self.app.search_global();self.wait()
        positions=list(self.app._search_positions);page=self.app.preview_navigation.page
        self.app.chart_title_var.set('尚未提交的图表标题')
        for layout in LAYOUTS:
            for theme in THEMES:
                self.app.set_layout(layout);self.app.set_theme(theme);self.root.update()
                self.assertIs(self.app.session.current,source)
                self.assertEqual(self.app.preview_navigation.page,page)
                self.assertEqual(self.app.preview_navigation.hidden,{'类别'})
                self.assertEqual(self.app._search_positions,positions)
                self.assertEqual(self.app.preview_interactions.widths['id'],180)
                self.assertEqual(self.app.chart_title_var.get(),'尚未提交的图表标题')
                self.assertLessEqual(len(self.app.data_tree.get_children()),1000)
    def test_active_marker_not_only_color_and_rounded_skins(self):
        self.app.select_module('数据')
        self.assertIn('▸',self.app.module_buttons['数据']['text'])
        self.assertIn('Modern',str(ttk.Style(self.root).layout('TButton')))
        self.app.set_layout('B');self.app.toggle_navigation();self.root.update()
        self.assertIn('▸',self.app.rail_buttons['数据']['text'])
        combo=self.app.model_panel.task_combo
        for theme in ('warm_dark','ibm_light'):
            self.app.set_theme(theme)
            self.root.tk.call(combo.cget('postcommand'))
            popup=self.root.tk.call('ttk::combobox::PopdownWindow',str(combo))
            self.assertEqual(self.root.tk.call(str(popup)+'.f.l','cget','-background'),self.app.colors['surface'])
    def test_module_entry_inventory_and_direct_specialist_actions(self):
        commands=self.app._commands()
        self.assertEqual(set(commands),{'文件','数据','清洗','分析','可视化','建模','报告','设置','帮助'})
        for label in ('PCA','词云','交互看板','多子图拼图','组合图'):self.assertIn(label,dict(commands['可视化']))
        for label in ('缺失诊断','多值拆分','分箱','交叉特征','情感分析','清洗模板','抽样与导出'):self.assertIn(label,dict(commands['清洗']))
        self.assertIn('透视表',dict(commands['分析']))
        self.assertEqual(dict(commands['清洗'])['缺失诊断'],self.app.missing_panel.diagnose)
    def test_settings_preview_cancel_defaults_and_save_roundtrip(self):
        self.load();self.app.set_layout('B');self.app.set_theme('mist_blue');data=self.app.session.current
        self.app.open_settings();settings=self.app.settings_frame
        settings.selected.set('warm_dark');settings.selected_layout.set('C');settings.preview();self.root.update()
        self.assertEqual((self.app.layout_key,self.app.theme_key),('C','warm_dark'))
        settings.cancel();self.assertEqual((self.app.layout_key,self.app.theme_key),('B','mist_blue'))
        self.app.open_settings();settings.restore_defaults();self.assertEqual((self.app.layout_key,self.app.theme_key),('A','ibm_light'))
        settings.selected.set('iris_white');settings.selected_layout.set('C');settings.preview();settings.save()
        prefs=load_preferences(self.pref);self.assertEqual((prefs['theme'],prefs['layout']),('iris_white','C'))
        self.assertIs(self.app.session.current,data);self.assertEqual(self.app.preferences['layout'],'C')
    def test_layout_does_not_recreate_multiview_figures_or_pending_configs(self):
        self.load();app=self.app
        for kind in ('scatter','line','hist'):
            app.multi_views.add_spec(kind,{'x':'id','y':'数值' if kind!='hist' else None})
        app.multi_views.compose.set(True);app.multi_views.generate();self.wait()
        figures=[v.figure for v in app.multi_views.views];config=repr(app.multi_views.configs)
        for layout in ('C','B','A'):
            app.set_layout(layout);app.multi_views.show(1);self.root.update();app.multi_views.show(0);self.root.update()
            self.assertEqual([id(v.figure) for v in app.multi_views.views],[id(f) for f in figures]);self.assertEqual(repr(app.multi_views.configs),config)
            self.assertIs(app.figure,figures[0])
    def test_filter_page_sort_width_alignment_and_export_source_retained(self):
        self.load();app=self.app
        app.session.apply_filter([{'column':'id','operator':'>=','value':500}]);app.refresh();self.wait()
        app.preview_range_var.set('全部');self.root.update();app.preview_navigation.sort('数值');self.wait();app.preview_navigation.turn(1)
        app.alignment_var.set('全局靠右');app._alignment_changed();before=app.session.current.copy();page=app.preview_navigation.page
        for layout in LAYOUTS:app.set_layout(layout);self.root.update()
        assert_frame_equal(app.session.current,before);self.assertEqual(len(app.session.filter_base),2400)
        self.assertEqual(app.preview_navigation.page,page);self.assertEqual(str(app.data_tree.column('c0','anchor')),'e')
        self.assertEqual(app.preview_navigation.sort_column,'数值')
    def test_ctrl_f_returns_to_current_data_not_command_search(self):
        self.load();app=self.app;self.root.focus_force();app.select_module('建模');app._focus_search();self.root.update()
        self.assertEqual(app.tabs.select(),str(app.preview_tab));self.assertEqual(app.preview_tabs.select(),str(app.preview_data_tab))
        self.assertEqual(self.root.focus_get(),app.search_entry)
        self.assertTrue(self.root.bind('<Control-f>'))
    def test_cancel_reports_retiring_and_finished_without_committing(self):
        self.load();app=self.app;release=threading.Event();started=threading.Event();before=app.session.current
        def work():
            started.set();release.wait(5);app.session.commit(app.session.current.iloc[:1],'not applied');return 1
        callbacks=[];app.run_job('验证取消',work,callbacks.append);self.assertTrue(started.wait(2))
        self.root.update();self.assertTrue(app.task_loading.winfo_ismapped());self.assertFalse(app.tabs.winfo_ismapped())
        app.cancel_task();self.assertIn('取消中',app.status_var.get());self.assertIn('不可中断',app.status_var.get())
        release.set();self.wait();self.assertIn('已取消',app.status_var.get());self.assertIs(app.session.current,before);self.assertFalse(callbacks)
    def test_disabled_commands_explain_action_and_context_help(self):
        self.app.select_module('可视化');self.root.update()
        button,label,tip=next(item for item in self.app.shell_command_buttons if item[1]=='PCA')
        self.assertIn('disabled',button.state());self.app._command_reason(button)
        self.assertIn('请先导入',self.app.status_var.get())
        self.app.open_context_help();self.assertIn('可视化',self.app.help_frame.message.get())
    def test_table_density_bold_selection_and_bottom_pager(self):
        self.load();self.app.compact_table_var.set(True);self.app._table_density()
        self.assertEqual(ttk.Style(self.root).lookup('Treeview','rowheight'),24)
        row=self.app.data_tree.get_children()[0];self.app.data_tree.selection_set(row);self.root.update()
        self.assertIn('chosen',self.app.data_tree.item(row,'tags'))
        self.assertIs(self.app.preview_navigation.bar.master,self.app.preview_data_tab)
    def test_six_themes_dialogs_and_dpi_100_to_200_bounds(self):
        self.app.close(force=True)
        for scale in (1,1.25,1.5,2):
            self.root=tk.Tk();self.app=DataOmniApp(self.root,ui_scale=scale)
            self.root.report_callback_exception=lambda *e:self.errors.append(str(e))
            self.root.state('normal');self.root.geometry(f'{self.app.px(1280)}x{self.app.px(840)}');self.app.select_module('建模');self.root.update()
            for layout in LAYOUTS:
                self.app.set_layout(layout);self.root.update()
                for w in (self.app.model_panel.start_button,self.app.model_panel.task_combo,self.app.model_panel.features,self.app.model_panel.chart_frame):
                    self.assertTrue(w.winfo_ismapped(),(scale,layout,str(w)))
                    x=w.winfo_rootx()-self.root.winfo_rootx();y=w.winfo_rooty()-self.root.winfo_rooty()
                    self.assertGreaterEqual(x,0);self.assertGreaterEqual(y,0)
                    self.assertLessEqual(x+w.winfo_width(),self.root.winfo_width()+1)
                    self.assertLessEqual(y+w.winfo_height(),self.root.winfo_height()+1)
            if scale!=2:self.app.close(force=True)
    def test_core_modules_byte_identical_to_resume_baseline(self):
        baseline=PROJECT_ROOT/'草稿/v1.13.0/baseline/core-sha256.json'
        if not baseline.exists():self.skipTest('local baseline audit absent')
        import hashlib
        for name,digest in json.loads(baseline.read_text()).items():self.assertEqual(hashlib.sha256((PROJECT_ROOT/name).read_bytes()).hexdigest(),digest,name)

    def test_field_refresh_reuses_widgets_and_preserves_selected_values(self):
        self.load()
        fields=self.app.model_panel.features
        fields.select_all()
        selected=fields.selected();buttons=tuple(fields.buttons)
        self.app._sync_controls();self.root.update()
        self.assertEqual(tuple(fields.buttons),buttons)
        self.assertEqual(fields.selected(),selected)

    def test_all_module_commands_fit_minimum_window(self):
        self.root.geometry('1040x700');self.root.update()
        for layout in LAYOUTS:
            self.app.set_layout(layout)
            for module in ('文件','数据','清洗','分析','可视化','建模','报告'):
                self.app.select_module(module);self.root.update()
                buttons=list(self.app.module_buttons.values())+[b for b,_,_ in self.app.shell_command_buttons]
                for button in buttons:
                    if button.winfo_ismapped():
                        self.assertLessEqual(button.winfo_rootx()+button.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width(),(layout,module,button['text']))

    def test_disabled_reasons_are_specific_and_tooltips_are_not_duplicated_or_stale(self):
        app=self.app;button=app.undo_button
        tip=app.add_tooltip(button,'')
        self.assertEqual(sum(t.widget is button for t in app.tooltips),1)
        purpose=tip.text
        self.load();app._explain_disabled(button)
        self.assertIn('没有可撤销',tip.disabled_reason())
        self.assertEqual(tip.text,purpose)
        self.assertIn('K-Means',app.disabled_reason(app.model_panel.profile_button))
        self.assertIn('添加并勾选',app.disabled_reason(app.multi_views.generate_button))
        app.open_database()
        self.assertIn('连接数据库',app.disabled_reason(app.database_dialog.read_button))

if __name__=='__main__':unittest.main(verbosity=2)
