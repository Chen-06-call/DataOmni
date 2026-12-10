"""智数全析 DataOmni：运行 python main_gui.py。业务处理不依赖此模块。"""
from __future__ import annotations

import gc
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from pandas.api.types import is_numeric_dtype, is_bool_dtype

import data_cleaner as cleaner
from chart_generator import CHART_TYPES, generate_chart, save_chart
from data_session import DataSession
from file_converter import (detect_encoding, excel_sheets, export_data, read_file,
                            read_text, summarize_data)
from model_gui import ModelPanel

ROOT = Path(__file__).resolve().parent
BLUE, WHITE, SURFACE, BORDER, INK, MUTED = "#0f62fe", "#ffffff", "#f4f4f4", "#e0e0e0", "#161616", "#525252"


def enable_windows_dpi():
    """使 Tk 窗口坐标与实际像素一致，避免 Windows 缩放造成截图和布局错位。"""
    import sys
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)


class DataOmniApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.session = DataSession()
        self.busy = False
        self.closed = False
        self.results = queue.Queue()
        self.controls = []
        self.canvas = self.figure = self.toolbar = None
        self.txt_window = None
        self.root.title("智数全析 DataOmni | 数据分析工作台")
        self.root.geometry("1280x840")
        self.root.minsize(1040, 700)
        self.root.configure(bg=WHITE)
        self._style()
        self._build()
        self._sync_controls()
        self.poll_id = self.root.after(80, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _style(self):
        families = set(tkfont.families(self.root))
        self.font = next((f for f in ("IBM Plex Sans", "Microsoft YaHei UI", "Microsoft YaHei") if f in families), "TkDefaultFont")
        # 全局 *Font 选项会覆盖 ttk 的标题字号；只配置命名字体。
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family=self.font, size=-14)
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", font=(self.font, -14), background=WHITE, foreground=INK)
        s.configure("TFrame", background=WHITE)
        s.configure("Surface.TFrame", background=SURFACE)
        s.configure("TLabel", background=WHITE, foreground=INK)
        s.configure("Muted.TLabel", foreground=MUTED, font=(self.font, -12))
        s.configure("Title.TLabel", font=(self.font, -24))
        s.configure("Section.TLabel", font=(self.font, -16))
        s.configure("TButton", padding=(12, 8), borderwidth=1, relief="flat", background=SURFACE)
        s.map("TButton", background=[("disabled", BORDER), ("pressed", BORDER), ("active", BORDER)],
              foreground=[("disabled", MUTED)], bordercolor=[("focus", BLUE)])
        s.configure("Primary.TButton", background=BLUE, foreground=WHITE, bordercolor=BLUE)
        s.map("Primary.TButton", background=[("disabled", BORDER), ("pressed", "#002d9c"), ("active", "#0050e6")],
              foreground=[("disabled", MUTED), ("!disabled", WHITE)], bordercolor=[("focus", INK)])
        s.configure("TEntry", padding=8, fieldbackground=SURFACE, bordercolor=BORDER)
        s.configure("TCombobox", padding=4, fieldbackground=SURFACE, bordercolor=BORDER, arrowsize=16)
        for name in ("TEntry", "TCombobox"):
            s.map(name, bordercolor=[("invalid", "#da1e28"), ("focus", BLUE)])
        s.configure("Treeview", background=WHITE, fieldbackground=WHITE, rowheight=32, borderwidth=0)
        s.configure("Treeview.Heading", font=(self.font, -14), background=SURFACE, padding=(8, 8))
        s.map("Treeview", background=[("selected", BLUE)], foreground=[("selected", WHITE)])
        s.configure("TNotebook", background=WHITE, borderwidth=0)
        s.configure("TNotebook.Tab", padding=(16, 8), background=SURFACE)
        s.map("TNotebook.Tab", background=[("selected", WHITE)], foreground=[("selected", BLUE)])
        s.configure("Quality.Horizontal.TProgressbar", background=BLUE, troughcolor=BORDER, borderwidth=0)

    def _button(self, parent, text, command, *, rule="always", primary=False):
        b = ttk.Button(parent, text=text, command=command,
                       style="Primary.TButton" if primary else "TButton")
        self.controls.append((b, rule, "normal"))
        return b

    def _combo(self, parent, variable, values, *, rule="always", width=20):
        b = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", width=width)
        self.controls.append((b, rule, "readonly"))
        return b

    def _build(self):
        header = ttk.Frame(self.root, padding=(24, 16))
        header.pack(fill="x")
        ttk.Label(header, text="智数全析", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="DataOmni  /  数据分析工作台", style="Muted.TLabel").pack(side="left", padx=16)
        self._button(header, "打开 CSV / Excel", self.import_file, primary=True).pack(side="right")
        self._button(header, "TXT 转换", self.open_txt).pack(side="right", padx=8)
        self._button(header, "体验鸢尾花示例", self.load_sample).pack(side="right")
        ttk.Separator(self.root).pack(fill="x")

        info = ttk.Frame(self.root, padding=(24, 12))
        info.pack(fill="x")
        self.summary_var = tk.StringVar(value="从本地文件开始，或打开公开鸢尾花示例")
        ttk.Label(info, textvariable=self.summary_var, style="Section.TLabel").pack(side="left")
        self._button(info, "导出当前数据", self.export_current, rule="data").pack(side="right")
        self._button(info, "恢复导入数据", self.reset, rule="data").pack(side="right", padx=8)
        self._button(info, "撤销上一步", self.undo, rule="undo").pack(side="right")

        quality = ttk.Frame(self.root, padding=(24, 0, 24, 12))
        quality.pack(fill="x")
        self.quality_var = tk.StringVar(value="缺失概览：导入后显示真实统计")
        ttk.Label(quality, textvariable=self.quality_var, style="Muted.TLabel").pack(side="left")
        self.quality_bar = ttk.Progressbar(quality, length=240, style="Quality.Horizontal.TProgressbar", maximum=100)
        self.quality_bar.pack(side="right")

        body = ttk.Panedwindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        left_outer = ttk.Frame(body, width=312)
        body.add(left_outer, weight=0)
        scroll = tk.Canvas(left_outer, bg=WHITE, highlightthickness=0, width=300)
        bar = ttk.Scrollbar(left_outer, orient="vertical", command=scroll.yview)
        bar.pack(side="right", fill="y")
        scroll.pack(fill="both", expand=True)
        scroll.configure(yscrollcommand=bar.set)
        left = ttk.Frame(scroll, padding=(0, 0, 16, 8))
        slot = scroll.create_window((0, 0), window=left, anchor="nw")
        left.bind("<Configure>", lambda e: scroll.configure(scrollregion=scroll.bbox("all")))
        scroll.bind("<Configure>", lambda e: scroll.itemconfigure(slot, width=e.width))

        def wheel(event):
            if str(event.widget).startswith(str(left_outer)):
                scroll.yview_scroll(-int(event.delta / 120), "units")
        self.root.bind("<MouseWheel>", wheel, add=True)
        ttk.Label(left, text="目标分析字段", style="Section.TLabel").pack(anchor="w")
        ttk.Label(left, text="可多选；向下滚动可见编码与绘图设置", style="Muted.TLabel").pack(anchor="w", pady=(4, 8))
        fields_frame = ttk.Frame(left)
        fields_frame.pack(fill="x")
        self.fields = tk.Listbox(fields_frame, selectmode="extended", exportselection=False, height=5,
                                 bg=SURFACE, fg=INK, selectbackground=BLUE, selectforeground=WHITE,
                                 relief="flat", highlightthickness=1, highlightcolor=BLUE, highlightbackground=BORDER,
                                 activestyle="dotbox", font=(self.font, -14))
        self.fields.pack(side="left", fill="both", expand=True)
        fs = ttk.Scrollbar(fields_frame, command=self.fields.yview)
        fs.pack(side="right", fill="y")
        self.fields.configure(yscrollcommand=fs.set)
        self.controls.append((self.fields, "data", "normal"))
        field_buttons = ttk.Frame(left)
        field_buttons.pack(fill="x", pady=8)
        self._button(field_buttons, "全选字段", lambda: self.fields.selection_set(0, "end"), rule="data").pack(side="left")
        self._button(field_buttons, "仅选数值", self.select_numeric, rule="data").pack(side="left", padx=8)

        self._section(left, "基础清洗")
        self.missing_var = tk.StringVar(value="均值填充")
        self._combo(left, self.missing_var, ["删除缺失行", "均值填充", "中位数填充", "众数填充", "自定义填充"], rule="data").pack(fill="x", pady=(8, 4))
        self.custom_var = tk.StringVar()
        self.custom_entry = ttk.Entry(left, textvariable=self.custom_var)
        self.custom_entry.pack(fill="x", pady=4)
        self.controls.append((self.custom_entry, "custom", "normal"))
        self.missing_var.trace_add("write", lambda *_: self._sync_controls())
        ttk.Label(left, text="自定义值仅在选择自定义填充时启用", style="Muted.TLabel").pack(anchor="w")
        self._button(left, "处理缺失值", self.clean_missing, rule="data").pack(fill="x", pady=8)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=4)
        self.outlier_var, self.outlier_action_var = tk.StringVar(value="箱线图法"), tk.StringVar(value="删除异常行")
        self._combo(row, self.outlier_var, ["箱线图法", "3σ 原则"], rule="data", width=11).pack(side="left", fill="x", expand=True)
        self._combo(row, self.outlier_action_var, ["删除异常行", "中位数替换"], rule="data", width=12).pack(side="left", fill="x", expand=True, padx=(8, 0))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=4)
        self._button(row, "识别异常值", self.inspect_outliers, rule="data").pack(side="left", fill="x", expand=True)
        self._button(row, "处理异常值", self.clean_outliers, rule="data").pack(side="left", fill="x", expand=True, padx=(8, 0))
        self._button(left, "整行重复值一键去重", self.deduplicate, rule="data").pack(fill="x", pady=8)
        self.encode_var = tk.StringVar(value="归一化 [0, 1]")
        self._combo(left, self.encode_var, ["归一化 [0, 1]", "独热编码", "标签编码"], rule="data").pack(fill="x", pady=4)
        self._button(left, "应用标准化 / 编码", self.encode, rule="data").pack(fill="x", pady=8)

        self._section(left, "统计可视化")
        self.kind_var, self.x_var, self.y_var = tk.StringVar(value="直方图"), tk.StringVar(), tk.StringVar()
        self._combo(left, self.kind_var, list(CHART_TYPES), rule="data").pack(fill="x", pady=8)
        ttk.Label(left, text="X / 分类字段", style="Muted.TLabel").pack(anchor="w")
        self.x_combo = self._combo(left, self.x_var, [], rule="data")
        self.x_combo.pack(fill="x", pady=4)
        ttk.Label(left, text="Y 字段（仅散点图需要）", style="Muted.TLabel").pack(anchor="w")
        self.y_combo = self._combo(left, self.y_var, [], rule="scatter")
        self.y_combo.pack(fill="x", pady=4)
        self.kind_var.trace_add("write", lambda *_: self._sync_controls())
        self._button(left, "生成图表", self.draw_chart, rule="data", primary=True).pack(fill="x", pady=8)
        self._button(left, "保存图表图片", self.save_figure, rule="figure").pack(fill="x")
        ttk.Label(left, text="分类图按数量统计，最多展示 15 类；\n其余合并，缺失值不计入分类占比。", style="Muted.TLabel").pack(anchor="w", pady=8)

        right = ttk.Frame(body, padding=(16, 0, 0, 0))
        body.add(right, weight=1)
        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill="both", expand=True)
        self.preview_tab = ttk.Frame(self.tabs, padding=(0, 12, 0, 0))
        self.schema_tab = ttk.Frame(self.tabs, padding=(0, 12, 0, 0))
        self.chart_tab = ttk.Frame(self.tabs, padding=(0, 12, 0, 0))
        self.log_tab = ttk.Frame(self.tabs, padding=(0, 12, 0, 0))
        for panel, text in ((self.preview_tab, "数据预览"), (self.schema_tab, "字段与缺失"), (self.chart_tab, "图表预览"), (self.log_tab, "操作记录")):
            self.tabs.add(panel, text=text)
        ttk.Label(self.preview_tab, text="前 10 行预览。清洗、绘图和导出始终使用完整数据。", style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        self.data_tree = self._tree(self.preview_tab)
        self.schema_tree = self._tree(self.schema_tab)
        self.chart_empty = ttk.Label(self.chart_tab, text="选择图表类型和字段，然后点击「生成图表」。", style="Muted.TLabel")
        self.chart_empty.pack(pady=48)
        self.log = tk.Text(self.log_tab, wrap="word", state="disabled", bg=WHITE, fg=INK,
                           relief="flat", padx=16, pady=16, font=(self.font, -14))
        self.log.pack(fill="both", expand=True)
        self.model_tab = ttk.Frame(self.tabs, padding=(0, 12, 0, 0))
        self.tabs.add(self.model_tab, text="智能建模")
        self.model_panel = ModelPanel(self, self.model_tab)
        footer = ttk.Frame(self.root, padding=(24, 8))
        # 底部状态先占位，避免窄窗口下被表格的请求高度挤出。
        footer.pack(side="bottom", fill="x", before=body)
        self.status_var = tk.StringVar(value="就绪  |  所有处理在本地完成")
        ttk.Label(footer, textvariable=self.status_var, style="Muted.TLabel").pack(side="left", fill="x", expand=True)
        self.spinner = ttk.Progressbar(footer, mode="indeterminate", length=120)
        self.spinner.pack(side="right")

    @staticmethod
    def _section(parent, text):
        ttk.Separator(parent).pack(fill="x", pady=12)
        ttk.Label(parent, text=text, style="Section.TLabel").pack(anchor="w")

    @staticmethod
    def _tree(parent):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        v = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        h = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=v.set, xscrollcommand=h.set)
        tree.grid(row=0, column=0, sticky="nsew")
        v.grid(row=0, column=1, sticky="ns")
        h.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    @staticmethod
    def _fill_tree(tree, frame):
        tree.delete(*tree.get_children())
        ids = [f"c{i}" for i in range(len(frame.columns))]
        tree.configure(columns=ids)
        for ident, column in zip(ids, frame.columns):
            tree.heading(ident, text=str(column))
            tree.column(ident, width=max(128, min(240, len(str(column)) * 12)), minwidth=96, stretch=False)
        for i, row in enumerate(frame.itertuples(index=False, name=None)):
            values = ["（缺失）" if pd.isna(v) else str(v)[:200] for v in row]
            tree.insert("", "end", values=values, tags=("even" if i % 2 == 0 else "odd",))
        tree.tag_configure("odd", background=SURFACE)

    def _sync_controls(self):
        data = self.session.current is not None
        rules = {"always": True, "data": data, "undo": self.session.previous is not None,
                 "figure": self.figure is not None, "custom": data and self.missing_var.get() == "自定义填充",
                 "scatter": data and self.kind_var.get() == "散点图"}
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
        self.chart_empty.pack(pady=48)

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

    def _apply(self, label, operation):
        frame = self.session.current
        def success(result):
            self.session.commit(result, label)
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
            self._apply(name + "：" + ", ".join(cols), lambda f: cleaner.handle_missing(f, strategy, cols, value))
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
                        lambda f: cleaner.handle_outliers(f, cols, method, operation))
        self.guard(action)

    def deduplicate(self):
        self._apply("整行去重", cleaner.remove_duplicates)

    def encode(self):
        def action():
            cols, name = self._selected(), self.encode_var.get()
            if name == "标签编码":
                frame = self.session.current
                def success(pair):
                    result, mapping = pair
                    self.session.commit(result, f"标签编码：{mapping!r}；缺失值编码为 -1")
                    self.refresh()
                self.run_job("标签编码", lambda: cleaner.label_encode(frame, cols), success)
            else:
                fn = cleaner.normalize_data if name.startswith("归一化") else cleaner.one_hot_encode
                self._apply(name + "：" + ", ".join(cols), lambda f: fn(f, cols))
        self.guard(action)

    def undo(self):
        self.guard(lambda: (self.session.undo(), self.refresh(), self.status_var.set("已撤销上一步")))

    def reset(self):
        if messagebox.askyesno("恢复导入数据", "恢复为本次导入时的原始数据？当前清洗结果可通过撤销找回。", parent=self.root):
            self.guard(lambda: (self.session.reset(), self.refresh(), self.status_var.set("已恢复导入数据")))

    def draw_chart(self):
        def action():
            # Matplotlib/Tk 渲染只在主线程发生。
            figure = generate_chart(self.session.current, self.kind_var.get(), self.x_var.get(), self.y_var.get())
            self._discard_chart()
            self.chart_empty.pack_forget()
            self.figure = figure
            self.canvas = FigureCanvasTkAgg(figure, master=self.chart_tab)
            self.toolbar = NavigationToolbar2Tk(self.canvas, self.chart_tab, pack_toolbar=False)
            self.toolbar.pack(side="bottom", fill="x")
            self.canvas.get_tk_widget().pack(fill="both", expand=True)
            self.canvas.draw()
            self.tabs.select(self.chart_tab)
            self.status_var.set("图表已生成，可保存图片")
            self._sync_controls()
        self.guard(action)

    def save_figure(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="保存图表", defaultextension=".png", filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("SVG", "*.svg"), ("PDF", "*.pdf")])
        if path:
            self.guard(lambda: (save_chart(self.figure, path), self.status_var.set("图表已保存：" + path)))

    def open_txt(self):
        if self.txt_window and self.txt_window.win.winfo_exists():
            self.txt_window.win.lift()
            return
        self.txt_window = TxtConverterDialog(self)

    def close(self):
        if self.busy and not messagebox.askyesno("仍在处理", "当前操作尚未完成，确定退出？未保存的结果将丢失。", parent=self.root):
            return
        self.closed = True
        self.root.after_cancel(self.poll_id)
        if self.figure:
            self._discard_chart()
        if hasattr(self, "model_panel"):
            self.model_panel.dispose()
        self.root.destroy()


class TxtConverterDialog:
    def __init__(self, app):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("TXT 一键转换 | 预览后确认")
        self.win.geometry("920x600")
        self.win.minsize(760, 520)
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
        ttk.Label(panel, textvariable=self.note, style="Muted.TLabel", wraplength=820).pack(anchor="w", pady=(0, 12))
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
    enable_windows_dpi()
    root = tk.Tk()
    DataOmniApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
