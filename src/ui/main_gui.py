"""智数全析 DataOmni：运行 python src/ui/main_gui.py。业务处理不依赖此模块。"""
from __future__ import annotations

# 支持 python src/ui/main_gui.py 与 python -m src.ui.main_gui 两种入口。
import sys
from pathlib import Path
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# 在 Tk 以及绘图库创建任何窗口前声明 DPI 感知，源码和冻结入口使用同一路径。
from src.ui.ui_widgets import enable_windows_dpi, Tooltip, icon_image, stack, inline, chart_toolbar, table_column_guides
from src.ui.field_selectors import CheckFieldList, FieldPicker
from src.ui.chart_fields import Y_KINDS, OPTIONAL_Y, HUE_KINDS, SPECIAL_MULTI, field_reasons
from src.core.extended_charts import MULTI_KINDS
enable_windows_dpi()

import gc
import queue
import threading
import tempfile
from datetime import datetime
import tkinter as tk
import tkinter.font as tkfont
from copy import deepcopy
from tkinter import filedialog, messagebox, ttk, colorchooser

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from src.ui.lazy_canvas import LazyFigureCanvasTkAgg as FigureCanvasTkAgg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from pandas.api.types import is_numeric_dtype, is_bool_dtype

import src.core.data_cleaner as cleaner
from src.core.chart_generator import (CHART_TYPES, generate_chart, generate_wordcloud, save_chart,
                                      generate_interactive_dashboard)
from src.core.text_analysis import text_columns
from src.ui.data_preview import MAX_PREVIEW_ROWS, preview_limit, prepare_summary, find_rows, PreviewInteractions
from src.core.data_session import DataSession
from src.core.file_converter import (detect_encoding, excel_sheets, export_data, read_file,
                            read_text, summarize_data)
from src.ui.model_gui import ModelPanel
from src.ui.multi_view_panel import MultiViewController
from src.core.optimization_support import copy_figure_to_clipboard, compare_quality, export_operation_log, records_frame
from src.ui.ui_theme import DEFAULT_THEME, THEMES, load_theme, load_preferences
from src.version import __version__
from src.ui.settings_frame import SettingsFrame
from src.ui.help_frame import HelpFrame
from src.ui.missing_gui import MissingPanel
from src.ui.advanced_algorithms import AdvancedAlgorithmsPanel
from src.ui.batch_import_dialog import BatchImportDialog
from src.ui.database_dialog import DatabaseDialog
from src.core.report_exporter import ReportExporter, ReportChart

from src.paths import PROJECT_ROOT as ROOT, ASSETS_DIR, EXAMPLES_DIR
BLUE, WHITE, SURFACE, BORDER, INK, MUTED = "#0f62fe", "#ffffff", "#f4f4f4", "#e0e0e0", "#161616", "#525252"


class WorkbenchFrame(ttk.Frame):
    """工作台视图容器；切页不销毁内部 DataFrame、画布或模型。"""
    def __init__(self, parent):
        super().__init__(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)


from src.ui.background_jobs import BackgroundJobs
from src.ui.preview_navigation import PreviewNavigation
from src.ui.file_drop import FileDropTarget, validate_drop_paths
from src.ui.table_tools import TableTools
from src.ui.engineering_tools import EngineeringTools


from src.ui.workbench_shell import WorkbenchShell


