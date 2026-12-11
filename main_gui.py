"""智数全析 DataOmni：运行 python main_gui.py。业务处理不依赖此模块。"""
from __future__ import annotations

# 在 Tk 以及绘图库创建任何窗口前声明 DPI 感知，源码和冻结入口使用同一路径。
from ui_widgets import enable_windows_dpi, Tooltip, icon_image, stack, inline
enable_windows_dpi()

import gc
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from copy import deepcopy
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.backends.backend_agg import FigureCanvasAgg
from pandas.api.types import is_numeric_dtype, is_bool_dtype

import data_cleaner as cleaner
from chart_generator import CHART_TYPES, generate_chart, save_chart
from data_session import DataSession
from file_converter import (detect_encoding, excel_sheets, export_data, read_file,
                            read_text, summarize_data)
from model_gui import ModelPanel
from optimization_support import copy_figure_to_clipboard, compare_quality, export_operation_log, records_frame
from ui_theme import DEFAULT_THEME, THEMES, load_theme, save_theme
from version import __version__

ROOT = Path(__file__).resolve().parent
BLUE, WHITE, SURFACE, BORDER, INK, MUTED = "#0f62fe", "#ffffff", "#f4f4f4", "#e0e0e0", "#161616", "#525252"


class DataOmniApp:
    def __init__(self, root: tk.Tk, *, ui_scale=None):
        self.root = root
        # Tk 的物理 DPI 随 Windows 缩放变化。像素字体/边距也按同一倍率计算。
        self.ui_scale = ui_scale if ui_scale is not None else round(root.winfo_fpixels("1i") / 96, 2)
        self.ui_scale = max(1.0, min(3.0, self.ui_scale))
        root.tk.call("tk", "scaling", self.ui_scale * 96 / 72)
        self.px = lambda value: round(value * self.ui_scale)
        self.tooltips = []
        self.toolbar_buttons = {}
        self.toolbar_images = {}
        self.session = DataSession()
        self.busy = False
        self.closed = False
        self.results = queue.Queue()
        self.controls = []
        self.canvas = self.figure = self.toolbar = None
        self.txt_window = None
        self._chart_preview_after = None
        self.update_monitor = None
        self.theme_key = load_theme()
        self.colors = THEMES.get(self.theme_key, THEMES[DEFAULT_THEME])
        self.root.title(f"智数全析 DataOmni {__version__} | 数据分析工作台")
        self.root.geometry(f"{self.px(1280)}x{self.px(840)}")
        self.root.minsize(self.px(1040), self.px(700))
        try:
            self.root.iconbitmap(default=str(ROOT / "DataOmni.ico"))
        except tk.TclError:
            pass
        self.root.configure(bg=self.colors["canvas"])
        self._style()
        self._build()
        self._apply_native_theme(self.root)
        self._refresh_icons()
        self._sync_controls()
        self.poll_id = self.root.after(80, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _style(self):
        self.colors = THEMES.get(self.theme_key, THEMES[DEFAULT_THEME])
        c, px = self.colors, self.px
        families = set(tkfont.families(self.root))
        self.font = next((f for f in ("Microsoft YaHei UI", "Microsoft YaHei", "IBM Plex Sans") if f in families), "TkDefaultFont")
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family=self.font, size=-px(14))
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", font=(self.font, -px(14)), background=c["canvas"], foreground=c["ink"])
        for name, bg in (("TFrame", c["canvas"]), ("Surface.TFrame", c["surface"]), ("Status.TFrame", c["surface"])):
            s.configure(name, background=bg, relief="flat", borderwidth=0)
        s.configure("TLabel", background=c["canvas"], foreground=c["ink"])
        s.configure("Muted.TLabel", foreground=c["muted"], font=(self.font, -px(12)))
        s.configure("Title.TLabel", font=(self.font, -px(22), "bold"))
        s.configure("Section.TLabel", font=(self.font, -px(15), "bold"))
        s.configure("Status.TLabel", background=c["surface"], foreground=c["muted"], font=(self.font, -px(12)), padding=(px(12), px(7)))
        for name in ("TButton", "Secondary.TButton", "Primary.TButton", "Danger.TButton", "Icon.TButton"):
            s.configure(name, padding=(px(12), px(9)), borderwidth=0, relief="flat",
                        background=c["surface"], foreground=c["ink"], focusthickness=1, focuscolor=c["brand"])
            s.map(name, background=[("disabled", c["disabled"]), ("pressed", c["surface_alt"]), ("active", c["surface_alt"])],
                  foreground=[("disabled", c["subtle"])])
        s.configure("Primary.TButton", background=c["brand"], foreground=c["selection_fg"])
        s.map("Primary.TButton", background=[("disabled", c["disabled"]), ("pressed", c["pressed"]), ("active", c["hover"])],
              foreground=[("disabled", c["subtle"]), ("!disabled", c["selection_fg"])])
        s.configure("Danger.TButton", foreground=c["error"])
        s.map("Danger.TButton", foreground=[("disabled", c["subtle"]), ("!disabled", c["error"])])
        s.configure("Icon.TButton", padding=(px(10), px(9)))
        s.configure("Model.TButton", padding=(px(6), px(5)))
        s.configure("Model.Primary.TButton", padding=(px(6), px(5)))
        for name in ("TEntry", "TCombobox", "TSpinbox"):
            s.configure(name, padding=px(7), fieldbackground=c["surface"], foreground=c["ink"],
                        bordercolor=c["border"], lightcolor=c["surface"], darkcolor=c["surface"],
                        relief="flat", arrowsize=px(13), insertcolor=c["ink"])
            s.map(name, bordercolor=[("invalid", c["error"]), ("focus", c["brand"])],
                  fieldbackground=[("readonly", c["surface"]), ("disabled", c["surface"])],
                  foreground=[("disabled", c["subtle"]), ("readonly", c["ink"])])
        s.configure("Treeview", background=c["canvas"], fieldbackground=c["canvas"], foreground=c["ink"],
                    rowheight=px(36), borderwidth=0, relief="flat")
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Treeview.Heading", font=(self.font, -px(12), "bold"), background=c["surface"],
                    foreground=c["muted"], relief="flat", borderwidth=0, padding=(px(12), px(10)))
        s.map("Treeview.Heading", background=[("active", c["surface_alt"])])
        s.map("Treeview", background=[("selected", c["brand"])], foreground=[("selected", c["selection_fg"])])
        s.configure("TNotebook", background=c["canvas"], borderwidth=0, bordercolor=c["canvas"],
                    lightcolor=c["canvas"], darkcolor=c["canvas"], tabmargins=(0, 0, 0, px(8)))
        s.configure("TNotebook.Tab", padding=(px(12), px(10)), background=c["canvas"], foreground=c["muted"],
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
              padding=[("selected", (px(12), px(10)))],
              expand=[("selected", (0, 0, 0, 0))])
        s.configure("TLabelframe", background=c["canvas"], bordercolor=c["border"], relief="flat")
        s.configure("TLabelframe.Label", foreground=c["ink"], font=(self.font, -px(13)))
        s.configure("TSeparator", background=c["border"])
        s.configure("TScrollbar", background=c["border"], troughcolor=c["canvas"], borderwidth=0,
                    bordercolor=c["canvas"], lightcolor=c["canvas"], darkcolor=c["canvas"],
                    relief="flat", arrowsize=px(12), arrowcolor=c["muted"])
        for name in ("TCheckbutton", "TRadiobutton"):
            s.configure(name, background=c["canvas"], foreground=c["ink"])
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
                elif isinstance(widget, (tk.Button, tk.Checkbutton)):
                    widget.configure(bg=c["surface"], fg=c["ink"], activebackground=c["surface_alt"],
                                     activeforeground=c["ink"], relief="flat", borderwidth=0)
                    # Matplotlib 的工具栏根据按钮背景选择黑/白图标；换肤后重新选择。
                    if isinstance(widget.master, NavigationToolbar2Tk) and getattr(widget, "_image_file", None):
                        widget.master._set_image_for_button(widget)
                if isinstance(widget, ttk.Treeview):
                    widget.tag_configure("odd", background=c["surface"])
                    widget.tag_configure("even", background=c["canvas"])
            except tk.TclError:
                pass
            if widget.winfo_children():
                self._apply_native_theme(widget, seen)

    def set_theme(self, theme_key):
        if theme_key not in THEMES:
            raise ValueError("请选择有效的界面主题。")
        self.theme_key = theme_key
        self.root.configure(bg=THEMES[theme_key]["canvas"])
        self._style()
        self._apply_native_theme(self.root)
        if getattr(self, "settings_window", None) is not None and self.settings_window.win.winfo_exists():
            self._apply_native_theme(self.settings_window.win)
        if getattr(self, "txt_window", None) is not None and self.txt_window.win.winfo_exists():
            self._apply_native_theme(self.txt_window.win)
        if self.figure is not None:
            self._theme_figure(self.figure)
            if self.canvas is not None:
                self.canvas.draw_idle()
        if hasattr(self, "model_panel"):
            self.model_panel.apply_theme()
        self._refresh_icons()

    def _theme_figure(self, figure):
        """将 Matplotlib 画布映射到当前 Tk 主题，避免深色主题退回白色图面。"""
        c = self.colors
        figure.set_dpi(100 * self.ui_scale)
        figure.patch.set_facecolor(c["canvas"])
        for axis in figure.axes:
            axis.set_facecolor(c["surface"])
            axis.tick_params(colors=c["ink"])
            axis.xaxis.label.set_color(c["ink"])
            axis.yaxis.label.set_color(c["ink"])
            axis.title.set_color(c["ink"])
            for location in ("left", "right"):
                title = axis.get_title(loc=location)
                if title:
                    axis.set_title(title, loc=location, color=c["ink"])
            # 水平排列分类刻度，避免矮图表中的混淆矩阵类别文字叠在一起。
            axis.tick_params(axis="y", labelrotation=0)
            if axis.patches and any(type(patch).__name__ == "Wedge" for patch in axis.patches):
                for text in axis.texts:
                    text.set_color(c["ink"])
            for spine in axis.spines.values():
                spine.set_color(c["border"])
            legend = axis.get_legend()
            if legend is not None:
                legend.get_frame().set_facecolor(c["surface"])
                legend.get_frame().set_edgecolor(c["border"])
                for text in legend.get_texts():
                    text.set_color(c["ink"])

    def open_settings(self):
        if getattr(self, "settings_window", None) is not None:
            if self.settings_window.win.winfo_exists():
                self.settings_window.win.lift()
                return
        self.settings_window = ThemeSettingsDialog(self)

    def start_update_check(self):
        from updater import UpdateMonitor
        if self.update_monitor is None:
            self.update_monitor = UpdateMonitor(self.root, self._offer_update)
            self.update_monitor.start()

    def _offer_update(self, info):
        """在 Tk 主线程显示非模态提示，只有点击下载才打开浏览器。"""
        if self.closed:
            return
        win = tk.Toplevel(self.root)
        win.title("发现新版本")
        win.transient(self.root)
        panel = ttk.Frame(win, padding=24)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=f"DataOmni {info.version} 已可用", style="Section.TLabel").pack(anchor="w")
        ttk.Label(panel, text=f"当前版本 {__version__}  ·  {info.update_time}", style="Muted.TLabel").pack(anchor="w", pady=8)
        ttk.Label(panel, text=info.release_notes[:4000], wraplength=460, justify="left").pack(anchor="w", pady=8)
        def download():
            import webbrowser
            try:
                if not webbrowser.open(info.download_url):
                    raise RuntimeError("无法打开默认浏览器，请稍后重试。")
            except Exception as exc:
                self.error(exc)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(16, 0))
        ttk.Button(buttons, text="稍后再说", command=win.destroy).pack(side="right")
        ttk.Button(buttons, text="前往下载新版本", command=download, style="Primary.TButton").pack(side="right", padx=8)
        self._apply_native_theme(win)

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
        tip = Tooltip(button, label, lambda: self.colors)
        self.tooltips.append(tip)
        return button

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
        inner = ttk.Frame(canvas, padding=tuple(self.px(v) for v in (12, 16, 12, 16)))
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
        viewport.after_idle(bind_wheel)
        return inner

    def _build(self):
        px = self.px
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(3, weight=1)
        header = ttk.Frame(self.root, padding=tuple(px(v) for v in (24, 16, 24, 16)))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)
        from PIL import Image, ImageTk
        self.brand_image = ImageTk.PhotoImage(Image.open(ROOT / "assets" / "DataOmni.png").resize((px(34), px(34))), master=self.root)
        ttk.Label(header, image=self.brand_image).grid(row=0, column=0, rowspan=2, padx=(0, px(12)))
        ttk.Label(header, text="智数全析", style="Title.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(header, text="DataOmni · 数据分析工作台", style="Muted.TLabel").grid(row=1, column=1, sticky="w")
        tools = ttk.Frame(header)
        tools.grid(row=0, column=2, rowspan=2, sticky="e")
        for col, (key, label, command, primary) in enumerate((
            ("open", "打开 CSV / Excel", self.import_file, True),
            ("convert", "TXT 转换", self.open_txt, False),
            ("table", "体验鸢尾花示例", self.load_sample, False),
            ("settings", "设置", self.open_settings, False),
        )):
            self._tool_button(tools, key, label, command, primary=primary).grid(row=0, column=col, padx=(px(6), 0))
        ttk.Separator(self.root).grid(row=1, column=0, sticky="ew")

        info = ttk.Frame(self.root, padding=tuple(px(v) for v in (24, 12, 24, 12)))
        info.grid(row=2, column=0, sticky="ew")
        info.columnconfigure(0, weight=1)
        self.summary_var = tk.StringVar(value="从本地文件开始，或打开公开鸢尾花示例")
        ttk.Label(info, textvariable=self.summary_var, style="Section.TLabel").grid(row=0, column=0, sticky="w")
        edits = ttk.Frame(info)
        edits.grid(row=0, column=1, rowspan=2, sticky="e")
        self.undo_button = self._tool_button(edits, "undo", "撤销上一步", self.undo, rule="undo")
        self.undo_button.grid(row=0, column=0, padx=px(3))
        self._tool_button(edits, "reset", "恢复导入数据", self.reset, rule="data", danger=True).grid(row=0, column=1, padx=px(3))
        self._tool_button(edits, "export", "导出当前数据", self.export_current, rule="data").grid(row=0, column=2, padx=px(3))
        self.quality_var = tk.StringVar(value="缺失概览：导入后显示真实统计")
        ttk.Label(info, textvariable=self.quality_var, style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(px(6), 0))
        quality_track = ttk.Frame(info, height=px(4))
        quality_track.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(10), 0))
        quality_track.grid_propagate(False)
        quality_track.columnconfigure(0, weight=1)
        quality_track.rowconfigure(0, weight=1)
        self.quality_bar = ttk.Progressbar(quality_track, length=px(120), style="Quality.Horizontal.TProgressbar", maximum=100)
        self.quality_bar.grid(row=0, column=0, sticky="nsew")

        # 固定左栏的逻辑宽度，剩余空间全部交给右栏；不让长字段请求撑宽左栏。
        self.body = body = ttk.Frame(self.root)
        body.grid(row=3, column=0, sticky="nsew", padx=px(24), pady=(0, px(12)))
        body.columnconfigure(0, weight=0, minsize=px(344))
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self.left_outer = left_outer = ttk.Frame(body, width=px(344))
        left_outer.grid(row=0, column=0, sticky="nsew")
        left_outer.grid_propagate(False)
        left_outer.columnconfigure(0, weight=1)
        left_outer.rowconfigure(0, weight=1)
        self.left_notebook = ttk.Notebook(left_outer)
        self.left_notebook.grid(row=0, column=0, sticky="nsew")
        self.import_tab = ttk.Frame(self.left_notebook)
        self.txt_tab = ttk.Frame(self.left_notebook)
        self.clean_tab = ttk.Frame(self.left_notebook)
        self.viz_tab = ttk.Frame(self.left_notebook)
        for page, text in ((self.import_tab, "数据导入"), (self.txt_tab, "TXT 转换"),
                           (self.clean_tab, "数据清洗"), (self.viz_tab, "可视化")):
            self.left_notebook.add(page, text=text)

        import_page = self._scroll_page(self.import_tab)
        stack(ttk.Label(import_page, text="从数据文件开始", style="Section.TLabel"))
        stack(ttk.Label(import_page, text="支持 CSV、XLSX、XLS；导入后会在右侧预览字段和缺失概览。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(4, 14))
        stack(self._button(import_page, "选择数据文件", self.import_file, primary=True), pady=4)
        stack(self._button(import_page, "体验鸢尾花示例", self.load_sample), pady=4)
        stack(ttk.Label(import_page, text="当前工作流", style="Section.TLabel"), pady=(22, 6))
        stack(ttk.Label(import_page, text="1  导入或转换数据\n2  在清洗页选择字段并处理\n3  在可视化页生成图表\n4  右侧切换预览、建模和辅助优化",
                  style="Muted.TLabel", justify="left", wraplength=px(280)))

        txt_page = self._scroll_page(self.txt_tab)
        stack(ttk.Label(txt_page, text="TXT 一键转换", style="Section.TLabel"))
        stack(ttk.Label(txt_page, text="自动识别编码和分隔符，先预览前 10 行，再确认导入或导出 CSV / XLSX。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(4, 14))
        stack(self._button(txt_page, "打开 TXT 转换窗口", self.open_txt, primary=True), pady=4)
        stack(ttk.Label(txt_page, text="支持 UTF-8、GBK、GB18030、UTF-16 和常见分隔符；需要时可手动指定。",
                  style="Muted.TLabel", wraplength=px(280)), pady=(12, 0))

        clean_page = self._scroll_page(self.clean_tab)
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

        viz_page = self._scroll_page(self.viz_tab)
        self._section(viz_page, "统计可视化")
        self.kind_var, self.x_var, self.y_var = tk.StringVar(value="直方图"), tk.StringVar(), tk.StringVar()
        stack(self._combo(viz_page, self.kind_var, list(CHART_TYPES), rule="data"), pady=8)
        stack(ttk.Label(viz_page, text="X / 分类字段", style="Muted.TLabel"))
        self.x_combo = self._combo(viz_page, self.x_var, [], rule="data")
        stack(self.x_combo, pady=4)
        stack(ttk.Label(viz_page, text="Y 字段（仅散点图需要）", style="Muted.TLabel"))
        self.y_combo = self._combo(viz_page, self.y_var, [], rule="scatter")
        stack(self.y_combo, pady=4)
        self.kind_var.trace_add("write", lambda *_: self._sync_controls())
        for variable in (self.kind_var, self.x_var, self.y_var):
            variable.trace_add("write", lambda *_: self._schedule_chart_preview())
        stack(self._button(viz_page, "生成图表", self.draw_chart, rule="data", primary=True), pady=8)
        stack(self._button(viz_page, "保存图表图片", self.save_figure, rule="figure"))
        stack(self._button(viz_page, "复制图表到剪贴板", self.copy_chart, rule="figure"), pady=(6, 0))
        stack(ttk.Label(viz_page, text="图表样式（修改后自动预览）", style="Section.TLabel"), pady=(14, 4))
        self.chart_title_var = tk.StringVar()
        self.chart_xlabel_var = tk.StringVar()
        self.chart_ylabel_var = tk.StringVar()
        self.chart_palette_var = tk.StringVar(value="Blues")
        for label, variable in (("标题", self.chart_title_var), ("X 轴名称", self.chart_xlabel_var), ("Y 轴名称", self.chart_ylabel_var)):
            stack(ttk.Label(viz_page, text=label, style="Muted.TLabel"), pady=(4, 0))
            entry = ttk.Entry(viz_page, textvariable=variable)
            stack(entry, pady=(2, 0))
            self.controls.append((entry, "data", "normal"))
            variable.trace_add("write", lambda *_: self._schedule_chart_preview())
        stack(ttk.Label(viz_page, text="配色方案", style="Muted.TLabel"), pady=(4, 0))
        palette_combo = self._combo(viz_page, self.chart_palette_var,
                                    ["Blues", "viridis", "Set2", "muted", "pastel", "deep", "colorblind"], rule="data")
        stack(palette_combo, pady=(2, 0))
        self.chart_palette_var.trace_add("write", lambda *_: self._schedule_chart_preview())
        dpi_row = ttk.Frame(viz_page)
        stack(dpi_row, pady=(6, 0))
        inline(ttk.Label(dpi_row, text="导出 DPI"))
        self.chart_dpi_var = tk.StringVar(value="300")
        self.chart_dpi = ttk.Spinbox(dpi_row, from_=72, to=1200, increment=50, textvariable=self.chart_dpi_var, width=8)
        inline(self.chart_dpi)
        self.controls.append((self.chart_dpi, "figure", "normal"))
        stack(ttk.Label(viz_page, text="分类图按数量统计，最多展示 15 类；\n其余合并，缺失值不计入分类占比。", style="Muted.TLabel", wraplength=px(280)), pady=8)

        self.right = right = ttk.Frame(body, padding=(px(20), 0, 0, 0))
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.tabs = ttk.Notebook(right)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        self.preview_tab = ttk.Frame(self.tabs, padding=(0, px(12), 0, 0))
        self.model_tab = ttk.Frame(self.tabs, padding=(0, px(12), 0, 0))
        self.optimization_tab = ttk.Frame(self.tabs, padding=px(12))
        for panel, text in ((self.preview_tab, "数据预览"), (self.model_tab, "智能建模"), (self.optimization_tab, "辅助优化")):
            self.tabs.add(panel, text=text)
        self.preview_tab.columnconfigure(0, weight=1)
        self.preview_tab.rowconfigure(1, weight=1)
        ttk.Label(self.preview_tab, text="预览前 10 行 · 清洗、建模与导出使用完整数据", style="Muted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, px(8)))
        self.preview_tabs = ttk.Notebook(self.preview_tab)
        self.preview_tabs.grid(row=1, column=0, sticky="nsew")
        self.preview_data_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.schema_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.chart_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        self.log_tab = ttk.Frame(self.preview_tabs, padding=(0, px(8), 0, 0))
        for panel, text in ((self.preview_data_tab, "前 10 行"), (self.schema_tab, "字段与缺失"),
                            (self.chart_tab, "图表预览"), (self.log_tab, "操作记录")):
            self.preview_tabs.add(panel, text=text)
        self.data_tree = self._tree(self.preview_data_tab)
        self.schema_tree = self._tree(self.schema_tab)
        self.chart_tab.columnconfigure(0, weight=1)
        self.chart_tab.rowconfigure(0, weight=1)
        self.chart_empty = ttk.Label(self.chart_tab, text="选择图表类型和字段，然后点击「生成图表」。", style="Muted.TLabel", anchor="center")
        self.chart_empty.grid(row=0, column=0, sticky="nsew")
        self.log_tab.columnconfigure(0, weight=1)
        self.log_tab.rowconfigure(0, weight=1)
        self.log = tk.Text(self.log_tab, wrap="word", state="disabled", bg=self.colors["canvas"], fg=self.colors["ink"],
                           relief="flat", padx=px(16), pady=px(16), font=(self.font, -px(14)))
        self.log.grid(row=0, column=0, sticky="nsew")
        self.model_panel = ModelPanel(self, self.model_tab)
        self._build_optimization_tab()
        footer = ttk.Frame(self.root, padding=(px(24), px(6)), style="Status.TFrame")
        footer.grid(row=4, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar(value="就绪  |  所有处理在本地完成")
        status_surface = ttk.Frame(footer, style="Status.TFrame")
        status_surface.grid(row=0, column=0, sticky="ew")
        status_surface.columnconfigure(0, weight=1)
        ttk.Label(status_surface, textvariable=self.status_var, style="Status.TLabel").grid(row=0, column=0, sticky="ew")
        self.spinner = ttk.Progressbar(footer, mode="indeterminate", length=px(100))
        self.spinner.grid(row=0, column=1, sticky="e")
        self.spinner.grid_remove()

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
        self.quality_compare_tree = self._tree(quality_holder)
        log_head = ttk.Frame(panel)
        log_head.grid(row=2, column=0, sticky="ew", pady=(self.px(16), self.px(8)))
        log_head.columnconfigure(0, weight=1)
        ttk.Label(log_head, text="清洗操作日志", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self._button(log_head, "导出评估结果", self.export_model_metrics, rule="model_result").grid(row=0, column=1, sticky="e")
        log_holder = ttk.Frame(panel)
        log_holder.grid(row=3, column=0, sticky="nsew")
        self.operation_tree = self._tree(log_holder)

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
        v = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        h = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=v.set, xscrollcommand=h.set)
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
        tree.empty_state = empty
        return tree

    def _fill_tree(self, tree, frame):
        tree.delete(*tree.get_children())
        ids = [f"c{i}" for i in range(len(frame.columns))]
        tree.configure(columns=ids)
        font = tkfont.Font(root=self.root, family=self.font, size=-self.px(14))
        for ident, column in zip(ids, frame.columns):
            tree.heading(ident, text=str(column))
            # 采样用于显示，不改变 DataFrame；长文本限制宽度，剩余列宽随容器分配。
            sample = [str(column)] + [str(v)[:80] for v in frame[column].head(40)]
            measured = max(font.measure(value) for value in sample) + self.px(32)
            width = max(self.px(100), min(self.px(300), measured))
            tree.column(ident, width=width, minwidth=self.px(80), stretch=True)
        for i, row in enumerate(frame.itertuples(index=False, name=None)):
            values = ["（缺失）" if pd.isna(v) else str(v)[:200] for v in row]
            tree.insert("", "end", values=values, tags=("even" if i % 2 == 0 else "odd",))
        tree.tag_configure("odd", background=self.colors["surface"])
        tree.tag_configure("even", background=self.colors["canvas"])
        if hasattr(tree, "empty_state"):
            if len(frame):
                tree.empty_state.grid_remove()
            else:
                tree.empty_state.grid()

    def _sync_controls(self):
        data = self.session.current is not None
        rules = {"always": True, "data": data, "undo": self.session.previous is not None,
                 "figure": self.figure is not None, "custom": data and self.missing_var.get() == "自定义填充",
                 "scatter": data and self.kind_var.get() == "散点图",
                 "log": bool(self.session.operation_records),
                 "model_result": self.model_panel.result is not None if hasattr(self, "model_panel") else False}
        for widget, rule, normal in self.controls:
            widget.configure(state=normal if rules.get(rule, False) and not self.busy else "disabled")
        if hasattr(self, "model_panel"):
            self.model_panel.sync()

    def run_job(self, label, work, on_success, on_error=None):
        if self.busy:
            return
        # 已销毁的 Tk 图表可能仍有循环引用，须在主线程释放再启动后台任务。
        gc.collect()
        self.busy = True
        self.status_var.set(label + "，请稍候…")
        self._sync_controls()
        self.spinner.grid()
        self.spinner.start(12)

        def worker():
            try:
                self.results.put((True, work(), on_success, label, on_error))
            except Exception as exc:
                self.results.put((False, exc, on_success, label, on_error))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        if self.closed:
            return
        try:
            ok, payload, callback, label, error_callback = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            self.spinner.stop()
            self.spinner.grid_remove()
            try:
                if not ok:
                    raise payload
                callback(payload)
                self.status_var.set(label + "完成")
            except Exception as exc:
                # 失败状态也在主线程提交，原有调用无需提供额外回调。
                if error_callback is not None:
                    error_callback(exc)
                self.error(exc)
            self._sync_controls()
        self.poll_id = self.root.after(80, self._poll)

    def error(self, exc):
        self.status_var.set("操作失败：" + str(exc))
        messagebox.showerror("操作未完成", str(exc), parent=self.root)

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
            raise ValueError("请先在左侧选择至少一个目标分析字段。")
        return values

    def select_numeric(self):
        self.fields.selection_clear(0, "end")
        if self.session.current is not None:
            for i, c in enumerate(self.session.current):
                if is_numeric_dtype(self.session.current[c]) and not is_bool_dtype(self.session.current[c]):
                    self.fields.selection_set(i)

    def _discard_chart(self):
        if self.canvas:
            # Figure.clear 会通知工具栏，必须在销毁 Tk 控件前执行。
            self.figure.clear()
            self.toolbar.destroy()
            self.canvas.get_tk_widget().destroy()
        self.canvas = self.figure = self.toolbar = None
        self.chart_empty.grid(row=0, column=0, sticky="nsew")

    def refresh(self):
        frame = self.session.current
        if frame is None:
            return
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
        self._fill_tree(self.data_tree, frame.head(10))
        stats = summarize_data(frame)
        stats["缺失率"] = stats["缺失率"].map(lambda v: f"{v:.1%}")
        self._fill_tree(self.schema_tree, stats)
        missing = int(frame.isna().sum().sum())
        total = frame.size
        ratio = missing / total if total else 0
        self.summary_var.set(f"{len(frame):,} 行 × {len(frame.columns)} 字段   |   缺失 {missing:,} 项")
        source = Path(self.session.source).name
        self.quality_var.set(f"{source[:52]}  |  缺失比例 {ratio:.1%}  |  含缺失行 {int(frame.isna().any(axis=1).sum())}")
        self.quality_bar["value"] = ratio * 100
        cols = list(frame.columns)
        numeric = [c for c in cols if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
        for combo in (self.x_combo, self.y_combo):
            combo.configure(values=cols)
        if self.x_var.get() not in cols:
            self.x_var.set((numeric or cols or [""])[0])
        if self.y_var.get() not in cols:
            self.y_var.set((numeric[1:] or numeric or cols or [""])[0])
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("end", "\n\n".join(self.session.history))
        self.log.configure(state="disabled")
        comparison = self.session.last_quality_comparison
        if comparison is None:
            comparison = compare_quality(self.session.original, frame)
        self._fill_tree(self.quality_compare_tree, comparison)
        self._fill_tree(self.operation_tree, records_frame(self.session.operation_records))
        self._discard_chart()
        if hasattr(self, "model_panel"):
            self.model_panel.refresh()
        self._sync_controls()

    def _loaded(self, frame, source):
        self.session.load(frame, source)
        self.refresh()
        self.tabs.select(self.preview_tab)

    def load_path(self, path, sheet_name=0):
        self.run_job("导入数据", lambda: read_file(path, sheet_name=sheet_name), lambda f: self._loaded(f, str(path)))

    def import_file(self):
        path = filedialog.askopenfilename(parent=self.root, title="打开本地表格", filetypes=[("数据文件", "*.csv *.xlsx *.xls"), ("CSV", "*.csv"), ("Excel", "*.xlsx *.xls")])
        if not path:
            return
        if Path(path).suffix.lower() in {".xlsx", ".xls"}:
            self.run_job("读取工作表列表", lambda: excel_sheets(path), lambda names: self._choose_sheet(path, names))
        else:
            self.load_path(path)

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
        self.load_path(ROOT / "examples" / "iris.csv")

    def export_current(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="导出当前完整数据", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")])
        if path:
            frame = self.session.current
            self.run_job("导出数据", lambda: export_data(frame, path), lambda _: None)

    def _apply(self, label, operation, *, operation_type=None, fields=(), parameters=None):
        frame = self.session.current
        def success(result):
            self.session.commit(result, label, operation_type=operation_type, fields=fields, parameters=parameters)
            self.refresh()
        self.run_job(label, lambda: operation(frame), success)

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

    def deduplicate(self):
        self._apply("整行去重", cleaner.remove_duplicates, operation_type="重复值去重")

    def encode(self):
        def action():
            cols, name = self._selected(), self.encode_var.get()
            if name == "标签编码":
                frame = self.session.current
                def success(pair):
                    result, mapping = pair
                    self.session.commit(result, f"标签编码：{mapping!r}；缺失值编码为 -1",
                                        operation_type="数据标准化/编码", fields=cols,
                                        parameters={"方式": name, "映射": mapping, "缺失值编码": -1})
                    self.refresh()
                self.run_job("标签编码", lambda: cleaner.label_encode(frame, cols), success)
            else:
                fn = cleaner.normalize_data if name.startswith("归一化") else cleaner.one_hot_encode
                self._apply(name + "：" + ", ".join(cols), lambda f: fn(f, cols),
                            operation_type="数据标准化/编码", fields=cols, parameters={"方式": name})
        self.guard(action)

    def undo(self):
        self.guard(lambda: (self.session.undo(), self.refresh(), self.status_var.set("已撤销上一步")))

    def reset(self):
        if messagebox.askyesno("恢复导入数据", "恢复为本次导入时的原始数据？当前清洗结果可通过撤销找回。", parent=self.root):
            self.guard(lambda: (self.session.reset(), self.refresh(), self.status_var.set("已恢复导入数据")))

    def draw_chart(self):
        self.guard(lambda: self._render_chart(select_tab=True))

    def _render_chart(self, *, select_tab=False):
        if self.session.current is None:
            raise ValueError("请先导入数据。")
        figure = generate_chart(
            self.session.current, self.kind_var.get(), self.x_var.get(), self.y_var.get(),
            title=self.chart_title_var.get().strip() or None,
            xlabel=self.chart_xlabel_var.get().strip() or None,
            ylabel=self.chart_ylabel_var.get().strip() or None,
            palette=self.chart_palette_var.get())
        self._discard_chart()
        self.chart_empty.grid_remove()
        self.figure = figure
        self.canvas = FigureCanvasTkAgg(figure, master=self.chart_tab)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.chart_tab, pack_toolbar=False)
        self.toolbar.grid(row=1, column=0, sticky="ew")
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        self._theme_figure(figure)
        self._apply_native_theme(self.chart_tab)
        self.canvas.draw_idle()
        if select_tab:
            # 图表页签属于右侧数据预览 Notebook，不能交给外层 Notebook 选择。
            self.tabs.select(self.preview_tab)
            self.preview_tabs.select(self.chart_tab)
            self.status_var.set("图表已生成，可继续调整样式或导出")
        self._sync_controls()

    def _schedule_chart_preview(self):
        if self.session.current is None or self.figure is None or not hasattr(self, "chart_tab"):
            return
        if self._chart_preview_after is not None:
            self.root.after_cancel(self._chart_preview_after)
        self._chart_preview_after = self.root.after(450, self._preview_chart)

    def _preview_chart(self):
        self._chart_preview_after = None
        if self.busy:
            self._chart_preview_after = self.root.after(300, self._preview_chart)
            return
        try:
            self._render_chart()
            self.status_var.set("图表预览已按当前样式更新")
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

    def close(self):
        if self.busy and not messagebox.askyesno("仍在处理", "当前操作尚未完成，确定退出？未保存的结果将丢失。", parent=self.root):
            return
        self.closed = True
        for tip in self.tooltips:
            tip.hide()
        if self.update_monitor is not None:
            self.update_monitor.close()
        if self._chart_preview_after is not None:
            self.root.after_cancel(self._chart_preview_after)
        self.root.after_cancel(self.poll_id)
        if self.figure:
            self._discard_chart()
        if hasattr(self, "model_panel"):
            self.model_panel.dispose()
        self.root.destroy()


class ThemeSettingsDialog:
    """设置内即时预览主题，取消恢复，保存写入用户配置。"""
    def __init__(self, app):
        self.app = app
        self.previous = app.theme_key
        self.win = tk.Toplevel(app.root)
        self.win.title("DataOmni 设置")
        self.win.transient(app.root)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        panel = ttk.Frame(self.win, padding=24)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="界面主题", style="Section.TLabel").pack(anchor="w")
        ttk.Label(panel, text=f"智数全析 DataOmni {__version__}", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(panel, text="选择浅色或深色工作表面；点击主题可即时预览。",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 12))
        self.selected = tk.StringVar(value=self.previous)
        for key, spec in THEMES.items():
            ttk.Radiobutton(panel, text=spec["label"], value=key, variable=self.selected,
                            command=self.preview).pack(anchor="w", fill="x", pady=3)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(20, 0))
        ttk.Button(buttons, text="取消", command=self.cancel).pack(side="right")
        ttk.Button(buttons, text="保存", command=self.save, style="Primary.TButton").pack(side="right", padx=(0, 8))
        app._apply_native_theme(self.win)
        self.win.grab_set()
        self.win.update_idletasks()
        self.win.minsize(app.px(360), self.win.winfo_reqheight())

    def preview(self):
        self.app.set_theme(self.selected.get())
        self.app.status_var.set("主题预览中；保存后下次启动继续使用")

    def cancel(self):
        self.app.set_theme(self.previous)
        self.app.status_var.set("主题更改已取消")
        self.win.destroy()
        self.app.settings_window = None

    def save(self):
        try:
            save_theme(self.selected.get())
        except Exception as exc:
            self.app.error(exc)
            return
        self.app.theme_key = self.selected.get()
        self.app.status_var.set("界面主题已保存")
        self.win.destroy()
        self.app.settings_window = None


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
        self.app.run_job(label, wrapped, finish)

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
    import sys
    # 独立验收入口同时随冻结程序分发，允许在没有 Python 的环境检查资源与功能。
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from frozen_smoke import run
        return run(Path(sys.argv[2]))
    enable_windows_dpi()
    root = tk.Tk()
    app = DataOmniApp(root)
    app.start_update_check()
    root.mainloop()


if __name__ == "__main__":
    raise SystemExit(main())