class DataOmniApp(WorkbenchShell, BackgroundJobs, TableTools, EngineeringTools):
    def __init__(self, root: tk.Tk, *, ui_scale=None, persistent=False):
        self.root = root
        self.persistent=persistent
        root._dataomni_app=self
        self._init_engineering()
        # Tk 的物理 DPI 随 Windows 缩放变化。像素字体/边距也按同一倍率计算。
        self.ui_scale = ui_scale if ui_scale is not None else round(root.winfo_fpixels("1i") / 96, 2)
        self.ui_scale = max(1.0, min(3.0, self.ui_scale))
        root.tk.call("tk", "scaling", self.ui_scale * 96 / 72)
        self.px = lambda value: round(value * self.ui_scale)
        self.tooltips = []
        self._layout_after_ids = []
        self.toolbar_buttons = {}
        self.toolbar_images = {}
        self._settings_frame = None
        self._optimization_ready = False
        self._quality_source = None
        self._prepared_summary = None
        self._preview_after = None
        self._search_positions = []
        self._search_index = -1
        self._search_keyword = None
        self._init_jobs()
        self.session = DataSession()
        self.busy = False
        self.closed = False
        self.results = queue.Queue()
        self.controls = []
        self.canvas = self.figure = self.toolbar = None
        self.text_analysis = None
        self.txt_window = None
        self.batch_dialog = None
        self.database_dialog = None
        self._chart_preview_after = None
        self.update_monitor = None
        self.update_notice = None
        self.available_update = None
        self.preferences = load_preferences()
        self.theme_key = load_theme()
        self.colors = THEMES.get(self.theme_key, THEMES[DEFAULT_THEME])
        self.root.title(f"智数全析 DataOmni {__version__} | 数据分析工作台")
        self.root.geometry(f"{self.px(1280)}x{self.px(840)}")
        self.root.minsize(min(self.px(1040),root.winfo_screenwidth()-40), min(self.px(700),root.winfo_screenheight()-80))
        try:
            self.root.iconbitmap(default=str(ASSETS_DIR / "DataOmni.ico"))
        except tk.TclError:
            pass
        self.root.configure(bg=self.colors["canvas"])
        self._style()
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.workbench_frame = WorkbenchFrame(self.root)
        self.workbench_frame.grid(row=0, column=0, sticky="nsew")
        self._build()
        self._build_engineering()
        self._build_shell()
        self.help_frame = HelpFrame(self, self.root)
        self.help_frame.grid(row=0, column=0, sticky="nsew")
        self.current_view = "workbench"
        self.workbench_frame.tkraise()
        self._apply_native_theme(self.root)
        self.help_frame.apply_theme()
        if hasattr(self, "viz_features"): self.viz_features.apply_theme()
        self._refresh_icons()
        self._sync_controls()
        self.file_drop = FileDropTarget(self)
        self.poll_id = self.root.after(80, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if sys.platform == "win32":
            self.root.state("zoomed")
        if self.persistent:
            self.root.after_idle(self.start_recovery)

    @property
    def settings_frame(self):
        # Tk 控件必须在主线程构建；未进入设置时不初始化复杂表单。
        if self._settings_frame is None:
            self._settings_frame = SettingsFrame(self, self.root)
            self._settings_frame.grid(row=0, column=0, sticky="nsew")
            self._apply_native_theme(self._settings_frame)
            if self.available_update is not None:
                info = self.available_update
                self._settings_frame.active_update = info
                self._settings_frame.update_message.set(f"发现新版本 v{info.version}\n{info.release_notes[:240]}")
                self._settings_frame.download_button.grid()
        return self._settings_frame

    @property
    def quality_compare_tree(self):
        self._ensure_optimization()
        return self._quality_compare_tree

    @property
    def operation_tree(self):
        self._ensure_optimization()
        return self._operation_tree

    def _ensure_optimization(self):
        if not self._optimization_ready:
            self._optimization_ready = True
            self._optimization_loading.destroy()
            self._build_optimization_tab()
            self._apply_native_theme(self.optimization_tab)
        if self.session.current is not None:
            comparison = self.session.last_quality_comparison
            if comparison is None and len(self.session.current) <= 5000:
                comparison = compare_quality(self.session.original, self.session.current)
            if comparison is not None:
                self._quality_source = self.session.current
                self._fill_tree(self._quality_compare_tree, comparison)
            elif self._quality_source is not self.session.current:
                self._fill_tree(self._quality_compare_tree, pd.DataFrame(columns=["指标", "清洗前", "清洗后", "变化"]))
            self._fill_tree(self._operation_tree, records_frame(self.session.operation_records))

    def _optimization_selected(self, _event=None):
        if self.tabs.select() != str(self.optimization_tab):
            return
        if not self._optimization_ready or self._quality_source is not self.session.current:
            self.status_var.set("Loading · 正在加载辅助优化…")
            self.root.after_idle(self._load_optimization)

    def _load_optimization(self):
        if self.closed or self.tabs.select() != str(self.optimization_tab): return
        self._ensure_optimization()
        if self.session.current is None or self.busy or self._quality_source is self.session.current: return
        before, frame = self.session.original, self.session.current
        def finish(comparison):
            if self.session.current is frame:
                self._quality_source = frame
                self._fill_tree(self._quality_compare_tree, comparison)
        self.run_job("计算数据质量对比", lambda: compare_quality(before, frame)
                     if self.session.last_quality_comparison is None else self.session.last_quality_comparison, finish)

    def _style(self):
        self.colors = THEMES.get(self.theme_key, THEMES[DEFAULT_THEME])
        c, px = self.colors, self.px
        families = set(tkfont.families(self.root))
        self.font = next((f for f in ("Microsoft YaHei UI", "Microsoft YaHei", "IBM Plex Sans") if f in families), "TkDefaultFont")
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family=self.font, size=-px(14))
        s = ttk.Style(self.root)
        s.theme_use("clam")
        for option,value in (('background',c['surface']),('foreground',c['ink']),
                             ('selectBackground',c['brand']),('selectForeground',c['selection_fg'])):
            self.root.option_add('*TCombobox*Listbox.'+option,value)
        s.configure(".", font=(self.font, -px(14)), background=c["canvas"], foreground=c["ink"])
        for name, bg in (("TFrame", c["canvas"]), ("Surface.TFrame", c["surface"]),
                         ("Workspace.TFrame", c["workspace"]), ("Toolbar.TFrame", c["toolbar"]), ("Status.TFrame", c["status"])):
            s.configure(name, background=bg, relief="flat", borderwidth=0)
        s.configure("TLabel", background=c["canvas"], foreground=c["ink"])
        s.configure("Muted.TLabel", foreground=c["muted"], font=(self.font, -px(12)))
        s.configure("Title.TLabel", font=(self.font, -px(22), "bold"))
        s.configure("Section.TLabel", font=(self.font, -px(16), "bold"))
        for name, size, bold in (("Toolbar.TLabel", 12, False), ("ToolbarTitle.TLabel", 22, True)):
            s.configure(name, background=c["toolbar"], foreground=c["ink"], font=(self.font, -px(size), *(('bold',) if bold else ())))
        s.configure("Status.TLabel", background=c["status"], foreground=c["muted"], font=(self.font, -px(12)), padding=(px(12), px(7)))
        s.configure("Update.TButton", foreground=c["error"], background=c["status"])
        s.map("Update.TButton", foreground=[("!disabled", c["error"])])
        for name in ("TButton", "Secondary.TButton", "Primary.TButton", "Danger.TButton", "Icon.TButton"):
            s.configure(name, padding=(px(12), px(7)), borderwidth=0, relief="flat",
                        background=c["surface"], foreground=c["ink"], focusthickness=1, focuscolor=c["brand"])
            s.map(name, background=[("disabled", c["disabled"]), ("pressed", c["surface_alt"]), ("active", c["surface_alt"])],
                  foreground=[("disabled", c["subtle"])])
        s.configure("Primary.TButton", background=c["brand"], foreground=c["selection_fg"])
        s.map("Primary.TButton", background=[("disabled", c["disabled"]), ("pressed", c["pressed"]), ("active", c["hover"])],
              foreground=[("disabled", c["subtle"]), ("!disabled", c["selection_fg"])])
        s.configure("Danger.TButton", foreground=c["error"])
        s.map("Danger.TButton", foreground=[("disabled", c["subtle"]), ("!disabled", c["error"])])
        s.configure("Icon.TButton", padding=(px(8), px(7)))
        s.configure("Model.TButton", padding=(px(6), px(5)))
        s.configure("Model.Primary.TButton", padding=(px(6), px(5)))
        for name in ("TEntry", "TCombobox", "TSpinbox"):
            s.configure(name, padding=px(5), fieldbackground=c["surface"], foreground=c["ink"],
                        bordercolor=c["border"], lightcolor=c["surface"], darkcolor=c["surface"],
                        relief="flat", arrowsize=px(13), insertcolor=c["ink"])
            s.map(name, bordercolor=[("invalid", c["error"]), ("focus", c["brand"])],
                  fieldbackground=[("readonly", c["surface"]), ("disabled", c["surface"])],
                  foreground=[("disabled", c["subtle"]), ("readonly", c["ink"])])
        from src.ui.ui_theme import style_data_tables
        style_data_tables(s, c, self.font, px)
        s.configure("Field.TButton", padding=(px(9), px(6)), anchor="w", borderwidth=1)
        s.configure("TCheckbutton", padding=(px(5), px(4)), background=c["canvas"], foreground=c["ink"])
        s.configure("TRadiobutton", background=c["canvas"], foreground=c["ink"])
        for style in ("TCheckbutton", "TRadiobutton"):
            s.map(style, foreground=[("disabled", c["subtle"]), ("!disabled", c["ink"])],
                  background=[("active", c["surface"]), ("!active", c["canvas"])])
        s.configure("TNotebook", background=c["workspace"], borderwidth=1, bordercolor=c["panel_border"],
                    lightcolor=c["panel_border"], darkcolor=c["panel_border"], tabmargins=(0, 0, 0, px(8)))
        s.configure("TNotebook.Tab", padding=(px(12), px(7)), background=c["canvas"], foreground=c["muted"],
                    borderwidth=0, bordercolor=c["canvas"], lightcolor=c["canvas"], darkcolor=c["canvas"],
                    expand=(0, 0, 0, 0))
        s.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})])
        s.map("TNotebook.Tab", background=[("selected", c["surface"]), ("active", c["surface"])],
              foreground=[("selected", c["brand"]), ("focus", c["brand"]), ("active", c["ink"])],
              lightcolor=[("selected", c["surface"]), ("!selected", c["canvas"])],
              darkcolor=[("selected", c["surface"]), ("!selected", c["canvas"])],
              bordercolor=[("selected", c["surface"]), ("!selected", c["canvas"])],
              padding=[("selected", (px(12), px(7)))],
              expand=[("selected", (0, 0, 0, 0))])
        s.configure("TLabelframe", background=c["canvas"], bordercolor=c["border"], relief="flat")
        s.configure("TLabelframe.Label", foreground=c["ink"], font=(self.font, -px(13)))
        s.configure("TSeparator", background=c["border"])
        s.configure("TScrollbar", background=c["border"], troughcolor=c["canvas"], borderwidth=0,
                    bordercolor=c["canvas"], lightcolor=c["canvas"], darkcolor=c["canvas"],
                    relief="flat", arrowsize=px(12), arrowcolor=c["muted"])
        for name in ("TCheckbutton", "TRadiobutton"):
            s.configure(name, background=c["canvas"], foreground=c["ink"],indicatorbackground=c['surface'],
                        indicatorforeground=c['brand'],upperbordercolor=c['border'],lowerbordercolor=c['border'])
            s.map(name, background=[("active", c["canvas"])], foreground=[("disabled", c["subtle"])])
        for name in ("Quality.Horizontal.TProgressbar", "Horizontal.TProgressbar"):
            s.configure(name, background=c["brand"], troughcolor=c["surface"], borderwidth=0,
                        bordercolor=c["surface"], lightcolor=c["surface"], darkcolor=c["surface"], thickness=px(4))

    def _apply_native_theme(self, parent, _seen=None):
        """同步 ttk 之外的 Tk 原生控件和嵌入的 Toplevel 表面。"""
        c = self.colors
        seen = set() if _seen is None else _seen
        candidates = (parent, *parent.winfo_children())
        for widget in candidates:
            ident = str(widget)
            if ident in seen:
                continue
            seen.add(ident)
            try:
                if isinstance(widget, (tk.Tk, tk.Toplevel, tk.Frame, tk.Label, tk.LabelFrame)):
                    widget.configure(bg=c["canvas"])
                if isinstance(widget, (tk.Label, tk.LabelFrame)):
                    widget.configure(fg=c["ink"])
                if isinstance(widget, tk.Canvas):
                    widget.configure(bg=c["canvas"], highlightbackground=c["border"])
                elif isinstance(widget, tk.Listbox):
                    widget.configure(bg=c["surface"], fg=c["ink"], selectbackground=c["brand"],
                                     selectforeground=c["selection_fg"], highlightbackground=c["border"],
                                     highlightcolor=c["brand"])
                elif isinstance(widget, tk.Text):
                    widget.configure(bg=c["canvas"], fg=c["ink"], insertbackground=c["ink"],
                                     selectbackground=c["brand"], selectforeground=c["selection_fg"])
                elif isinstance(widget, (tk.Entry, tk.Spinbox)):
                    widget.configure(bg=c["surface"], fg=c["ink"], insertbackground=c["ink"],
                                     selectbackground=c["brand"], selectforeground=c["selection_fg"])
                elif isinstance(widget,tk.Menu):
                    widget.configure(background=c['surface'],foreground=c['ink'],activebackground=c['brand'],activeforeground=c['selection_fg'],disabledforeground=c['subtle'],relief='flat',borderwidth=1)
                elif isinstance(widget, (tk.Button, tk.Checkbutton)):
                    widget.configure(bg=widget.cget('bg') if getattr(widget,'_color_swatch',False) else c["surface"], fg=c["ink"], activebackground=widget.cget('bg') if getattr(widget,'_color_swatch',False) else c["surface_alt"],
                                     activeforeground=c["ink"], relief="flat", borderwidth=0)
                    # Matplotlib 的工具栏根据按钮背景选择黑/白图标；换肤后重新选择。
                    if isinstance(widget.master, NavigationToolbar2Tk) and getattr(widget, "_image_file", None):
                        widget.master._set_image_for_button(widget)
                if isinstance(widget, ttk.Treeview):
                    widget.tag_configure("odd", background=c["surface"])
                    widget.tag_configure("even", background=c["canvas"])
                    widget.tag_configure("match", background=c["brand"], foreground=c["selection_fg"])
                    if hasattr(widget, "refresh_guides"): widget.refresh_guides()
            except tk.TclError:
                pass
            if isinstance(widget,ttk.Combobox) and not getattr(widget,'_popup_theme_bound',False):
                widget._popup_theme_bound=True
                previous=widget.cget('postcommand')
                def theme_popup(w=widget,original=previous):
                    if original:w.tk.call('eval',original)
                    try:
                        popup=w.tk.call('ttk::combobox::PopdownWindow',str(w))
                        colors=self.colors
                        w.tk.call(str(popup)+'.f.l','configure','-background',colors['surface'],
                                  '-foreground',colors['ink'],'-selectbackground',colors['brand'],
                                  '-selectforeground',colors['selection_fg'])
                    except tk.TclError:pass
                widget.configure(postcommand=theme_popup)
            if isinstance(widget,(ttk.Button,ttk.Combobox,ttk.Checkbutton,ttk.Entry,ttk.Spinbox,ttk.Radiobutton)) and not getattr(widget,'_disabled_help_bound',False):
                widget._disabled_help_bound=True
                if not getattr(widget,'_dataomni_tip',None):self.add_tooltip(widget,('操作：'+str(widget.cget('text'))) if 'text' in widget.keys() else '填写或选择参数')
                def explain(_event,w=widget):
                    try:
                        if 'disabled' in w.state() and hasattr(self,'disabled_reason'):self.status_var.set(self.disabled_reason(w))
                    except tk.TclError:pass
                widget.bind('<Enter>',explain,add=True)
            if widget.winfo_children():
                self._apply_native_theme(widget, seen)

    def set_theme(self, theme_key):
        if theme_key not in THEMES:
            raise ValueError("请选择有效的界面主题。")
        self.theme_key = theme_key
        self.root.configure(bg=THEMES[theme_key]["canvas"])
        self._style()
        self._apply_native_theme(self.root)
        if getattr(self, "txt_window", None) is not None and self.txt_window.win.winfo_exists():
            self._apply_native_theme(self.txt_window.win)
        if self.figure is not None:
            self._theme_figure(self.figure)
            if self.canvas is not None:
                self.canvas.draw_idle()
        if hasattr(self, "model_panel"):
            self.model_panel.apply_theme()
        if hasattr(self, "advanced_panel"):
            self._apply_native_theme(self.advanced_tab)
            self.advanced_panel.apply_theme()
        if hasattr(self, "help_frame"):
            self.help_frame.apply_theme()
        if hasattr(self, "viz_features"): self.viz_features.apply_theme()
        if hasattr(self, "multi_views"):
            self.multi_views.checks.apply_theme()
            for view in self.multi_views.views: self._theme_figure(view.figure)
        if hasattr(self, "missing_panel"): self.missing_panel.apply_theme()
        if getattr(self, "pca_dialog", None) is not None and self.pca_dialog.win.winfo_exists():
            self.pca_dialog.apply_theme()
        if getattr(self, "composite_dialog", None) is not None and self.composite_dialog.win.winfo_exists():
            self._apply_native_theme(self.composite_dialog.win)
        self.preview_interactions.apply_theme()
        self._refresh_icons()
        if hasattr(self, "shell_navigation"): self.apply_shell_styles()

    def _theme_figure(self, figure):
        """将 Matplotlib 画布映射到当前 Tk 主题，避免深色主题退回白色图面。"""
        c = self.colors
        figure.set_dpi(100 * self.ui_scale)
        figure.patch.set_facecolor(c["canvas"])
        for text in figure.texts:
            text.set_color(c["ink"])
        for legend in figure.legends:
            legend.get_frame().set_facecolor(c["surface"])
            legend.get_frame().set_edgecolor(c["border"])
            legend.get_title().set_color(c["ink"])
            for text in legend.get_texts(): text.set_color(c["ink"])
        for axis in figure.axes:
            axis.set_facecolor(c["surface"])
            axis.tick_params(colors=c["ink"])
            axis.xaxis.label.set_color(c["ink"])
            axis.yaxis.label.set_color(c["ink"])
            if hasattr(axis,"dataomni_y_color"):
                axis.yaxis.label.set_color(axis.dataomni_y_color);axis.tick_params(axis="y",colors=axis.dataomni_y_color)
            if getattr(axis, "name", "") == "3d":
                axis.zaxis.label.set_color(c["ink"])
                for pane_axis in (axis.xaxis, axis.yaxis, axis.zaxis):
                    pane_axis.pane.set_facecolor(c["surface"])
                    pane_axis.pane.set_edgecolor(c["border"])
            axis.title.set_color(c["ink"])
            for location in ("left", "right"):
                title = axis.get_title(loc=location)
                if title:
                    axis.set_title(title, loc=location, color=c["ink"])
            # 水平排列分类刻度，避免矮图表中的混淆矩阵类别文字叠在一起。
            axis.tick_params(axis="y", labelrotation=0)
            # Treemap 标签由矩形亮度确定黑/白，不用深色主题的浅文字覆盖浅色矩形。
            if axis.patches and any(type(patch).__name__ == "Wedge" for patch in axis.patches):
                for text in axis.texts:
                    text.set_color(c["ink"])
            for spine in axis.spines.values():
                spine.set_color(c["border"])
            for text in axis.texts:
                if text.get_gid() == "dataomni-bar-label": text.set_color(c["ink"])
            legend = axis.get_legend()
            if legend is not None:
                legend.get_frame().set_facecolor(c["surface"])
                legend.get_frame().set_edgecolor(c["border"])
                for text in legend.get_texts():
                    text.set_color(c["ink"])

    def open_settings(self):
        if getattr(self, "active_field_picker", None): self.active_field_picker.close()
        if self.current_view != "settings":
            self.status_var.set("Loading · 正在加载设置…")
            self.root.update_idletasks()
            self.settings_frame.enter()
        for tip in self.tooltips:
            tip.hide()
        self.current_view = "settings"
        self.settings_frame.tkraise()

    def show_workbench(self):
        for tip in self.tooltips:
            tip.hide()
        self.current_view = "workbench"
        self.workbench_frame.tkraise()

    def open_help(self):
        if getattr(self, "active_field_picker", None): self.active_field_picker.close()
        # 从未保存的设置预览进入教程，也要先结束该预览事务。
        if self.current_view == "settings":
            self.settings_frame.cancel()
        if self.current_view != "help":
            self.help_frame.enter()
        for tip in self.tooltips:
            tip.hide()
        self.current_view = "help"
        self.help_frame.tkraise()

    def start_tutorial_demo(self):
        """仅设置界面引导，读取和会话提交仍走原有业务接口。"""
        if self.busy:
            return
        self.show_workbench()
        def success(frame):
            self._loaded(frame, str(EXAMPLES_DIR / "iris.csv"))
            self.left_notebook.select(self.viz_tab)
            self.kind_var.set("小提琴图")
            self.x_var.set(str(frame.columns[-1]))
            self.y_var.set(str(frame.columns[0]))
            self.guide_var.set("示例已加载。下一步：在右侧可视化参数窗格点击「生成图表」；之后打开「建模」模块体验分类。")
            self.guide_banner.grid()
        self.run_job("加载教程示例", lambda: read_file(EXAMPLES_DIR / "iris.csv"), success)

    def end_tutorial(self):
        self.guide_var.set("")
        self.guide_banner.grid_remove()

    def start_update_check(self):
        from src.core.updater import UpdateMonitor
        if self.update_monitor is None and self.preferences["auto_check_updates"]:
            self.update_monitor = UpdateMonitor(self.root, self._offer_update)
            self.update_monitor.start()

    def _offer_update(self, info):
        """在 Tk 主线程提示新版；显式确认后进入内嵌下载。"""
        if self.closed:
            return
        self.available_update = info
        if self._settings_frame is not None:
            self.settings_frame.active_update = info
            self.settings_frame.update_message.set(f"发现新版本 v{info.version}\n{info.release_notes[:240]}")
            self.settings_frame.download_button.grid()
        self.update_badge.configure(text=f"● 新版本 v{info.version}")
        self.update_badge.grid()
        if not self.preferences["notify_updates"]:
            return
        if self.update_notice is not None and self.update_notice.winfo_exists():
            return
        win = tk.Toplevel(self.root)
        self.update_notice = win
        win.title("发现新版本")
        win.transient(self.root)
        panel = ttk.Frame(win, padding=self.px(24))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=f"发现新版本 v{info.version}", style="Title.TLabel").pack(anchor="w")
        ttk.Label(panel, text=f"当前版本 {__version__}  ·  {info.update_time}", style="Muted.TLabel").pack(anchor="w", pady=8)
        ttk.Label(panel, text="可在软件内下载安装并重启，或稍后继续当前分析。", style="Muted.TLabel").pack(anchor="w", pady=8)
        ttk.Label(panel, text=info.release_notes[:1000], wraplength=self.px(460), justify="left").pack(anchor="w", pady=8)
        def download():
            win.destroy()
            self.open_settings()
            self.settings_frame.active_update = info
            self.settings_frame.download_update()
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(16, 0))
        ttk.Button(buttons, text="稍后再说", command=win.destroy).pack(side="right")
        ttk.Button(buttons, text="立即更新", command=download, style="Primary.TButton").pack(side="right", padx=8)
        self._apply_native_theme(win)
        win.resizable(False, False)
        win.update_idletasks()
        win.geometry(f"+{max(0, self.root.winfo_rootx()+(self.root.winfo_width()-win.winfo_reqwidth())//2)}+{max(0, self.root.winfo_rooty()+self.px(180))}")

    def _button(self, parent, text, command, *, rule="always", primary=False, kind="secondary"):
        style = "Primary.TButton" if primary else {"danger": "Danger.TButton", "secondary": "Secondary.TButton"}.get(kind, "TButton")
        b = ttk.Button(parent, text=text, command=command,
                       style=style)
        self.controls.append((b, rule, "normal"))
        return b

    def _tool_button(self, parent, key, label, command, *, rule="always", primary=False, danger=False):
        button = self._button(parent, "", command, rule=rule, primary=primary,
                              kind="danger" if danger else "secondary")
        if not primary and not danger:
            button.configure(style="Icon.TButton")
        self.toolbar_buttons[key] = (button, label, primary, danger)
        self.add_tooltip(button, label)
        return button

    def add_tooltip(self, widget, text):
        existing=getattr(widget,'_dataomni_tip',None)
        if existing is not None:
            if text:existing.text=text
            return existing
        tip = Tooltip(widget, text, lambda: self.colors)
        widget._dataomni_tip=tip
        self.tooltips.append(tip)
        # 图表可反复重建；销毁按钮时移除引用，避免长期会话积累旧提示对象。
        def forget(event):
            if event.widget is widget and tip in self.tooltips:
                self.tooltips.remove(tip)
        widget.bind("<Destroy>", forget, add=True)
        return tip

    def _refresh_icons(self):
        for key, (button, _label, primary, danger) in self.toolbar_buttons.items():
            color = self.colors["selection_fg" if primary else "error" if danger else "ink"]
            image = icon_image(self.root, key, color, self.px(20))
            self.toolbar_images[key] = image
            button.configure(image=image)

    def _combo(self, parent, variable, values, *, rule="always", width=20):
        b = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", width=width)
        self.controls.append((b, rule, "readonly"))
        return b

    def _scroll_page(self, parent):
        """为操作页提供局部滚动，保持 Notebook 页签本身稳定。"""
        viewport = ttk.Frame(parent)
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        viewport.grid(row=0, column=0, sticky="nsew")
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        canvas = tk.Canvas(viewport, bg=self.colors["canvas"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.grid(row=0, column=0, sticky="nsew")
        canvas.configure(yscrollcommand=scrollbar.set)
        inner = ttk.Frame(canvas, padding=tuple(self.px(v) for v in (16, 16, 16, 16)))
        inner.columnconfigure(0, weight=1)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))

        def wheel(event):
            canvas.yview_scroll(-int(event.delta / 120), "units")

        # 将滚轮绑定到当前表单的所有子控件，避免只在空白处滚动才生效。
        def bind_wheel(_event=None):
            def visit(widget):
                widget.bind("<MouseWheel>", wheel, add=True)
                for child in widget.winfo_children():
                    visit(child)
            visit(viewport)
        self._layout_after_ids.append((viewport, viewport.after_idle(bind_wheel)))
        return inner

    def _build(self):
        px = self.px
        self.workbench_frame.columnconfigure(0, weight=1)
        self.workbench_frame.rowconfigure(3, weight=1)
        self.workbench_frame.configure(style="Workspace.TFrame")
        self._build_workspace()
        body = self.body

        self.import_page = import_page = self._scroll_page(self.import_tab)
        stack(ttk.Label(import_page, text="从数据文件开始", style="Section.TLabel"))
        stack(ttk.Label(import_page, text="支持 CSV、XLSX、XLS；可直接拖入本窗口，释放即可导入。多文件进入合并配置。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(4, 14))
        stack(self._button(import_page, "选择数据文件", self.import_file, primary=True), pady=4)
        self.batch_import_button = self._button(import_page, "批量导入与合并", lambda: self.guard(self.import_batch))
        stack(self.batch_import_button, pady=4)
        self.add_tooltip(self.batch_import_button, "多选 CSV / Excel，纵向追加或按共有键/行位置横向连接；成功后载入新数据集")
        self.database_button = self._button(import_page, "连接数据库", lambda: self.guard(self.open_database))
        stack(self.database_button, pady=4)
        self.add_tooltip(self.database_button,"连接本地 SQLite 或 MySQL，选择非空数据表进入当前分析工作流")
        stack(self._button(import_page, "体验鸢尾花示例", self.load_sample), pady=4)
        stack(ttk.Label(import_page, text="开始分析", style="Section.TLabel"), pady=(22, 6))
        stack(ttk.Label(import_page, text="文件 · 本地、批量或数据库导入\n清洗 · 参数窗格选择字段与操作\n可视化 · 生成、缓存与拼图\n建模 · 训练、解释与离线预测",
                  style="Muted.TLabel", justify="left", wraplength=px(280)))

        txt_page = self._scroll_page(self.txt_tab)
        stack(ttk.Label(txt_page, text="TXT 一键转换", style="Section.TLabel"))
        stack(ttk.Label(txt_page, text="自动识别编码和分隔符，先预览前 10 行，再确认导入或导出 CSV / XLSX。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(4, 14))
        stack(self._button(txt_page, "打开 TXT 转换窗口", self.open_txt, primary=True), pady=4)
        stack(ttk.Label(txt_page, text="支持 UTF-8、GBK、GB18030、UTF-16 和常见分隔符；需要时可手动指定。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(12, 0))

        self.clean_page = clean_page = self._scroll_page(self.clean_tab)
        stack(ttk.Label(clean_page, text="选择目标字段", style="Section.TLabel"))
        stack(ttk.Label(clean_page, text="可多选；清洗操作只作用于当前数据，会保留一步撤销。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(4, 8))
        fields_frame = ttk.Frame(clean_page)
        stack(fields_frame)
        self.fields = tk.Listbox(fields_frame, selectmode="extended", exportselection=False, height=5,
                                 bg=self.colors["surface"], fg=self.colors["ink"], selectbackground=self.colors["brand"], selectforeground=self.colors["selection_fg"],
                                 relief="flat", highlightthickness=1, highlightcolor=self.colors["brand"], highlightbackground=self.colors["border"],
                                 activestyle="none", font=(self.font, -px(14)))
        inline(self.fields, stretch=True)
        fs = ttk.Scrollbar(fields_frame, command=self.fields.yview)
        inline(fs)
        self.fields.configure(yscrollcommand=fs.set)
        self.controls.append((self.fields, "data", "normal"))
        field_buttons = ttk.Frame(clean_page)
        stack(field_buttons, pady=8)
        inline(self._button(field_buttons, "全选字段", lambda: self.fields.selection_set(0, "end"), rule="data"))
        inline(self._button(field_buttons, "仅选数值", self.select_numeric, rule="data"), padx=8)

        self._section(clean_page, "基础清洗")
        self.multivalue_button = self._button(clean_page, "多值字段拆分", self.open_multivalue_dialog, rule="data")
        stack(self.multivalue_button, pady=(8, 4))
        self.add_tooltip(self.multivalue_button, "按指定分隔符把一个单元格中的多个值拆成多行；原始数据保留在会话撤销快照中")
        self.diagnose_button = self._button(clean_page, "缺失值诊断", lambda: self.guard(self.missing_panel.diagnose), rule="data")
        stack(self.diagnose_button, pady=(8, 4))
        self.sentiment_button = self._button(clean_page, "文本情感分析", lambda: self.guard(self.open_sentiment_dialog), rule="data")
        stack(self.sentiment_button, pady=(8, 4))
        self.add_tooltip(self.sentiment_button, "选择中文文本列，追加 Sentiment_Score 和 Sentiment_Label；分析作为一步操作可撤销")
        self.missing_var = tk.StringVar(value="均值填充")
        stack(self._combo(clean_page, self.missing_var, ["删除缺失行", "均值填充", "中位数填充", "众数填充", "自定义填充"], rule="data"), pady=(8, 4))
        self.custom_var = tk.StringVar()
        self.custom_entry = ttk.Entry(clean_page, textvariable=self.custom_var)
        stack(self.custom_entry, pady=4)
        self.controls.append((self.custom_entry, "custom", "normal"))
        self.missing_var.trace_add("write", lambda *_: self._sync_controls())
        stack(ttk.Label(clean_page, text="自定义值仅在选择自定义填充时启用", style="Muted.TLabel"))
        stack(self._button(clean_page, "处理缺失值", self.clean_missing, rule="data", primary=True), pady=8)
        row = ttk.Frame(clean_page)
        stack(row, pady=4)
        self.outlier_var, self.outlier_action_var = tk.StringVar(value="箱线图法"), tk.StringVar(value="删除异常行")
        inline(self._combo(row, self.outlier_var, ["箱线图法", "3σ 原则"], rule="data", width=11), stretch=True)
        inline(self._combo(row, self.outlier_action_var, ["删除异常行", "中位数替换"], rule="data", width=12), padx=(8, 0), stretch=True)
        # 异常值操作属于清洗页，挂在当前页容器上，避免引用已不存在的旧布局变量。
        row = ttk.Frame(clean_page)
        stack(row, pady=4)
        inline(self._button(row, "识别异常值", self.inspect_outliers, rule="data"), stretch=True)
        inline(self._button(row, "处理异常值", self.clean_outliers, rule="data"), padx=(8, 0), stretch=True)
        stack(self._button(clean_page, "整行重复值一键去重", self.deduplicate, rule="data"), pady=8)
        self.encode_var = tk.StringVar(value="归一化 [0, 1]")
        stack(self._combo(clean_page, self.encode_var, ["归一化 [0, 1]", "独热编码", "标签编码"], rule="data"), pady=4)
        stack(self._button(clean_page, "应用标准化 / 编码", self.encode, rule="data"), pady=8)
        feature_row = ttk.Frame(clean_page)
        stack(feature_row, pady=(10, 4))
        inline(self._button(feature_row, "连续值分箱", self.open_binning_dialog, rule="data"), stretch=True)
        inline(self._button(feature_row, "特征交叉", self.open_cross_dialog, rule="data"), padx=(8, 0), stretch=True)
        stack(ttk.Label(clean_page, text="特征工程会生成新列，并保留一步撤销与操作日志。", style="Muted.TLabel", wraplength=px(280)), pady=(2, 0))

        self.viz_page = viz_page = self._scroll_page(self.viz_tab)
        self._section(viz_page, "统计可视化")
        self.kind_var, self.x_var, self.y_var = tk.StringVar(value="直方图"), tk.StringVar(), tk.StringVar()
        self.kind_combo = FieldPicker(viz_page, self, self.kind_var)
        self.kind_combo.configure(values=list(CHART_TYPES))
        self.controls.append((self.kind_combo, "data", "readonly"))
        stack(self.kind_combo, pady=8)
        self.pivot_button = self._button(viz_page, "数据透视表", self.open_pivot, rule="data")
        stack(self.pivot_button, pady=(0, 6))
        self.pca_button = self._button(viz_page, "PCA 降维分析", self.open_pca, rule="data")
        stack(self.pca_button, pady=(0, 6))
        self.composite_options = ttk.Frame(viz_page)
        stack(self.composite_options, pady=(0, 6))
        stack(ttk.Label(self.composite_options, text="配置组合叠加的主图、副图与聚合方式。", style="Muted.TLabel", wraplength=px(280)))
        self.composite_button = self._button(self.composite_options, "配置主图 / 副图", self.open_composite, rule="data")
        stack(self.composite_button, pady=4)
        self.dashboard_button = self._button(viz_page, "生成网页交互看板", lambda: self.guard(self.generate_dashboard), rule="data")
        stack(self.dashboard_button, pady=(0, 8))
        self.add_tooltip(self.dashboard_button, "生成包含分类频次、数值分布、多维散点和趋势折线的离线 HTML 看板，并用浏览器打开")
        self.text_var, self.max_words_var, self.word_background_var = tk.StringVar(), tk.StringVar(value="200"), tk.StringVar(value="white")
        self.word_options = ttk.Frame(viz_page)
        stack(self.word_options, pady=(2, 6))
        stack(ttk.Label(self.word_options, text="文本字段（object / string）", style="Muted.TLabel"))
        self.text_combo = FieldPicker(self.word_options, self, self.text_var)
        self.controls.append((self.text_combo, "wordcloud", "readonly"))
        stack(self.text_combo, pady=(3, 6))
        stack(ttk.Label(self.word_options, text="最大词数（1–1000）", style="Muted.TLabel"))
        self.max_words_spin = ttk.Spinbox(self.word_options, from_=1, to=1000, increment=20, textvariable=self.max_words_var, width=10)
        self.controls.append((self.max_words_spin, "wordcloud", "normal")); stack(self.max_words_spin, pady=(3, 6))
        stack(ttk.Label(self.word_options, text="词云背景颜色", style="Muted.TLabel"))
        row = ttk.Frame(self.word_options); stack(row)
        entry = ttk.Entry(row, textvariable=self.word_background_var, width=12)
        self.controls.append((entry, "wordcloud", "normal")); inline(entry, stretch=True)
        button = self._button(row, "选择…", self.choose_word_background, rule="wordcloud")
        inline(button, padx=(6, 0))
        self.word_note_var = tk.StringVar(value="分词、过滤标点/常用停用词；保留重复文本的真实词频。")
        stack(ttk.Label(self.word_options, textvariable=self.word_note_var, style="Muted.TLabel", wraplength=px(280)), pady=(6, 2))
        stack(self._button(self.word_options, "导出词频 CSV / Excel", self.export_word_frequencies, rule="text_result"), pady=(4, 2))
        for variable in (self.text_var, self.max_words_var, self.word_background_var):
            variable.trace_add("write", lambda *_: self._schedule_chart_preview())
        self.x_field_label = stack(ttk.Label(viz_page, text="X / 分类字段", style="Muted.TLabel"))
        self.x_combo = FieldPicker(viz_page, self, self.x_var)
        self.controls.append((self.x_combo, "chart_x", "readonly"))
        stack(self.x_combo, pady=4)
        self.y_field_label = stack(ttk.Label(viz_page, text="Y 字段（散点/小提琴/气泡）", style="Muted.TLabel"))
        self.y_combo = FieldPicker(viz_page, self, self.y_var, optional=True, empty_label="（不选：自动统计频次）")
        self.controls.append((self.y_combo, "chart_y", "readonly"))
        stack(self.y_combo, pady=4)
        self.frequency_hint = stack(ttk.Label(viz_page,
            text="若需统计分类数量（如各类型电影数），可不选 Y 轴",
            style="Muted.TLabel", wraplength=px(280)), pady=(2, 6))
        self.size_var, self.hue_var = tk.StringVar(), tk.StringVar()
        self.bubble_options = ttk.Frame(viz_page)
        stack(self.bubble_options, pady=(0, 4))
        stack(ttk.Label(self.bubble_options, text="大小字段（非负数值）", style="Muted.TLabel"))
        self.size_combo = FieldPicker(self.bubble_options, self, self.size_var)
        self.controls.append((self.size_combo, "bubble", "readonly"))
        stack(self.size_combo, pady=(2, 4))
        self.hue_label = stack(ttk.Label(viz_page, text="颜色分组（可选）", style="Muted.TLabel"))
        self.hue_combo = FieldPicker(viz_page, self, self.hue_var, optional=True)
        self.controls.append((self.hue_combo, "hue", "readonly"))
        stack(self.hue_combo, pady=2)
        self.multi_options = ttk.Frame(viz_page)
        stack(self.multi_options, pady=4)
        head = ttk.Frame(self.multi_options); stack(head)
        head.columnconfigure(0, weight=1); head.columnconfigure(1, weight=1)
        ttk.Label(head, text="数值特征（勾选多个）", style="Muted.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        self.viz_all_button = ttk.Button(head, text="全选", command=lambda: self.viz_features.select_all())
        self.viz_all_button.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=(4, 4))
        self.viz_clear_button = ttk.Button(head, text="清空", command=lambda: self.viz_features.clear())
        self.viz_clear_button.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=(4, 4))
        self.viz_features = CheckFieldList(self.multi_options, self, height=145, command=self._schedule_chart_preview)
        stack(self.viz_features)
        self.facet_options = ttk.LabelFrame(viz_page, text="多特征统计设置", padding=8)
        stack(self.facet_options, pady=4)
        self.facet_layout_var=tk.StringVar(value="自动")
        self.facet_bins_var=tk.StringVar(value="auto");self.facet_alpha_var=tk.StringVar(value="0.45")
        self.facet_share_x_var=tk.BooleanVar(value=False);self.facet_share_y_var=tk.BooleanVar(value=False)
        self.multi_mode_var=tk.StringVar(value="分面子图");self.metric_kind_var=tk.StringVar(value="柱状图")
        self.k_max_var=tk.StringVar(value="10")
        self.facet_widgets=[]
        for label,var,values in (("分面网格",self.facet_layout_var,["自动","2x2","1xN"]),
                                 ("多 Y 展示",self.multi_mode_var,["分面子图","多系列同图"]),
                                 ("多 Y 图型",self.metric_kind_var,["柱状图","折线图","箱线图","直方图"])):
            stack(ttk.Label(self.facet_options,text=label,style="Muted.TLabel"))
            widget=self._combo(self.facet_options,var,values,rule="data");stack(widget,pady=2);self.facet_widgets.append(widget)
        for label,var in (("直方 bins（auto 或 2–200）",self.facet_bins_var),("透明度（0.05–1）",self.facet_alpha_var),("评估最大 k（2–30）",self.k_max_var)):
            stack(ttk.Label(self.facet_options,text=label,style="Muted.TLabel"))
            entry=ttk.Entry(self.facet_options,textvariable=var);stack(entry,pady=2);self.controls.append((entry,"data","normal"))
        for text,var in (("分面共享 X（统计图自动共享分类）",self.facet_share_x_var),("分面共享 Y",self.facet_share_y_var)):
            w=ttk.Checkbutton(self.facet_options,text=text,variable=var);stack(w,pady=2);self.controls.append((w,"data","normal"))
        stack(ttk.Label(self.facet_options,text="箱线/直方使用原始观测；柱状/折线按下方聚合。量纲差异大建议分面或组合图双轴。",style="Muted.TLabel",wraplength=px(255)),pady=4)
        for var in (self.facet_layout_var,self.facet_bins_var,self.facet_alpha_var,self.facet_share_x_var,self.facet_share_y_var,self.multi_mode_var,self.metric_kind_var,self.k_max_var):
            var.trace_add("write",lambda *_:self._schedule_chart_preview())
        self.aggregation_var = tk.StringVar(value="mean")
        self.aggregation_label = stack(ttk.Label(viz_page, text="数值汇总（Y 留空按记录数）", style="Muted.TLabel"))
        self.aggregation_combo = self._combo(viz_page, self.aggregation_var, ["mean", "sum", "median", "count", "max", "min"], rule="aggregate")
        stack(self.aggregation_combo, pady=2)
        self.aggregation_var.trace_add("write", lambda *_: self._schedule_chart_preview())
        self.kind_var.trace_add("write", self._chart_kind_changed)
        for variable in (self.kind_var, self.x_var, self.y_var, self.size_var, self.hue_var):
            variable.trace_add("write", lambda *_: self._schedule_chart_preview())
        self.color_var = tk.StringVar()
        self.custom_colors_var = tk.StringVar()
        self.chart_palette_var = tk.StringVar(value="主题分类色")
        stack(ttk.Label(viz_page, text="配色方案", style="Muted.TLabel"), pady=(4, 0))
        self.palette_row = palette_row = ttk.Frame(viz_page)
        stack(palette_row, pady=(2, 0))
        palette_combo = self._combo(palette_row, self.chart_palette_var,
                                    ["主题分类色", "Blues", "viridis", "plasma", "coolwarm", "tab10", "Set2", "muted", "pastel", "deep", "colorblind"], rule="data", width=10)
        inline(palette_combo, stretch=True)
        self._button(palette_row, "自定义颜色…", self.open_chart_colors, rule="data").grid(row=0, column=1, padx=(px(6), 0))
        self.color_note_var = tk.StringVar(value="使用默认色盘")
        stack(ttk.Label(viz_page, textvariable=self.color_note_var, style="Muted.TLabel", wraplength=px(280)), pady=(4, 0))
        for variable in (self.color_var, self.custom_colors_var, self.chart_palette_var):
            variable.trace_add("write", self._chart_colors_changed)
        self.draw_button = self._button(viz_page, "生成图表", self.draw_chart, rule="chart_draw", primary=True)
        stack(self.draw_button, pady=8)
        self.multi_views = MultiViewController(self, viz_page)
        stack(ttk.Label(viz_page, text="图表样式（修改后自动预览）", style="Section.TLabel"), pady=(14, 4))
        self.chart_title_var = tk.StringVar()
        self.chart_xlabel_var = tk.StringVar()
        self.chart_ylabel_var = tk.StringVar()
        self.axis_style_widgets = []
        for label, variable in (("标题", self.chart_title_var), ("X 轴名称", self.chart_xlabel_var), ("Y 轴名称", self.chart_ylabel_var)):
            label_widget = stack(ttk.Label(viz_page, text=label, style="Muted.TLabel"), pady=(4, 0))
            entry = ttk.Entry(viz_page, textvariable=variable)
            stack(entry, pady=(2, 0))
            if variable is not self.chart_title_var: self.axis_style_widgets.extend((label_widget, entry))
            self.controls.append((entry, "data", "normal"))
            variable.trace_add("write", lambda *_: self._schedule_chart_preview())
        dpi_row = ttk.Frame(viz_page)
        stack(dpi_row, pady=(6, 0))
        inline(ttk.Label(dpi_row, text="导出 DPI"))
        self.chart_dpi_var = tk.StringVar(value="300")
        self.chart_dpi = ttk.Spinbox(dpi_row, from_=72, to=1200, increment=50, textvariable=self.chart_dpi_var, width=8)
        inline(self.chart_dpi)
        self.controls.append((self.chart_dpi, "figure", "normal"))
        stack(ttk.Label(viz_page, text="分类图按数量统计，最多展示 15 类；\n其余合并，缺失值不计入分类占比。", style="Muted.TLabel", wraplength=px(280)), pady=8)
        # 所有表单行建完再隐藏动态行，避免 stack 复用被 grid_remove 排除的最后一行。
        self.bubble_options.grid_remove()
        self.multi_options.grid_remove()
        self.word_options.grid_remove()

        self.right = right = ttk.Frame(body, style="Workspace.TFrame", padding=(px(20), 0, 0, 0))
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.tabs = ttk.Notebook(right)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        self.preview_tab = ttk.Frame(self.tabs, padding=(0, px(12), 0, 0))
        self.model_tab = ttk.Frame(self.tabs, padding=(0, px(12), 0, 0))
        self.advanced_tab = ttk.Frame(self.tabs, padding=(0, px(12), 0, 0))
        self.advanced_tab.grid_propagate(False)
        self.optimization_tab = ttk.Frame(self.tabs, padding=px(12))
        for panel, text in ((self.preview_tab, "数据预览"), (self.model_tab, "智能建模"),
                            (self.advanced_tab, "高级算法"), (self.optimization_tab, "辅助优化")):
            self.tabs.add(panel, text=text)
        self.preview_tab.columnconfigure(0, weight=1)
        self.preview_tab.rowconfigure(0, weight=0)
        self.preview_tab.rowconfigure(1, weight=1, minsize=px(120))
        self.preview_heading = preview_heading = ttk.Frame(self.preview_tab)
        preview_heading.grid(row=0, column=0, sticky="ew", pady=(0, px(8)))
        preview_heading.columnconfigure(0, weight=1)
        preview_heading.columnconfigure(1, weight=0)
        ttk.Label(preview_heading, text="数据预览 · 分析使用完整数据", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        preview_tools = ttk.Frame(preview_heading)
        preview_tools.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(4), 0))
        ttk.Label(preview_tools, text="预览范围").grid(row=0, column=0, padx=(0, px(5)))
        self.preview_range_var = tk.StringVar(value="前10行")
        self.preview_range_combo = ttk.Combobox(preview_tools, textvariable=self.preview_range_var,
                                                values=["前10行", "前50行", "前100行", "全部", "自定义"],
                                                state="readonly", width=9)
        self.preview_range_combo.grid(row=0, column=1)
        self.preview_custom_var = tk.StringVar(value="200")
        self.preview_custom_entry = ttk.Entry(preview_tools, textvariable=self.preview_custom_var, width=6)
        self.preview_custom_entry.grid(row=0, column=2, padx=(px(5), px(10)))
        ttk.Label(preview_tools, text="行").grid(row=0, column=3, padx=(0, px(10)))
        ttk.Label(preview_tools, text="查找").grid(row=0, column=4, padx=(0, px(5)))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(preview_tools, textvariable=self.search_var, width=15)
        self.search_entry.grid(row=0, column=5)
        self.search_button = ttk.Button(preview_tools, text="查找", command=lambda: self.guard(self.search_global), style="Secondary.TButton")
        self.search_button.grid(row=0, column=6, padx=(px(5), 0))
        self.search_entry.bind("<Return>", lambda _event: self.guard(self.search_global))
        self.add_tooltip(self.search_button, "在当前数据全部行中后台查找关键词，命中后定位并高亮预览行")
        self.preview_range_var.trace_add("write", lambda *_: self._refresh_preview_only())
        self.preview_custom_var.trace_add("write", lambda *_: self._refresh_preview_only())
        self.header_actions = ttk.Frame(preview_heading)
        self.header_actions.grid(row=2, column=0, sticky="w", pady=(px(4), 0))
        alignment_tools = ttk.Frame(preview_heading)
        alignment_tools.grid(row=3, column=0, columnspan=2, sticky="w", pady=(px(4), 0))
        ttk.Label(alignment_tools, text="表格对齐").grid(row=0, column=0, padx=(0, px(8)))
        self.alignment_var = tk.StringVar(value="按列类型")
        self.alignment_combo = ttk.Combobox(alignment_tools, textvariable=self.alignment_var,
            values=["按列类型", "全局居中", "全局靠左", "全局靠右"], state="readonly", width=14)
        self.alignment_combo.grid(row=0, column=1)
        self.alignment_combo.bind("<<ComboboxSelected>>", lambda _event: self._alignment_changed())
        self.custom_header_button = self._button(self.header_actions, "自定义汉化", self.custom_headers, rule="data")
        inline(self.custom_header_button)
        self.restore_header_button = self._button(self.header_actions, "恢复原文", self.restore_headers, rule="data")
        inline(self.restore_header_button, padx=(px(6), 0))
        self.filter_button = self._button(self.header_actions, "条件过滤", self.open_filter, rule="data")
        inline(self.filter_button, padx=(px(6), 0))
        self.clear_filter_button = self._button(self.header_actions, "清空筛选", self.clear_filters, rule="data")
        inline(self.clear_filter_button, padx=(px(6), 0))
        self.preview_tabs = ttk.Notebook(self.preview_tab)
        self.preview_tabs.grid(row=1, column=0, sticky="nsew")
        self.preview_data_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.schema_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.chart_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.log_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.text_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        for panel, text in ((self.preview_data_tab, "前 10 行"), (self.schema_tab, "字段与缺失"),
                            (self.chart_tab, "图表预览"), (self.text_tab, "词频分析"), (self.log_tab, "操作记录")):
            self.preview_tabs.add(panel, text=text)
        self.data_tree = self._tree(self.preview_data_tab)
        self.preview_interactions = PreviewInteractions(self, self.data_tree)
        self.preview_navigation = PreviewNavigation(self, self.preview_data_tab)
        self.preview_navigation.bar.grid_configure(row=1, column=0, columnspan=1)
        self.preview_data_tab.rowconfigure(1, weight=0)
        self.schema_tree = self._tree(self.schema_tab)
        ttk.Label(self.text_tab, text="词频预览前 100 项；完整词频可在可视化页导出。", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        text_holder = ttk.Frame(self.text_tab); text_holder.grid(row=1, column=0, sticky="nsew")
        self.text_tab.columnconfigure(0, weight=1); self.text_tab.rowconfigure(1, weight=1)
        self.frequency_tree = self._tree(text_holder)
        self.data_tree.bind("<Double-1>", self._header_double_click, add=True)
        self.chart_tab.columnconfigure(0, weight=1)
        self.chart_tab.rowconfigure(0, weight=0)
        self.chart_tab.rowconfigure(1, weight=1)
        self.multi_views.attach_chart_bar(self.chart_tab)
        self.chart_empty = ttk.Label(self.chart_tab, text="选择图表类型和字段，然后点击「生成图表」。", style="Muted.TLabel", anchor="center")
        self.chart_empty.grid(row=1, column=0, sticky="nsew")
        self.preview_tabs.bind("<<NotebookTabChanged>>", self._preview_tab_changed, add=True)
        self.log_tab.columnconfigure(0, weight=1)
        self.log_tab.rowconfigure(0, weight=1)
        self.log = tk.Text(self.log_tab, wrap="word", state="disabled", bg=self.colors["canvas"], fg=self.colors["ink"],
                           relief="flat", padx=px(16), pady=px(16), font=(self.font, -px(14)))
        self.log.grid(row=0, column=0, sticky="nsew")
        self.model_panel = ModelPanel(self, self.model_tab)
        self.advanced_panel = AdvancedAlgorithmsPanel(self, self.advanced_tab)
        self._optimization_loading = ttk.Label(self.optimization_tab, text="Loading · 首次进入时加载辅助优化…", style="Muted.TLabel", anchor="center")
        self._optimization_loading.grid(row=0, column=0, sticky="nsew")
        self.tabs.bind("<<NotebookTabChanged>>", self._optimization_selected, add=True)
        self.missing_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.missing_tab, text="缺失诊断")
        self.missing_panel = MissingPanel(self, self.missing_tab)
        self._preview_window = None
        self.root.bind("<Control-f>", lambda _event: self._focus_search(), add=True)
        footer = ttk.Frame(self.workbench_frame, padding=(px(24), px(6)), style="Status.TFrame")
        footer.grid(row=4, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value="就绪  |  所有处理在本地完成")
        status_surface = ttk.Frame(footer, style="Status.TFrame")
        status_surface.grid(row=0, column=0, sticky="ew")
        status_surface.columnconfigure(0, weight=1)
        ttk.Label(status_surface, textvariable=self.status_var, style="Status.TLabel").grid(row=0, column=0, sticky="ew")
        self.update_badge = ttk.Button(status_surface, text="", style="Update.TButton", command=self.open_settings)
        self.update_badge.grid(row=0, column=1, sticky="e")
        self.update_badge.grid_remove()
        self.cancel_task_button = ttk.Button(footer, text="取消任务", command=self.cancel_task)
        self.cancel_task_button.grid(row=0, column=3, padx=(px(8), 0)); self.cancel_task_button.grid_remove()
        self.task_progress_var = tk.StringVar()
        ttk.Label(footer, textvariable=self.task_progress_var, style="Status.TLabel").grid(row=0, column=2, padx=px(8))
        self.spinner = ttk.Progressbar(footer, mode="indeterminate", length=px(100))
        self.spinner.grid(row=0, column=1, sticky="e")
        self.spinner.grid_remove()
        self.guide_var = tk.StringVar()
        self.guide_banner = ttk.Frame(footer, style="Status.TFrame")
        self.guide_banner.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.guide_banner.columnconfigure(0, weight=1)
        guide_label = ttk.Label(self.guide_banner, textvariable=self.guide_var, style="Status.TLabel", wraplength=px(800))
        guide_label.grid(row=0, column=0, sticky="ew")
        ttk.Button(self.guide_banner, text="结束引导", command=self.end_tutorial, style="Secondary.TButton").grid(row=0, column=1, sticky="e")
        self.guide_banner.bind("<Configure>", lambda e: guide_label.configure(wraplength=max(px(400), e.width-px(160))))
        self.guide_banner.grid_remove()

    def _build_optimization_tab(self):
        panel = self.optimization_tab
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        panel.rowconfigure(3, weight=1)
        heading = ttk.Frame(panel)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, self.px(8)))
        heading.columnconfigure(0, weight=1)
        ttk.Label(heading, text="清洗前后质量对比", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self._button(heading, "导出清洗日志", self.export_clean_log, rule="log").grid(row=0, column=1, sticky="e")
        quality_holder = ttk.Frame(panel)
        quality_holder.grid(row=1, column=0, sticky="nsew")
        self._quality_compare_tree = self._tree(quality_holder)
        log_head = ttk.Frame(panel)
        log_head.grid(row=2, column=0, sticky="ew", pady=(self.px(16), self.px(8)))
        log_head.columnconfigure(0, weight=1)
        ttk.Label(log_head, text="清洗操作日志", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self._button(log_head, "导出评估结果", self.export_model_metrics, rule="model_result").grid(row=0, column=1, sticky="e")
        log_holder = ttk.Frame(panel)
        log_holder.grid(row=3, column=0, sticky="nsew")
        self._operation_tree = self._tree(log_holder)

    def export_model_metrics(self):
        self.model_panel.export_metrics()

    @staticmethod
    def _section(parent, text):
        stack(ttk.Separator(parent), pady=12)
        stack(ttk.Label(parent, text=text, style="Section.TLabel"))

    def _tree(self, parent):
        frame = ttk.Frame(parent)
        # TXT 对话框保留自己的布局；主工作台与建模区统一使用 Grid。
        if parent.pack_slaves():
            frame.pack(fill="both", expand=True)
        else:
            parent.columnconfigure(0, weight=1)
            parent.rowconfigure(0, weight=1)
            frame.grid(row=0, column=0, sticky="nsew")
        tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        table_column_guides(tree, lambda: self.colors, self.px)
        v = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        h = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        def scroll_columns(*args):
            h.set(*args)
            tree.refresh_guides()
        tree.configure(yscrollcommand=v.set, xscrollcommand=scroll_columns)
        tree.grid(row=0, column=0, sticky="nsew")
        v.grid(row=0, column=1, sticky="ns")
        h.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        empty = ttk.Frame(frame)
        empty.grid(row=0, column=0, sticky="nsew")
        empty.columnconfigure(0, weight=1)
        empty.rowconfigure(0, weight=1)
        message = "请导入数据以开始分析" if parent is self.preview_data_tab else "暂无结果，完成对应操作后将在这里显示"
        ttk.Label(empty, text=message, style="Muted.TLabel", anchor="center").grid(row=0, column=0, sticky="nsew")
        if parent is self.preview_data_tab:
            ttk.Button(empty, text="选择数据文件", command=self.import_file, style="Primary.TButton").grid(row=1, column=0, pady=self.px(16))
            ttk.Label(empty, text="也可以直接拖入 CSV / Excel；多个文件进入合并配置。", style="Muted.TLabel").grid(row=2, column=0, pady=self.px(8))
        tree.empty_state = empty
        return tree

    def _fill_tree(self, tree, frame, *, source_start=0, source_positions=None):
        preview = getattr(self, "preview_interactions", None) if tree is getattr(self, "data_tree", None) else None
        if preview is not None:
            preview.begin_render()
        frame = frame.head(MAX_PREVIEW_ROWS)
        tree.delete(*tree.get_children())
        ids = [f"c{i}" for i in range(len(frame.columns))]
        tree.configure(displaycolumns='#all')
        tree.configure(columns=ids)
        font = tkfont.Font(root=self.root, family=self.font, size=-self.px(14))
        for ident, column in zip(ids, frame.columns):
            tree.heading(ident, text=str(column), anchor="center")
            # 采样用于显示，不改变 DataFrame；长文本限制宽度，剩余列宽随容器分配。
            sample = [str(column)] + [str(v)[:80] for v in frame[column].head(40)]
            measured = max(font.measure(value) for value in sample) + self.px(32)
            width = max(self.px(100), min(self.px(300), measured))
            numeric_column = is_numeric_dtype(frame[column]) and not is_bool_dtype(frame[column])
            tree.column(ident, width=max(width, self.px(130)), minwidth=self.px(110), stretch=True,
                        anchor="e" if numeric_column else "w")
        for i, row in enumerate(frame.itertuples(index=False, name=None)):
            # 仅显示层加留白；数值右对齐时与下一列文本仍有稳定间距。
            values = ["  "+("（缺失）" if pd.isna(v) else str(v)[:200])+"  " for v in row]
            tree.insert("", "end", values=values, tags=("even" if i % 2 == 0 else "odd",))
        if preview is not None and self.session.current is not None:
            preview.finish_render(self.session.current, source_start)
            if source_positions is not None:
                preview.row_positions = dict(zip(tree.get_children(), map(int, source_positions)))
        tree.tag_configure("odd", background=self.colors["surface"])
        tree.tag_configure("even", background=self.colors["canvas"])
        if hasattr(tree, "refresh_guides"): tree.refresh_guides()
        if hasattr(tree, "empty_state"):
            if len(frame):
                tree.empty_state.grid_remove()
            else:
                tree.empty_state.grid()

    def _preview_status(self, prefix):
        frame = self.session.current
        if frame is not None and len(frame) > MAX_PREVIEW_ROWS:
            return prefix + " | 每页最多 1000 行，可翻页浏览全部数据，不影响后续计算"
        return prefix

    def _alignment_changed(self):
        self.preview_interactions.set_alignment(self.alignment_var.get())
        self.status_var.set("表格对齐已更新：" + self.alignment_var.get())

    def _refresh_preview_only(self):
        if not hasattr(self, "data_tree") or self.session.current is None: return
        if self._preview_after is not None:
            self.root.after_cancel(self._preview_after)
            self._preview_after = None
        try:
            limit = preview_limit(self.preview_range_var.get(), self.preview_custom_var.get())
        except ValueError as exc:
            self.preview_custom_entry.state(["invalid"])
            self.status_var.set(str(exc))
            return
        self.preview_custom_entry.state(["!invalid"])
        self.preview_custom_entry.configure(state="normal" if self.preview_range_var.get() == "自定义" else "disabled")
        self.preview_navigation.render()

    def _preview_tab_changed(self, _event=None):
        self.mark_workspace_tabs(self.preview_tabs)
        # Table tools have no action on a chart. Give multi-view grids the whole
        # result height; selecting the data tab restores all controls unchanged.
        if self.preview_tabs.select() == str(self.chart_tab):
            self.preview_heading.grid_remove()
        else:
            self.preview_heading.grid()

    def _focus_search(self):
        self.show_workbench()
        self.tabs.select(self.preview_tab)
        self.preview_tabs.select(self.preview_data_tab)
        self.search_entry.focus_set()
        self.search_entry.selection_range(0, "end")
        self.status_var.set("查找当前全部数据；输入关键词后按 Enter，再次查找定位下一个匹配")
        return "break"

    def search_global(self):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        keyword = self.search_var.get().strip()
        if not keyword:
            raise ValueError("请输入查找关键词。")
        if keyword == self._search_keyword and len(self._search_positions):
            return self._show_search_match()
        frame = self.session.current
        def finish(positions):
            self._search_keyword = keyword
            self._search_positions = positions
            self._search_index = -1
            if not len(positions):
                self._refresh_preview_only()
                return "查找完成，未找到匹配内容"
            return self._show_search_match()
        self.run_job("全局查找 · Loading", lambda: find_rows(frame, keyword), finish)

    def _show_search_match(self):
        self._search_index = (self._search_index + 1) % len(self._search_positions)
        position = int(self._search_positions[self._search_index])
        self.preview_navigation.show_match(position)
        self.tabs.select(self.preview_tab)
        self.preview_tabs.select(self.preview_data_tab)
        start, end = self._preview_window
        message = f"找到 {len(self._search_positions):,} 行；当前 {self._search_index+1}/{len(self._search_positions)}，原数据第 {position+1:,} 行（窗口 {start+1:,}–{end:,}）"
        self.status_var.set(message)
        return message

    def open_multivalue_dialog(self):
        if self.session.current is None: raise ValueError("请先导入数据。")
        win = tk.Toplevel(self.root)
        win.title("多值字段拆分")
        win.transient(self.root)
        panel = ttk.Frame(win, padding=self.px(24))
        panel.grid(sticky="nsew")
        ttk.Label(panel, text="多值字段拆分", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(panel, text="每个值拆为一行，其他字段复制保留；可撤销上一步。", style="Muted.TLabel").grid(row=1, column=0, columnspan=2, pady=12)
        self.split_column_var = tk.StringVar(value=str(self.session.current.columns[0]))
        self.split_delimiter_var = tk.StringVar(value=",")
        self.split_brackets_var = tk.BooleanVar(value=True)
        ttk.Label(panel, text="多值字段").grid(row=2, column=0, sticky="w")
        ttk.Combobox(panel, textvariable=self.split_column_var, values=list(self.session.current.columns), state="readonly").grid(row=2, column=1, pady=6)
        ttk.Label(panel, text="分隔符").grid(row=3, column=0, sticky="w")
        ttk.Entry(panel, textvariable=self.split_delimiter_var).grid(row=3, column=1, pady=6)
        ttk.Checkbutton(panel, text="去除外层括号及每个值的引号", variable=self.split_brackets_var).grid(row=4, column=0, columnspan=2, pady=10)
        def accept():
            if self.busy: return
            column, delimiter, brackets = self.split_column_var.get(), self.split_delimiter_var.get(), self.split_brackets_var.get()
            if not delimiter:
                self.error(ValueError("分隔符不能为空。")); return
            win.destroy()
            self._apply("多值字段拆分：" + column,
                        lambda frame: cleaner.explode_multivalue_column(frame, column, delimiter, brackets),
                        operation_type="多值字段拆分", fields=[column],
                        parameters={"分隔符": delimiter, "去除括号/引号": brackets})
        self.split_confirm_button = ttk.Button(panel, text="确认拆分", command=accept, style="Primary.TButton")
        self.split_confirm_button.grid(row=5, column=1, sticky="e", pady=(12, 0))
        ttk.Button(panel, text="取消", command=win.destroy).grid(row=5, column=0, sticky="w", pady=(12, 0))
        self._apply_native_theme(win)
        win.grab_set()
        self.split_window = win

    def _sync_controls(self):
        data = self.session.current is not None
        rules = {"always": True, "data": data, "undo": self.session.previous is not None,
                 "figure": self.figure is not None, "custom": data and self.missing_var.get() == "自定义填充",
                 "chart_x": data and CHART_TYPES[self.kind_var.get()] not in MULTI_KINDS | {"wordcloud", "multi_box", "multi_hist", "kmeans_eval"},
                 "wordcloud": data and CHART_TYPES[self.kind_var.get()] == "wordcloud" and bool(text_columns(self.session.current)),
                 "text_result": self.text_analysis is not None,
                 "chart_draw": data and (CHART_TYPES[self.kind_var.get()] != "wordcloud" or bool(text_columns(self.session.current))),
                 "chart_y": data and CHART_TYPES[self.kind_var.get()] in Y_KINDS,
                 "hue": data and (CHART_TYPES[self.kind_var.get()] in HUE_KINDS or CHART_TYPES[self.kind_var.get()] in {"multi_box", "multi_hist"}),
                 "aggregate": data and CHART_TYPES[self.kind_var.get()] in OPTIONAL_Y | {"line", "area", "step", "stem", "multi_y"},
                 "bubble": data and self.kind_var.get() == "气泡图",
                 "log": bool(self.session.operation_records),
                 "model_result": self.model_panel.result is not None if hasattr(self, "model_panel") else False}
        if hasattr(self, "shell_actions"): self.sync_shell_commands()
        if hasattr(self, "search_button"):
            for widget in (self.search_button, self.search_entry):
                widget.configure(state="disabled" if self.busy or not data else "normal")
            self.preview_range_combo.configure(state="disabled" if self.busy else "readonly")
            self.preview_custom_entry.configure(state="disabled" if self.busy or self.preview_range_var.get() != "自定义" else "normal")
        for widget, rule, normal in self.controls:
            widget.configure(state=normal if rules.get(rule, False) and not self.busy else "disabled")
        if hasattr(self, "viz_features"):
            self.viz_features.configure(state="normal" if data and not self.busy else "disabled")
            for button in (self.viz_all_button, self.viz_clear_button):
                button.configure(state="normal" if data and not self.busy else "disabled")
        if hasattr(self, "model_panel"):
            self.model_panel.sync()
        if hasattr(self, "advanced_panel"):
            self.advanced_panel.sync()
        if hasattr(self, "missing_panel"): self.missing_panel.sync()
        if hasattr(self, "pivot_panel"): self.pivot_panel.sync()
        if hasattr(self, "multi_views"): self.multi_views.sync()
        if self.batch_dialog is not None and self.batch_dialog.win.winfo_exists(): self.batch_dialog.sync()
        if self.database_dialog is not None and self.database_dialog.win.winfo_exists(): self.database_dialog.sync()
        if hasattr(self, "preview_navigation"):
            for w in (self.preview_navigation.entry, self.preview_navigation.columns_button): w.configure(state="disabled" if self.busy or not data else "normal")



    def error(self, exc):
        from src.ui.friendly_errors import friendly_error,log_exception
        log_exception(exc,self.user_directory)
        self.last_error_details=f"{type(exc).__name__}: {exc}"
        explanation=friendly_error(exc)
        self.status_var.set("操作失败：" + explanation)
        messagebox.showerror("操作未完成", explanation, parent=self.root)

    def guard(self, action):
        if self.busy:
            return
        try:
            action()
        except Exception as exc:
            self.error(exc)

    def _selected(self):
        values = [self.fields.get(i) for i in self.fields.curselection()]
        if not values:
            raise ValueError("请先在参数窗格选择至少一个目标分析字段。")
        return values

    def select_numeric(self):
        self.fields.selection_clear(0, "end")
        if self.session.current is not None:
            for i, c in enumerate(self.session.current):
                if is_numeric_dtype(self.session.current[c]) and not is_bool_dtype(self.session.current[c]):
                    self.fields.selection_set(i)

    def _discard_chart(self):
        if self._chart_preview_after is not None:
            self.root.after_cancel(self._chart_preview_after)
            self._chart_preview_after = None
        if self.canvas:
            # Figure.clear 会通知工具栏，必须在销毁 Tk 控件前执行。
            cached = hasattr(self, "multi_views") and self.multi_views.owns(self.figure)
            if not cached: self.figure.clear()
            # draw_idle 由 Tk after_idle 调度；在销毁控件前用公开 API 完成待绘制任务。
            # 否则测试/程序快速退出时 Tcl 仍可能调用已经删除的 idle_draw 命令。
            self.canvas.get_tk_widget().update_idletasks()
            self.toolbar.destroy()
            self.canvas.get_tk_widget().destroy()
            if cached: FigureCanvasAgg(self.figure)
        self.canvas = self.figure = self.toolbar = None
        self.text_analysis = None
        if hasattr(self, "frequency_tree"): self._fill_tree(self.frequency_tree, pd.DataFrame(columns=["词语", "词频"]))
        self.chart_empty.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        frame = self.session.current
        if frame is None:
            return
        # 兼容第三方入口/撤销后直接刷新；大表不能回退到主线程全量统计。
        if len(frame) > 5000 and self._prepared_summary is None:
            def ready(summary):
                self._prepared_summary = summary
                self.refresh()
            self.run_job("刷新数据概览 · Loading", lambda: prepare_summary(frame), ready)
            return
        if hasattr(self, "multi_views"): self.multi_views.invalidate()
        if hasattr(self, "missing_panel"): self.missing_panel.invalidate()
        # Listbox 在 disabled 状态下连程序插入也忽略；提交成功后先恢复状态再刷新。
        self._sync_controls()
        selected = {self.fields.get(i) for i in self.fields.curselection()}
        self.fields.delete(0, "end")
        for c in frame:
            self.fields.insert("end", c)
        for i, c in enumerate(frame):
            if c in selected:
                self.fields.selection_set(i)
        if not self.fields.curselection() and len(frame.columns):
            self.select_numeric()
            if not self.fields.curselection():
                self.fields.selection_set(0)
        self._search_positions = []
        self._search_keyword = None
        self._preview_window = None
        self._refresh_preview_only()
        stats, missing, missing_rows = self._prepared_summary or prepare_summary(frame)
        self._prepared_summary = None
        self._fill_tree(self.schema_tree, stats)
        total = frame.size
        ratio = missing / total if total else 0
        self.summary_var.set(f"{len(frame):,} 行 × {len(frame.columns)} 字段   |   缺失 {missing:,} 项")
        source = Path(self.session.source).name
        self.quality_var.set(f"{source[:52]}  |  缺失比例 {ratio:.1%}  |  含缺失行 {missing_rows}")
        self.quality_bar["value"] = ratio * 100
        cols = list(frame.columns)
        numeric = [c for c in cols if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
        for combo in (self.x_combo, self.y_combo, self.size_combo):
            combo.configure(values=cols)
        self.hue_combo.configure(values=[""] + cols)
        self.viz_features.set_fields(cols, selected=numeric, reasons=field_reasons(frame, self.kind_var.get(), "features"))
        if self.x_var.get() not in cols:
            self.x_var.set((numeric or cols or [""])[0])
        if self.y_var.get() not in cols and not (self.y_var.get() == "" and CHART_TYPES[self.kind_var.get()] in OPTIONAL_Y):
            self.y_var.set((numeric[1:] or numeric or cols or [""])[0])
        if self.size_var.get() not in cols:
            self.size_var.set((numeric[2:] or numeric or cols or [""])[0])
        if self.hue_var.get() not in cols:
            self.hue_var.set("")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("end", "\n\n".join(self.session.history))
        self.log.configure(state="disabled")
        if self._optimization_ready:
            self._ensure_optimization()
        self._discard_chart()
        self._update_chart_fields()
        if hasattr(self, "model_panel"):
            self.model_panel.refresh()
        self._sync_controls()
        self.schedule_checkpoint()

    def _loaded(self, frame, source, after_load=None):
        self.end_tutorial()
        def present(summary=None):
            if self.persistent and Path(source).is_file():self.workspace.add_recent(source)
            if after_load is not None:
                completion = after_load()
            else:
                completion = "导入数据完成"
            self._prepared_summary = summary
            self.refresh()
            self.tabs.select(self.preview_tab)
            return self._preview_status(completion)
        if len(frame) > 5000:
            def work():
                self.session.load(frame, source)
                return prepare_summary(self.session.current)
            self.run_job("整理数据与缺失概览 · Loading", work, present)
            return
        self.session.load(frame, source)
        return present()

    def load_path(self, path, sheet_name=0):
        def work():
            frame = read_file(path, sheet_name=sheet_name)
            self.session.load(frame, str(path))
            return prepare_summary(self.session.current)
        def finish(summary):
            self.end_tutorial()
            self._prepared_summary = summary
            self.refresh()
            self.tabs.select(self.preview_tab)
            if self.persistent:self.workspace.add_recent(path,sheet_name)
            return self._preview_status("导入数据完成")
        self.run_job("导入数据 · Loading", work, finish)

    def import_dropped(self, paths):
        paths = validate_drop_paths(paths)
        if self.busy: raise ValueError("当前任务仍在处理，请稍后拖入文件。")
        self.show_workbench()
        if len(paths) > 1:
            from src.core.file_converter import inspect_batch_files
            self.run_job("检查拖入的批量文件", lambda: inspect_batch_files(paths),
                         lambda inspection: setattr(self, "batch_dialog", BatchImportDialog(self, inspection)))
        elif paths[0].suffix.lower() in {".xlsx", ".xls"}:
            path = paths[0]
            self.run_job("读取拖入的工作表", lambda: excel_sheets(path), lambda names:self._choose_sheet(path,names))
        else: self.load_path(paths[0])

    def import_file(self):
        path = filedialog.askopenfilename(parent=self.root, title="打开本地表格", filetypes=[("数据文件", "*.csv *.xlsx *.xls"), ("CSV", "*.csv"), ("Excel", "*.xlsx *.xls")])
        if not path:
            return
        if Path(path).suffix.lower() in {".xlsx", ".xls"}:
            self.run_job("读取工作表列表", lambda: excel_sheets(path), lambda names: self._choose_sheet(path, names))
        else:
            self.load_path(path)

    def import_batch(self):
        if self.batch_dialog is not None and self.batch_dialog.win.winfo_exists():
            self.batch_dialog.win.lift();return
        paths = filedialog.askopenfilenames(parent=self.root,title="批量选择 CSV / Excel（至少两个）",
                                          filetypes=[("数据文件","*.csv *.xlsx *.xls"),("CSV","*.csv"),("Excel","*.xlsx *.xls")])
        if not paths:return
        from src.core.file_converter import inspect_batch_files
        def success(inspection):
            self.batch_dialog = BatchImportDialog(self,inspection)
        self.run_job("检查批量导入文件",lambda:inspect_batch_files(paths),success)

    def open_database(self):
        if self.database_dialog is not None and self.database_dialog.win.winfo_exists():
            self.database_dialog.win.lift();return
        self.database_dialog = DatabaseDialog(self)

    def _choose_sheet(self, path, names):
        if not names:
            raise ValueError("Excel 文件没有工作表。")
        win = tk.Toplevel(self.root)
        self._apply_native_theme(win)
        win.title("选择工作表")
        win.transient(self.root)
        panel = ttk.Frame(win, padding=24)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="选择要导入的工作表").pack(anchor="w", pady=(0, 8))
        selected = tk.StringVar(value=names[0])
        ttk.Combobox(panel, values=names, textvariable=selected, state="readonly", width=32).pack(fill="x")
        def accept():
            sheet = selected.get()
            win.destroy()
            self.load_path(path, sheet)
        ttk.Button(panel, text="导入工作表", command=accept, style="Primary.TButton").pack(fill="x", pady=(16, 0))
        win.grab_set()

    def load_sample(self):
        self.load_path(EXAMPLES_DIR / "iris.csv")

    def export_current(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="导出当前完整数据", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")])
        if path:
            frame = self.session.current
            self.run_job("导出数据", lambda: export_data(frame, path), lambda _: None)

    def _apply(self, label, operation, *, operation_type=None, fields=(), parameters=None):
        frame = self.session.current
        def work():
            result = operation(frame)
            self.session.commit(result, label, operation_type=operation_type, fields=fields, parameters=parameters)
            return prepare_summary(self.session.current)
        def success(summary):
            self._prepared_summary = summary
            self.refresh()
            return self._preview_status(label + "完成")
        self.run_job(label, work, success)

    def clean_missing(self):
        def action():
            cols = self._selected()
            name = self.missing_var.get()
            strategy = {"删除缺失行": "drop", "均值填充": "mean", "中位数填充": "median", "众数填充": "mode", "自定义填充": "custom"}[name]
            value = self.custom_var.get()
            if strategy == "custom" and not value.strip():
                raise ValueError("请输入自定义填充值。")
            self._apply(name + "：" + ", ".join(cols), lambda f: cleaner.handle_missing(f, strategy, cols, value),
                        operation_type="缺失值处理", fields=cols, parameters={"策略": strategy, "自定义值": value if strategy == "custom" else ""})
        self.guard(action)

    def _outlier_options(self):
        return self._selected(), "iqr" if self.outlier_var.get() == "箱线图法" else "3sigma"

    def inspect_outliers(self):
        def action():
            cols, method = self._outlier_options()
            frame = self.session.current
            def success(mask):
                text = f"共识别 {int(mask.any(axis=1).sum())} 行异常值。\n" + "\n".join(f"{c}：{int(mask[c].sum())} 项" for c in mask)
                messagebox.showinfo("异常值识别结果", text + "\n\n尚未修改数据。", parent=self.root)
            self.run_job("识别异常值", lambda: cleaner.detect_outliers(frame, cols, method), success)
        self.guard(action)

    def clean_outliers(self):
        def action():
            cols, method = self._outlier_options()
            operation = "drop" if self.outlier_action_var.get() == "删除异常行" else "median"
            self._apply(f"{self.outlier_var.get()} / {self.outlier_action_var.get()}：{', '.join(cols)}",
                        lambda f: cleaner.handle_outliers(f, cols, method, operation),
                        operation_type="异常值处理", fields=cols,
                        parameters={"方法": method, "操作": operation})
        self.guard(action)

    def _feature_dialog(self, title, fields, accept):
        """Small non-blocking configuration view shared by feature engineering actions."""
        if not fields:
            raise ValueError("当前数据没有符合条件的字段。")
        win = tk.Toplevel(self.root); win.title(title); win.transient(self.root)
        panel = ttk.Frame(win, padding=self.px(18)); panel.grid(sticky="nsew"); panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text=title, style="Section.TLabel").grid(row=0, column=0, sticky="w")
        selected = tk.StringVar(value=str(fields[0]))
        ttk.Label(panel, text="字段").grid(row=1, column=0, sticky="w", pady=(12, 3))
        combo = ttk.Combobox(panel, values=list(fields), textvariable=selected, state="readonly", width=32)
        combo.grid(row=2, column=0, sticky="ew")
        ttk.Label(panel, text="新列名（可留空使用默认名称）").grid(row=3, column=0, sticky="w", pady=(10, 3))
        output = tk.StringVar(); ttk.Entry(panel, textvariable=output).grid(row=4, column=0, sticky="ew")
        buttons = ttk.Frame(panel); buttons.grid(row=5, column=0, sticky="ew", pady=(14, 0)); buttons.columnconfigure(0, weight=1)
        ttk.Button(buttons, text="取消", command=win.destroy).grid(row=0, column=0, sticky="w")
        ttk.Button(buttons, text="生成", style="Primary.TButton", command=lambda: (win.destroy(), accept(selected.get(), output.get().strip() or None))).grid(row=0, column=1, sticky="e")
        self._apply_native_theme(win); win.grab_set()
        return win

    def open_binning_dialog(self):
        frame = self.session.current
        if frame is None: raise ValueError("请先导入数据。")
        cols = [c for c in frame if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
        def accept(column, output):
            bins = tk.StringVar(value="5")
            # use a compact second dialog so invalid numeric input is caught before background work
            win = tk.Toplevel(self.root); win.title("连续值分箱参数"); win.transient(self.root)
            p = ttk.Frame(win, padding=self.px(18)); p.grid(sticky="nsew")
            ttk.Label(p, text=f"{column} · 分箱数量（2–100）").grid(row=0, column=0, sticky="w")
            ttk.Spinbox(p, from_=2, to=100, textvariable=bins, width=8).grid(row=1, column=0, sticky="w", pady=8)
            interval = tk.BooleanVar(value=True); ttk.Checkbutton(p, text="使用区间标签", variable=interval).grid(row=2, column=0, sticky="w")
            def go():
                try: count = int(bins.get())
                except ValueError: self.error(ValueError("分箱数量必须是整数。")); return
                win.destroy()
                self._apply(f"连续值分箱：{column}", lambda f: cleaner.bin_numeric_column(f, column, count, interval.get(), output),
                            operation_type="特征工程/连续值分箱", fields=[column], parameters={"分箱数量": count, "区间标签": interval.get(), "新列": output})
            ttk.Button(p, text="确认", style="Primary.TButton", command=go).grid(row=3, column=0, sticky="e")
            self._apply_native_theme(win); win.grab_set()
        self._feature_dialog("连续值分箱", cols, accept)

    def open_cross_dialog(self):
        frame = self.session.current
        if frame is None: raise ValueError("请先导入数据。")
        cols = [c for c in frame if not (is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c]))]
        if len(cols) < 2: raise ValueError("特征交叉至少需要两个分类字段。")
        win = tk.Toplevel(self.root); win.title("特征交叉"); win.transient(self.root)
        p = ttk.Frame(win, padding=self.px(18)); p.grid(sticky="nsew"); p.columnconfigure(1, weight=1)
        ttk.Label(p, text="特征交叉", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        first, second, output = tk.StringVar(value=str(cols[0])), tk.StringVar(value=str(cols[1])), tk.StringVar()
        for row, label, var in ((1, "第一分类字段", first), (2, "第二分类字段", second)):
            ttk.Label(p, text=label).grid(row=row, column=0, sticky="w", pady=5)
            ttk.Combobox(p, values=cols, textvariable=var, state="readonly", width=28).grid(row=row, column=1, sticky="ew")
        ttk.Label(p, text="新列名（可留空）").grid(row=3, column=0, sticky="w", pady=5); ttk.Entry(p, textvariable=output).grid(row=3, column=1, sticky="ew")
        def go():
            if first.get() == second.get(): self.error(ValueError("请选择两个不同的分类字段。")); return
            win.destroy(); self._apply(f"特征交叉：{first.get()} × {second.get()}", lambda f: cleaner.cross_categorical_columns(f, first.get(), second.get(), output.get().strip() or None), operation_type="特征工程/特征交叉", fields=[first.get(), second.get()], parameters={"新列": output.get().strip()})
        ttk.Button(p, text="取消", command=win.destroy).grid(row=4, column=0, sticky="w", pady=12); ttk.Button(p, text="生成", style="Primary.TButton", command=go).grid(row=4, column=1, sticky="e", pady=12)
        self._apply_native_theme(win); win.grab_set()

    def deduplicate(self):
        self._apply("整行去重", cleaner.remove_duplicates, operation_type="重复值去重")

    def encode(self):
        def action():
            cols, name = self._selected(), self.encode_var.get()
            if name == "标签编码":
                frame = self.session.current
                def work():
                    result, mapping = cleaner.label_encode(frame, cols)
                    self.session.commit(result, f"标签编码：{mapping!r}；缺失值编码为 -1",
                                        operation_type="数据标准化/编码", fields=cols,
                                        parameters={"方式": name, "映射": mapping, "缺失值编码": -1})
                    return prepare_summary(self.session.current)
                def success(summary):
                    self._prepared_summary = summary
                    self.refresh()
                self.run_job("标签编码", work, success)
            else:
                fn = cleaner.normalize_data if name.startswith("归一化") else cleaner.one_hot_encode
                self._apply(name + "：" + ", ".join(cols), lambda f: fn(f, cols),
                            operation_type="数据标准化/编码", fields=cols, parameters={"方式": name})
        self.guard(action)

    def _restore_data(self, operation, label):
        if self.session.current is not None and len(self.session.current) > 5000:
            def work():
                target_operation = getattr(self.session, operation.__name__) if getattr(operation, "__self__", None) is self._session else operation
                target_operation()
                return prepare_summary(self.session.current)
            def finish(summary):
                self._prepared_summary = summary
                self.refresh()
                return self._preview_status(label)
            self.run_job(label, work, finish)
        else:
            operation()
            self.refresh()
            self.status_var.set(label)

    def undo(self):
        self.guard(lambda: self._restore_data(self.session.undo, "已撤销上一步"))

    def reset(self):
        if messagebox.askyesno("恢复导入数据", "恢复为本次导入时的原始数据？当前清洗结果可通过撤销找回。", parent=self.root):
            self.guard(lambda: self._restore_data(self.session.reset, "已恢复导入数据"))

    def open_composite(self):
        if self.session.current is None: raise ValueError("请先导入数据。")
        from src.ui.composite_dialog import CompositeDialog
        kind = CHART_TYPES[self.kind_var.get()]
        if kind not in {"combo"}: raise ValueError("请先选择组合叠加图。")
        previous = getattr(self, "composite_dialog", None)
        if previous is not None and previous.win.winfo_exists(): previous.close()
        self.composite_dialog = CompositeDialog(self, kind)

    def generate_dashboard(self):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        frame = self.session.current.copy(deep=True)
        theme = "plotly_dark" if self.theme_key in {"ibm_dark", "warm_dark"} else "plotly_white"
        def success(path):
            self.dashboard_path = path
            return "交互看板已生成并打开：" + str(path)
        config={"template":theme}
        if CHART_TYPES[self.kind_var.get()] in SPECIAL_MULTI:
            config["features"]=self.viz_features.selected()
            config["category"]=self.x_var.get() if CHART_TYPES[self.kind_var.get()]=="multi_y" else (self.hue_var.get() or None)
        self.run_job("生成网页交互看板 · Loading", lambda: generate_interactive_dashboard(frame, config), success)

    def open_sentiment_dialog(self):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        from src.core.text_analysis import text_columns
        columns = text_columns(self.session.current)
        if not columns:
            raise ValueError("当前数据没有可分析的文本字段。")
        win = tk.Toplevel(self.root); win.title("中文情感分析"); win.transient(self.root)
        panel = ttk.Frame(win, padding=self.px(20)); panel.grid(sticky="nsew"); panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text="中文情感分析", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(panel, text="SnowNLP 分数范围 0–1：>0.6 正向，<0.4 负向，其余中性。", style="Muted.TLabel", wraplength=self.px(360)).grid(row=1, column=0, sticky="w", pady=(6, 12))
        selected = tk.StringVar(value=columns[0])
        ttk.Label(panel, text="文本字段").grid(row=2, column=0, sticky="w")
        combo = ttk.Combobox(panel, values=columns, textvariable=selected, state="readonly")
        combo.grid(row=3, column=0, sticky="ew", pady=(4, 12))
        note = tk.StringVar(value="结果会追加 Sentiment_Score / Sentiment_Label 两列，并保留一步撤销。")
        ttk.Label(panel, textvariable=note, style="Muted.TLabel", wraplength=self.px(360)).grid(row=4, column=0, sticky="w", pady=5)
        def accept():
            column = selected.get(); win.destroy(); frame = self.session.current.copy(deep=True)
            def work():
                result, counts = cleaner.analyze_sentiment(frame, column)
                fig = generate_chart(result, "bar", "Sentiment_Label", title=f"{column} · 中文情感占比",
                                     colors=[{"正向": self.colors["success"], "中性": self.colors["muted"], "负向": self.colors["error"]}[c] for c in result.Sentiment_Label.value_counts().index])
                axis = fig.axes[0]
                for patch, count in zip(axis.patches, result.Sentiment_Label.value_counts().to_numpy()):
                    text = axis.text(patch.get_x()+patch.get_width()/2, count, f"{int(count)} · {count/len(result):.1%}", ha="center", va="bottom")
                    text.set_gid("dataomni-bar-label")
                axis.margins(y=.2)
                fig.supxlabel("SnowNLP 通用模型；>0.6 正向，<0.4 负向；空白/非文本未评分并归中性。结果仅供参考。", fontsize=8)
                fig.dataomni_sentiment_counts = counts.copy(); fig.dataomni_report_name = "中文情感分布"
                # 大数据质量统计与撤销快照同既有清洗路径在后台完成，主线程只刷新控件。
                self.session.commit(result, "文本情感分析：" + column, operation_type="文本情感分析", fields=[column], parameters={"阈值": "正向>0.6；负向<0.4", "空白或非文本": "不评分，归中性"})
                return result, fig, prepare_summary(self.session.current)
            def success(pair):
                result, fig, summary = pair
                self._prepared_summary = summary
                self.refresh(); self._present_chart(fig, select_tab=True)
                return f"文本情感分析完成：{len(result):,} 行，已追加两列"
            self.run_job("文本情感分析 · Loading", work, success)
        ttk.Button(panel, text="开始分析", command=accept, style="Primary.TButton").grid(row=5, column=0, sticky="ew", pady=(14, 4))
        ttk.Button(panel, text="取消", command=win.destroy).grid(row=6, column=0, sticky="ew")
        self._apply_native_theme(win)
        self.sentiment_window = win

    def open_pca(self):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        from src.ui.pca_dialog import PcaDialog
        previous = getattr(self, "pca_dialog", None)
        if previous is not None and previous.win.winfo_exists():
            previous.close()
        self.pca_dialog = PcaDialog(self)

    def draw_chart(self):
        self.guard(lambda: self._render_chart(select_tab=True))

    def _chart_kind_changed(self, *_):
        if not hasattr(self, "multi_options"): return
        kind = CHART_TYPES[self.kind_var.get()]
        if kind in OPTIONAL_Y and getattr(self, "_last_chart_kind", None) not in OPTIONAL_Y:
            self.y_var.set("")
        self._last_chart_kind = kind
        self._update_chart_fields()
        self._sync_controls()

    def _update_chart_fields(self):
        if getattr(self, "_updating_chart_fields", False): return
        self._updating_chart_fields = True
        try:
            kind = CHART_TYPES[self.kind_var.get()]
            frame = self.session.current
            columns = list(frame.columns) if frame is not None else []
            multi = kind in MULTI_KINDS or kind in SPECIAL_MULTI
            composite = kind in {"combo"}
            self.composite_options.grid() if composite else self.composite_options.grid_remove()
            self.composite_button.configure(text="配置主图 / 副图")
            words = kind == "wordcloud"
            available = text_columns(frame)
            self.kind_combo.set_reasons({"词云图 (Word Cloud)": "当前数据没有 object/string 文本列，词云暂不可用"} if not available else {}, choose=False)
            self.word_options.grid() if words else self.word_options.grid_remove()
            self.text_combo.configure(values=columns)
            self.text_combo.set_reasons({c: "词云只支持 object/string 文本字段" for c in columns if c not in available})
            if words:
                self.word_note_var.set("中文分词、过滤标点和停用词；后台生成。词频可在右侧查看/导出。" if available else "当前没有文本字段；请导入包含 object/string 列的数据。")
            for widget in self.axis_style_widgets:
                widget.grid_remove() if words else widget.grid()
            for widget in (self.x_field_label, self.x_combo):
                widget.grid_remove() if kind in MULTI_KINDS or kind in {"multi_box", "multi_hist", "kmeans_eval"} or words or composite else widget.grid()
            for widget in (self.y_field_label, self.y_combo):
                widget.grid() if kind in Y_KINDS else widget.grid_remove()
            self.x_field_label.configure(text="X / 分类字段" if kind in {"pie", "donut", "treemap", "violin", "strip", "swarm", "bar", "barh", "grouped_bar", "stacked_bar", "multi_y"} else "X / 数值字段")
            self.y_field_label.configure(text="Y / 数值字段（可不选）" if kind in OPTIONAL_Y else "Y / 数值字段")
            self.frequency_hint.grid() if kind in OPTIONAL_Y else self.frequency_hint.grid_remove()
            self.bubble_options.grid() if kind == "bubble" else self.bubble_options.grid_remove()
            for widget in (self.hue_label, self.hue_combo):
                widget.grid() if kind in HUE_KINDS or kind in {"multi_box", "multi_hist"} else widget.grid_remove()
            self.multi_options.grid() if multi else self.multi_options.grid_remove()
            self.facet_options.grid() if kind in SPECIAL_MULTI else self.facet_options.grid_remove()
            aggregate = kind in OPTIONAL_Y | {"line", "area", "step", "stem", "multi_y"}
            for widget in (self.aggregation_label, self.aggregation_combo):
                widget.grid() if aggregate else widget.grid_remove()
            for picker, role in ((self.x_combo, "x"), (self.y_combo, "y"), (self.size_combo, "size"), (self.hue_combo, "hue")):
                values = ([""] if picker is self.hue_combo or (picker is self.y_combo and kind in OPTIONAL_Y) else [])+columns
                picker.configure(values=values)
                picker.set_reasons(field_reasons(frame, kind, role))
            self.viz_features.set_reasons(field_reasons(frame, kind, "features"))
        finally:
            self._updating_chart_fields = False

    def _chart_colors_changed(self, *_):
        details = []
        if self.color_var.get():
            details.append("单色 " + self.color_var.get())
        if self.custom_colors_var.get():
            details.append(f"分类色 {len(self.custom_colors_var.get().split(','))} 色")
        self.color_note_var.set(" / ".join(details) if details else "使用默认色盘")
        self._schedule_chart_preview()

    def open_chart_colors(self):
        existing = getattr(self, "chart_colors_dialog", None)
        if existing is not None and existing.win.winfo_exists():
            existing.win.lift()
            return
        self.chart_colors_dialog = ChartColorsDialog(self)

    def _change_headers(self, operation):
        selected = [self.fields.get(i) for i in self.fields.curselection()]
        target = self.model_panel.target_var.get()
        features = self.model_panel.features.selected()
        viz = self.viz_features.selected()
        def work():
            target_operation = getattr(self.session, operation.__name__) if getattr(operation, "__self__", None) is self._session else operation
            mapping = target_operation()
            return mapping, prepare_summary(self.session.current) if mapping else None
        def finish(payload):
            mapping, summary = payload
            if not mapping:
                return "没有需要变更的表头"
            self.preview_interactions.widths = {mapping.get(c,c): w for c,w in self.preview_interactions.widths.items()}
            self.preview_navigation.hidden = {mapping.get(c,c) for c in self.preview_navigation.hidden}
            for variable in (self.x_var, self.y_var, self.size_var, self.hue_var, self.text_var):
                variable.set(mapping.get(variable.get(), variable.get()))
            self.model_panel.target_var.set(mapping.get(target, target))
            self._prepared_summary = summary
            self.refresh()
            for widget, names in ((self.fields, selected), (self.model_panel.features, features), (self.viz_features, viz)):
                chosen = {mapping.get(n, n) for n in names}
                widget.selection_clear(0, "end")
                for i, name in enumerate(self.session.current.columns):
                    if name in chosen: widget.selection_set(i)
            self.model_panel._exclude_target()
            return f"已更新 {len(mapping)} 个表头；数据值保留，旧分析已清除，请重新绘图/建模"
        self.run_job("更新表头 · Loading", work, finish)


    def restore_headers(self):
        self.guard(lambda: self._change_headers(self.session.restore_headers))

    def _header_double_click(self, event):
        if self.data_tree.identify_region(event.x, event.y) == "heading" and not self.busy:
            self.preview_navigation.cancel_pending_sort()
            column = self.data_tree.identify_column(event.x)
            if column and self.session.current is not None:
                self.custom_headers(self.preview_interactions.column_positions[self.data_tree.column(column, "id")])
                return "break"

    def custom_headers(self, index=None):
        if self.session.current is None: return
        existing = getattr(self, "header_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift(); return
        win = self.header_window = tk.Toplevel(self.root)
        win.title("自定义汉化 / 字段名称")
        win.transient(self.root)
        panel = ttk.Frame(win, padding=self.px(20)); panel.grid(sticky="nsew")
        ttk.Label(panel, text="修改列名不会改变数据；禁止空名称或重复名称。", style="Muted.TLabel").grid(row=0, column=0, columnspan=2, pady=(0, 12))
        columns = list(self.session.current.columns)
        selected = tk.StringVar(value=columns[index or 0])
        value = tk.StringVar(value=str(selected.get()))
        ttk.Label(panel, text="当前字段").grid(row=1, column=0, sticky="w")
        combo = ttk.Combobox(panel, values=columns, textvariable=selected, state="readonly", width=28)
        combo.grid(row=1, column=1, sticky="ew")
        combo.bind("<<ComboboxSelected>>", lambda e: value.set(selected.get()))
        ttk.Label(panel, text="新字段名").grid(row=2, column=0, sticky="w", pady=12)
        entry = ttk.Entry(panel, textvariable=value, width=28); entry.grid(row=2, column=1, sticky="ew", pady=12)
        def accept():
            if self.busy: return
            # 保留失败时的编辑窗口，用户可以修正后再次保存。
            old = next((c for c in columns if str(c) == selected.get()), selected.get())
            new_name = value.get()
            self._change_headers(lambda: self.session.rename_headers({old: new_name}))
            win.destroy()
        ttk.Button(panel, text="保存字段名", command=lambda: self.guard(accept), style="Primary.TButton").grid(row=3, column=0, columnspan=2, sticky="ew")
        self._apply_native_theme(win)
        entry.focus_set()

    def choose_word_background(self):
        _rgb, color = colorchooser.askcolor(self.word_background_var.get(), parent=self.root, title="选择词云背景颜色")
        if color: self.word_background_var.set(color)

    def export_word_frequencies(self):
        if self.text_analysis is None: raise ValueError("请先生成词云。")
        path = filedialog.asksaveasfilename(parent=self.root, title="导出完整词频", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")])
        if path:
            data = self.text_analysis.table()
            self.run_job("导出词频", lambda: export_data(data, path), lambda out: self.status_var.set("词频已导出："+str(out)))

    def current_palette(self):
        return 'tab10' if self.chart_palette_var.get()=='主题分类色' else self.chart_palette_var.get()

    def current_chart_colors(self):
        custom=[value.strip() for value in self.custom_colors_var.get().split(',') if value.strip()]
        return custom or (list(self.colors['chart_colors']) if self.chart_palette_var.get()=='主题分类色' else None)

    def chart_config_snapshot(self):
        kind = CHART_TYPES[self.kind_var.get()]
        if kind == "wordcloud":
            try: maximum = int(self.max_words_var.get())
            except ValueError as exc: raise ValueError("最大词数应为整数。") from exc
            return dict(style=self.current_style(),x=self.text_var.get(), max_words=maximum, background_color=self.word_background_var.get(),
                        title=self.chart_title_var.get().strip() or None, palette=self.current_palette(),
                        color=self.color_var.get().strip() or None,
                        colors=self.current_chart_colors())
        params = dict(style=self.current_style(),x=self.x_var.get(), y=(self.y_var.get() or None) if kind in Y_KINDS else None,
                    title=self.chart_title_var.get().strip() or None,
                    xlabel=self.chart_xlabel_var.get().strip() or None, ylabel=self.chart_ylabel_var.get().strip() or None,
                    palette=self.current_palette(), color=self.color_var.get().strip() or None,
                    colors=self.current_chart_colors(),
                    size=self.size_var.get() if kind == "bubble" else None,
                    hue=(self.hue_var.get() or None) if kind in HUE_KINDS else None,
                    features=self.viz_features.selected(), aggregation=self.aggregation_var.get())

        if kind in SPECIAL_MULTI:
            try:
                bins=self.facet_bins_var.get().strip()
                params.update(facet_layout=self.facet_layout_var.get(),bins="auto" if bins=="auto" else int(bins),
                              alpha=float(self.facet_alpha_var.get()),share_x=self.facet_share_x_var.get(),
                              share_y=self.facet_share_y_var.get(),multi_mode="combined" if self.multi_mode_var.get()=="多系列同图" else "facet",
                              metric_kind={"柱状图":"bar","折线图":"line","箱线图":"box","直方图":"hist"}[self.metric_kind_var.get()],
                              k_max=int(self.k_max_var.get()))
            except (ValueError,KeyError) as exc:
                raise ValueError("请检查 bins、透明度、最大 k 与图型设置；数字参数需填写有效数值。") from exc
        return params

    def _render_chart(self, *, select_tab=False):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        if CHART_TYPES[self.kind_var.get()] in {"combo"}:
            if select_tab: self.open_composite()
            return
        kind=CHART_TYPES[self.kind_var.get()]
        if kind in SPECIAL_MULTI:
            frame=self.session.current.copy(deep=True);params=self.chart_config_snapshot();params.pop('style',None)
            def work():
                return generate_chart(frame,kind,**params,cancelled=self.job_cancelled,progress=self.job_progress)
            def ready(figure):
                self._present_chart(figure,select_tab=select_tab)
                return figure.dataomni_chart_notice
            self.run_job("多特征统计 / 聚类评估",work,ready)
            return
        if CHART_TYPES[self.kind_var.get()] == "wordcloud":
            if self.text_var.get() not in text_columns(self.session.current): raise ValueError("请先选择有效的文本字段。")
            try: maximum = int(self.max_words_var.get())
            except ValueError as exc: raise ValueError("最大词数应为 1–1000 的整数。") from exc
            series = self.session.current[self.text_var.get()].copy(deep=True)
            params = dict(max_words=maximum, background_color=self.word_background_var.get(),
                          title=self.chart_title_var.get().strip() or None, palette=self.current_palette(),
                          color=self.color_var.get().strip() or None,
                          colors=self.current_chart_colors())
            self.run_job("中文分词与词云生成", lambda: generate_wordcloud(series, **params),
                         lambda fig: self._present_chart(fig, select_tab=select_tab))
            return
        figure = generate_chart(
            self.session.current, self.kind_var.get(), self.x_var.get(),
            (self.y_var.get() or None) if CHART_TYPES[self.kind_var.get()] in Y_KINDS else None,
            title=self.chart_title_var.get().strip() or None,
            xlabel=self.chart_xlabel_var.get().strip() or None,
            ylabel=self.chart_ylabel_var.get().strip() or None,
            palette=self.current_palette(), color=self.color_var.get().strip() or None,
            colors=self.current_chart_colors(),
            size=self.size_var.get() if self.kind_var.get() == "气泡图" else None,
            hue=(self.hue_var.get() or None) if (CHART_TYPES[self.kind_var.get()] in HUE_KINDS or CHART_TYPES[self.kind_var.get()] in {"multi_box", "multi_hist"}) else None,
            features=self.viz_features.selected(), aggregation=self.aggregation_var.get())
        self._present_chart(figure, select_tab=select_tab)
        if getattr(figure, "dataomni_chart_notice", None):
            self.status_var.set(figure.dataomni_chart_notice)

    def _present_chart(self, figure, *, select_tab=False):
        if self.figure is figure and self.canvas is not None:
            if select_tab:
                self.tabs.select(self.preview_tab); self.preview_tabs.select(self.chart_tab)
            return
        self._discard_chart()
        self.chart_empty.grid_remove()
        self.figure = figure
        if not getattr(figure,'dataomni_cached_view',False) and (self.style_name_var.get() or getattr(self,'_style_custom',False)):
            from src.core.workflow_templates import apply_figure_style
            apply_figure_style(figure,self.current_style())
        self.text_analysis = getattr(figure, "dataomni_text_analysis", None)
        if self.text_analysis is not None:
            self._fill_tree(self.frequency_tree, self.text_analysis.table().head(100))
            self.word_note_var.set(f"有效文本 {self.text_analysis.valid_rows} 行；不同词语 {len(self.text_analysis.frequencies)} 个。右侧「词频分析」可查看。")
        self.canvas = FigureCanvasTkAgg(figure, master=self.chart_tab)
        self.toolbar = chart_toolbar(self.canvas, self.chart_tab, self)
        self.toolbar.grid(row=2, column=0, sticky="ew")
        self.canvas.get_tk_widget().grid(row=1, column=0, sticky="nsew")
        self._theme_figure(figure)
        self._apply_native_theme(self.chart_tab)
        self.canvas.draw_idle()
        if select_tab:
            # 图表页签属于右侧数据预览 Notebook，不能交给外层 Notebook 选择。
            self.tabs.select(self.preview_tab)
            self.preview_tabs.select(self.chart_tab)
            self.status_var.set("图表已生成，可继续调整样式或导出")
        self.multi_views.refresh_bar()
        self._sync_controls()

    def _schedule_chart_preview(self):
        if self.session.current is None or self.figure is None or not hasattr(self, "chart_tab"):
            return
        if hasattr(self.figure, "dataomni_pca") or hasattr(self.figure, "dataomni_composite") or hasattr(self.figure, "dataomni_sentiment_counts") or hasattr(self.figure, "dataomni_pivot") or getattr(self.figure, "dataomni_cached_view", False):
            # 独立 PCA 配置的计算结果不能被普通图表参数防抖回调覆盖。
            return
        if self._chart_preview_after is not None:
            self.root.after_cancel(self._chart_preview_after)
        self._chart_preview_after = self.root.after(450, self._preview_chart)

    def _preview_chart(self):
        self._chart_preview_after = None
        if self.figure is not None and (hasattr(self.figure, "dataomni_pca") or hasattr(self.figure, "dataomni_composite") or hasattr(self.figure, "dataomni_sentiment_counts") or hasattr(self.figure, "dataomni_pivot") or getattr(self.figure, "dataomni_cached_view", False)):
            return
        if self.busy:
            self._chart_preview_after = self.root.after(300, self._preview_chart)
            return
        try:
            self._render_chart()
            if not self.busy:
                self.status_var.set(getattr(self.figure, "dataomni_chart_notice", "图表预览已按当前样式更新"))
        except Exception as exc:
            self.status_var.set("图表预览未更新：" + str(exc))

    def save_figure(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="保存高清图表", defaultextension=".png", filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("SVG", "*.svg")])
        if path:
            try:
                dpi = int(self.chart_dpi_var.get())
            except ValueError as exc:
                raise ValueError("DPI 必须是 72 到 1200 之间的整数。") from exc
            if not 72 <= dpi <= 1200:
                raise ValueError("DPI 必须在 72 到 1200 之间。")
            snapshot = deepcopy(self.figure)
            FigureCanvasAgg(snapshot)
            self.run_job("导出高清图表", lambda: save_chart(snapshot, path, dpi=dpi),
                         lambda output: self.status_var.set(f"图表已按 {dpi} DPI 保存：{output}"))

    def copy_chart(self):
        if self.figure is None:
            raise ValueError("请先生成图表。")
        snapshot = deepcopy(self.figure)
        FigureCanvasAgg(snapshot)
        self.run_job("复制图表", lambda: copy_figure_to_clipboard(snapshot),
                     lambda _: self.status_var.set("图表已复制到系统剪贴板"))

    def export_report(self):
        if self.session.current is None:
            self.status_var.set("请先导入数据")
            messagebox.showinfo("生成分析报告", "请先导入数据", parent=self.root)
            return
        self.open_report_config(export_after=True)

    def _report_snapshot(self, *, copy_figures=True):
        """复制本次报告可选内容，避免导出线程接触 Tk/活动画布。"""
        business_results = self.advanced_panel.report_items() if hasattr(self, "advanced_panel") else []
        advanced_results = self.advanced_panel.report_advanced_items() if hasattr(self, "advanced_panel") else []
        figures = []
        snapshot = deepcopy if copy_figures else lambda figure: figure
        if self.figure is not None:
            name = (getattr(self.figure, "dataomni_report_name", None)
                    or self.chart_title_var.get().strip() or self.kind_var.get())
            figures.append((name, snapshot(self.figure), "chart:current", "charts"))
        for index, view in enumerate(self.multi_views.views):
            if view.report and view.figure is not self.figure:
                figures.append((view.name, snapshot(view.figure), f"chart:view:{index}", "charts"))
        if self.missing_panel.figure is not None:
            figures.append(("缺失值诊断矩阵", snapshot(self.missing_panel.figure), "chart:missing", "charts"))
        result = self.model_panel.result
        if result is not None:
            for index, (name, figure) in enumerate(result.figures.items()):
                figures.append((f"{result.algorithm}：{name}", snapshot(figure), f"model:figure:{index}", "model"))
        for index, item in enumerate(business_results):
            if item.get("figure") is not None:
                figures.append((item["title"], snapshot(item["figure"]), f"business:{index}:figure", "business"))
        for index, item in enumerate(advanced_results):
            if item.get("figure") is not None:
                figures.append((item["title"], snapshot(item["figure"]), f"advanced:{index}:figure", "advanced"))
        return business_results, advanced_results, figures

    def _export_report_to_path(self, path, sections, content_selection, template,
                               business_results, advanced_results, figures):
        if not path:
            return
        if Path(path).suffix.lower() not in (".docx", ".md"):
            raise ValueError("报告仅支持 .docx 或 .md，请在保存对话框中选择对应格式。")
        exporter = ReportExporter(self.session, model_result=self.model_panel.result,
                                  sections=sections, template=template,
                                  business_results=business_results,
                                  advanced_results=advanced_results,
                                  content_selection=content_selection)
        for _name, figure, _key, _section in figures:
            FigureCanvasAgg(figure)
        def work():
            try:
                with tempfile.TemporaryDirectory(prefix="DataOmni-report-") as folder:
                    for index, (name, figure, key, section) in enumerate(figures):
                        image = Path(folder) / f"chart_{index:02d}.png"
                        save_chart(figure, image, dpi=180)
                        exporter.add_chart(ReportChart(name, image, key, section))
                    return exporter.export(path)
            finally:
                for _name, figure, _key, _section in figures:
                    figure.clear()
        def success(output):
            extra = "\n分享 Markdown 时，请同时携带同级图片资源目录。" if output.suffix.lower() == ".md" else ""
            messagebox.showinfo("报告已生成", f"报告已保存至：\n{output}{extra}", parent=self.root)
        self.run_job("生成分析报告", work, success)

    def start_report_export(self):
        """按已选章节与内容导出报告，图片与分析表均在启动线程前快照。"""
        if self.session.current is None:
            messagebox.showinfo("生成分析报告", "请先导入数据，再生成报告。", parent=self.root)
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="保存数据分析报告",
            initialfile=f"DataOmni_Analysis_Report_{datetime.now():%Y%m%d}.docx",
            defaultextension=".docx",
            filetypes=[("Word 文档", "*.docx"), ("Markdown", "*.md")])
        if not path:
            return
        business, advanced, figures = self._report_snapshot()
        self._export_report_to_path(path, set(self.report_sections),
                                    set(self.report_content_selection) if self.report_content_selection is not None else None, self.report_template,
                                    business, advanced, figures)

    def export_clean_log(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="导出清洗操作日志", defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv"), ("TXT", "*.txt")])
        if path:
            records = list(self.session.operation_records)
            self.run_job("导出清洗日志", lambda: export_operation_log(records, path),
                         lambda output: self.status_var.set("清洗日志已导出：" + str(output)))

    def open_txt(self):
        if self.txt_window and self.txt_window.win.winfo_exists():
            self.txt_window.win.lift()
            return
        self.txt_window = TxtConverterDialog(self)

    def close(self, *, force=False):
        if self.closed:
            return
        if self.busy and not force and not messagebox.askyesno("仍在处理", "当前操作尚未完成，确定退出？未保存的结果将丢失。", parent=self.root):
            return
        if self._active_job is not None: self.cancel_task()
        if not force and self.close_with_recovery():return
        self.closed = True
        if getattr(self,'_shell_resize_pending',None) is not None:self.body.after_cancel(self._shell_resize_pending);self._shell_resize_pending=None
        self.dispose_engineering()
        for name in ("filter_window",):
            win = getattr(self, name, None)
            if win is not None and win.winfo_exists(): win.destroy()
        nav_window = getattr(self.preview_navigation, "column_window", None)
        if nav_window is not None and nav_window.winfo_exists(): nav_window.destroy()
        self.file_drop.dispose()
        self.preview_navigation.dispose()
        self.preview_interactions.dispose()
        if self._preview_after is not None: self.root.after_cancel(self._preview_after)
        if self.batch_dialog is not None:self.batch_dialog.close(force=True)
        if self.database_dialog is not None:self.database_dialog.close(force=True)
        if getattr(self, "pca_dialog", None) is not None and self.pca_dialog.win.winfo_exists():
            self.pca_dialog.close()
        if getattr(self, "composite_dialog", None) is not None and self.composite_dialog.win.winfo_exists():
            self.composite_dialog.close()
        if getattr(self, "sentiment_window", None) is not None and self.sentiment_window.winfo_exists():
            self.sentiment_window.destroy()
        for picker in (self.kind_combo, self.text_combo, self.x_combo, self.y_combo, self.size_combo, self.hue_combo, self.model_panel.target_combo):
            picker.close()
        if self._settings_frame is not None: self._settings_frame.dispose()
        # 窗口创建后立即退出时，尚未执行的表单绑定也必须在解释器销毁前取消。
        for owner, after_id in self._layout_after_ids:
            owner.after_cancel(after_id)
        self._layout_after_ids.clear()
        for tip in self.tooltips:
            tip.hide()
        if self.update_monitor is not None:
            self.update_monitor.close()
        if self._chart_preview_after is not None:
            self.root.after_cancel(self._chart_preview_after)
        self.root.after_cancel(self.poll_id)
        if hasattr(self, "multi_views"): self.multi_views.clear(update_status=False)
        if self.figure:
            self._discard_chart()
        if hasattr(self, "model_panel"):
            self.model_panel.dispose()
        if hasattr(self, "advanced_panel"):
            self.advanced_panel.dispose()
        if hasattr(self, "missing_panel"): self.missing_panel.dispose()
        # Flush deferred unbinding of Matplotlib's root callbacks while their
        # Tcl commands still exist; otherwise a later Tk interpreter can report
        # an orphaned after-idle command from the just-destroyed root.
        self.root.update_idletasks()
        self.root.destroy()


class ChartColorsDialog:
    """可预览的单色和分类色盘；系统颜色选择器只负责选色，应用后才提交。"""
    def __init__(self, app):
        self.app = app
        px = app.px
        self.win = tk.Toplevel(app.root)
        self.win.title("自定义图表颜色")
        self.win.transient(app.root)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        panel = ttk.Frame(self.win, padding=px(24))
        panel.grid(row=0, column=0, sticky="nsew")
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="自定义图表颜色", style="Section.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(panel, text="单色用于柱状、分布、散点及无分类气泡；分类色用于饼图和按类别着色。",
                  style="Muted.TLabel", wraplength=px(500)).grid(row=1, column=0, columnspan=4, sticky="w", pady=(px(6), px(16)))
        self.use_single = tk.BooleanVar(value=bool(app.color_var.get()))
        self.single = tk.StringVar(value=app.color_var.get() or "#0f62fe")
        ttk.Checkbutton(panel, text="使用自定义单色", variable=self.use_single).grid(row=2, column=0, columnspan=4, sticky="w")
        self._color_row(panel, 3, "单色", self.single, self.use_single)
        self.use_multiple = tk.BooleanVar(value=bool(app.custom_colors_var.get()))
        ttk.Checkbutton(panel, text="使用自定义分类色盘（不足时循环使用）", variable=self.use_multiple).grid(row=4, column=0, columnspan=4, sticky="w", pady=(px(14), px(4)))
        values = [value.strip() for value in app.custom_colors_var.get().split(",") if value.strip()] or ["#0f62fe", "#ff832b", "#24a148"]
        self.multiple = [tk.StringVar(value=value) for value in values]
        for i, variable in enumerate(self.multiple):
            self._color_row(panel, 5+i, f"分类色 {i+1}", variable, self.use_multiple)
        row = 5 + len(self.multiple)
        ttk.Label(panel, text="取消勾选可恢复下拉框的预设色盘；也可直接输入 #RRGGBB。",
                  style="Muted.TLabel").grid(row=row, column=0, columnspan=4, sticky="w", pady=px(12))
        buttons = ttk.Frame(panel)
        buttons.grid(row=row+1, column=0, columnspan=4, sticky="e")
        ttk.Button(buttons, text="取消", command=self.cancel).grid(row=0, column=0, padx=px(4))
        ttk.Button(buttons, text="应用颜色", command=self.apply, style="Primary.TButton").grid(row=0, column=1, padx=px(4))
        app._apply_native_theme(self.win)
        self.win.update_idletasks()
        self.win.geometry(f"+{app.root.winfo_rootx()+px(420)}+{app.root.winfo_rooty()+px(160)}")
        self.win.grab_set()

    def _color_row(self, panel, row, label, variable, enabled):
        px = self.app.px
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", padx=(0, px(12)), pady=px(4))
        ttk.Entry(panel, textvariable=variable, width=16).grid(row=row, column=1, sticky="ew", pady=px(4))
        swatch = tk.Canvas(panel, width=px(42), height=px(28), highlightthickness=0)
        swatch.grid(row=row, column=2, padx=px(8))
        patch = swatch.create_rectangle(0, 0, px(42), px(28), fill=variable.get(), outline="")
        def preview(*_):
            try:
                swatch.itemconfigure(patch, fill=variable.get())
            except tk.TclError:
                pass
        variable.trace_add("write", preview)
        def choose():
            initial = variable.get() if variable.get().startswith("#") else "#0f62fe"
            try:
                _rgb, chosen = colorchooser.askcolor(color=initial, parent=self.win, title=f"选择{label}")
            except tk.TclError as exc:
                self.app.error(ValueError(f"无法打开颜色选择器：{exc}"))
                return
            if chosen:
                variable.set(chosen)
                enabled.set(True)
        button = ttk.Button(panel, text="选择颜色…", command=choose)
        button.grid(row=row, column=3, padx=(px(4), 0))
        if label == "单色":
            self.single_choose_button = button
        elif not hasattr(self, "first_palette_choose_button"):
            self.first_palette_choose_button = button

    def apply(self):
        from matplotlib.colors import to_rgba
        try:
            single = self.single.get().strip() if self.use_single.get() else ""
            multiple = [variable.get().strip() for variable in self.multiple] if self.use_multiple.get() else []
            for color in ([single] if single else []) + multiple:
                to_rgba(color)
        except (ValueError, TypeError) as exc:
            self.app.error(ValueError("请输入有效的颜色名称或 #RRGGBB：" + str(exc)))
            return
        self.app.color_var.set(single)
        self.app.custom_colors_var.set(",".join(multiple))
        self.app.status_var.set("图表颜色已应用，预览将自动刷新")
        self.cancel()

    def cancel(self):
        self.win.destroy()
        self.app.chart_colors_dialog = None


class TxtConverterDialog:
    def __init__(self, app):
        self.app = app
        self.win = tk.Toplevel(app.root)
        app._apply_native_theme(self.win)
        self.win.title("TXT 一键转换 | 预览后确认")
        self.win.geometry(f"{app.px(920)}x{app.px(600)}")
        self.win.minsize(app.px(760), app.px(520))
        self.win.transient(app.root)
        self.preview_signature = None
        self.path = tk.StringVar()
        self.sep = tk.StringVar(value="自动识别")
        self.custom_sep = tk.StringVar()
        self.encoding = tk.StringVar(value="auto")
        self.header = tk.StringVar(value="1")
        self.start = tk.StringVar(value="2")
        self.no_header = tk.BooleanVar(value=False)
        self.note = tk.StringVar(value="行号从 1 开始，按物理文本行计数。先预览，再确认完整导入或转换。")
        panel = ttk.Frame(self.win, padding=24)
        panel.pack(fill="both", expand=True)
        file_row = ttk.Frame(panel)
        file_row.pack(fill="x")
        entry = ttk.Entry(file_row, textvariable=self.path)
        entry.pack(side="left", fill="x", expand=True)
        self.widgets = [(entry, "normal")]
        self._button(file_row, "选择 TXT 文件", self.choose).pack(side="left", padx=(8, 0))
        settings = ttk.Frame(panel)
        settings.pack(fill="x", pady=16)
        for i, (label, variable, choices) in enumerate((("分隔符", self.sep, ["自动识别", "逗号", "制表符", "空格", "分号", "自定义"]), ("编码", self.encoding, ["auto", "utf-8-sig", "gb18030", "gbk", "cp1252", "utf-16"]))):
            ttk.Label(settings, text=label).grid(row=0, column=i * 2, sticky="w", padx=(0, 8))
            combo = ttk.Combobox(settings, textvariable=variable, values=choices, state="readonly", width=14)
            combo.grid(row=0, column=i * 2 + 1, sticky="ew", padx=(0, 16))
            self.widgets.append((combo, "readonly"))
        ttk.Label(settings, text="自定义分隔符").grid(row=1, column=0, sticky="w", pady=8)
        custom = ttk.Entry(settings, textvariable=self.custom_sep, width=10)
        custom.grid(row=1, column=1, sticky="ew", padx=(0, 16))
        self.widgets.append((custom, "normal"))
        ttk.Label(settings, text="表头行 / 数据起始行").grid(row=1, column=2, sticky="w")
        rows = ttk.Frame(settings)
        rows.grid(row=1, column=3, sticky="ew")
        for var in (self.header, self.start):
            field = ttk.Entry(rows, textvariable=var, width=5)
            field.pack(side="left", padx=(0, 8))
            self.widgets.append((field, "normal"))
        check = ttk.Checkbutton(settings, text="无表头（自动命名字段）", variable=self.no_header)
        check.grid(row=2, column=0, columnspan=4, sticky="w")
        self.widgets.append((check, "normal"))
        ttk.Label(panel, textvariable=self.note, style="Muted.TLabel", wraplength=app.px(820)).pack(anchor="w", pady=(0, 12))
        self.tree = app._tree(panel)
        buttons = ttk.Frame(panel)
        # 预先保留确认操作行，剩余高度分配给预览表格。
        buttons.pack(side="bottom", fill="x", pady=(16, 0), before=self.tree.master)
        self.preview_button = self._button(buttons, "预览前 10 行", self.preview)
        self.preview_button.pack(side="left")
        self.accept_button = self._button(buttons, "确认并导入完整数据", self.accept, primary=True)
        self.accept_button.pack(side="right")
        self.export_button = self._button(buttons, "转换并导出 CSV / XLSX", self.export)
        self.export_button.pack(side="right", padx=8)
        for variable in (self.path, self.sep, self.custom_sep, self.encoding, self.header, self.start, self.no_header):
            variable.trace_add("write", self.invalidate)
        self.invalidate()
        app._apply_native_theme(self.win)
        self.win.grab_set()

    def _button(self, parent, text, command, primary=False):
        button = ttk.Button(parent, text=text, command=lambda: self.app.guard(command), style="Primary.TButton" if primary else "TButton")
        self.widgets.append((button, "normal"))
        return button

    def choose(self):
        p = filedialog.askopenfilename(parent=self.win, title="选择 TXT", filetypes=[("文本", "*.txt *.csv"), ("所有文件", "*.*")])
        if p:
            self.path.set(p)

    def invalidate(self, *_):
        self.preview_signature = None
        self.accept_button.configure(state="disabled")
        self.export_button.configure(state="disabled")
        self.note.set("参数改变后请重新预览。行号从 1 开始；无表头时数据起始行通常填 1。")

    def options(self):
        sep = {"自动识别": None, "逗号": ",", "制表符": "\t", "空格": " ", "分号": ";", "自定义": self.custom_sep.get()}[self.sep.get()]
        try:
            header = None if self.no_header.get() else int(self.header.get())
            start = int(self.start.get())
        except ValueError as exc:
            raise ValueError("表头行和数据起始行必须填写整数。") from exc
        return {"delimiter": sep, "encoding": self.encoding.get(), "header_row": header, "data_start_row": start}

    def signature(self):
        p = Path(self.path.get())
        stat = p.stat()
        return (str(p.resolve()), stat.st_mtime_ns, stat.st_size, repr(self.options()))

    def _set_busy(self, value):
        for w, state in self.widgets:
            w.configure(state="disabled" if value else state)
        if not value and self.preview_signature is None:
            self.accept_button.configure(state="disabled")
            self.export_button.configure(state="disabled")

    def _work(self, label, work, success):
        self._set_busy(True)
        # 禁止处理中关闭转换窗口；主窗口关闭仍有统一提示。
        self.win.protocol("WM_DELETE_WINDOW", lambda: None)
        def wrapped():
            try:
                return True, work()
            except Exception as exc:
                return False, exc
        def finish(result):
            if not self.win.winfo_exists():
                return
            self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)
            self._set_busy(False)
            ok, payload = result
            if not ok:
                raise payload
            success(payload)
        def cancelled(exc):
            if self.win.winfo_exists():
                self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)
                self._set_busy(False); self.note.set(str(exc))
        self.app.run_job(label, wrapped, finish, on_error=cancelled)

    def preview(self):
        self.invalidate()
        signature = self.signature()
        path, options = self.path.get(), self.options()
        def work():
            return read_text(path, nrows=10, **options), detect_encoding(path, options["encoding"])
        def success(pair):
            frame, encoding = pair
            if signature != self.signature():
                raise ValueError("文件已发生变化，请重新预览。")
            self.app._fill_tree(self.tree, frame)
            self.preview_signature = signature
            self.note.set(f"预览 {len(frame)} 行 × {len(frame.columns)} 列；编码 {encoding}。确认后将读取全部数据。")
            self._set_busy(False)
        self._work("预览 TXT", work, success)

    def _check_preview(self):
        if self.preview_signature is None or self.preview_signature != self.signature():
            self.invalidate()
            raise ValueError("参数或文件已变化，请重新预览后确认。")

    def accept(self):
        self._check_preview()
        path, options, signature = self.path.get(), self.options(), self.signature()
        def work():
            frame = read_text(path, **options)
            stat = Path(path).stat()
            if (stat.st_mtime_ns, stat.st_size) != (signature[1], signature[2]):
                raise ValueError("读取过程中文件发生变化，请重新预览。")
            return frame
        def success(frame):
            self.app._loaded(frame, path)
            self.win.destroy()
        self._work("导入完整 TXT", work, success)

    def export(self):
        self._check_preview()
        target = filedialog.asksaveasfilename(parent=self.win, title="转换结果导出", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")])
        if not target:
            return
        path, options = self.path.get(), self.options()
        if Path(path).resolve() == Path(target).resolve():
            raise ValueError("请另选输出文件，保留原始 TXT。")
        signature = self.signature()
        def work():
            frame = read_text(path, **options)
            stat = Path(path).stat()
            if (stat.st_mtime_ns, stat.st_size) != (signature[1], signature[2]):
                raise ValueError("读取过程中文件发生变化，请重新预览。")
            export_data(frame, target)
            return frame
        def success(frame):
            self.note.set(f"已导出完整数据：{target}。可点击确认直接进入清洗与绘图。")
        self._work("TXT 转换导出", work, success)


def main():
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        from src.release_check import run
        return run(Path(sys.argv[2]))
    enable_windows_dpi()
    root = tk.Tk()
    from src.ui.themed_dialogs import install
    install()
    app = DataOmniApp(root,persistent=True)
    root.report_callback_exception=lambda kind,exc,tb:app.error(exc.with_traceback(tb))
    app.start_update_check()
    root.mainloop()


if __name__ == "__main__":
    raise SystemExit(main())
