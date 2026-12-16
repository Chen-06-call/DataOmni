"""第二阶段智能建模 Tkinter 面板，业务计算委托给 model_trainer。"""
from __future__ import annotations

import tkinter as tk
from copy import deepcopy
from dataclasses import replace
from tkinter import filedialog, messagebox, ttk
from src.core.file_converter import read_file
from src.ui.ui_widgets import stack, inline, chart_toolbar
from src.ui.field_selectors import CheckFieldList, FieldPicker

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from src.ui.lazy_canvas import LazyFigureCanvasTkAgg as FigureCanvasTkAgg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from pandas.api.types import is_bool_dtype, is_numeric_dtype

from src.core.lazy_import import LazyModule
trainer=LazyModule('src.core.model_trainer')


class ModelPanel:
    def __init__(self, app, parent):
        self.app = app
        self.parent = parent
        self.result = None
        self._figure_cache = {}
        self.canvas = None
        self.toolbar = None
        self.figure = None
        self._build()

    def _build(self):
        px = self.app.px
        panel = ttk.Frame(self.parent, padding=(12, 4))
        stack(panel, stretch=True)
        heading = self.heading = ttk.Frame(panel)
        stack(heading, pady=(0, 6))
        inline(ttk.Label(heading, text="智能建模", style="Section.TLabel"))
        self.mode_var = tk.StringVar(value="单模型训练")
        self.mode_combo = ttk.Combobox(heading, textvariable=self.mode_var,
                                       values=["单模型训练", "多模型对比"], state="readonly", width=13)
        inline(self.mode_combo, padx=(12, 0))
        self.app.add_tooltip(self.mode_combo, "切换单模型训练或在同一测试集上比较多个回归/分类算法")

        # 复用标题工具行，避免额外一行挤压最低尺寸/150% DPI 下的特征与图表。
        offline = self.offline_actions = ttk.Frame(heading)
        inline(offline, padx=(8, 0))
        self.load_model_button = ttk.Button(offline, text="加载模型并预测", style="Model.TButton",
                                            command=lambda: self.app.guard(self.load_and_predict))
        inline(self.load_model_button)
        self.save_model_button = ttk.Button(offline, text="保存模型", style="Model.TButton", state="disabled",
                                            command=lambda: self.app.guard(self.save_model))
        inline(self.save_model_button, padx=(8, 0))
        self.app.add_tooltip(self.load_model_button, "选择可信的 DataOmni .pkl 模型及新 CSV/Excel，在后台批量预测，无需导入训练数据")
        self.app.add_tooltip(self.save_model_button, "保存单模型回归/分类的完整预处理管线、特征顺序和标签映射")

        self.parameter_tab=ttk.Frame(self.app.left_notebook)
        self.app.left_notebook.add(self.parameter_tab,text='建模')
        self.parameter_tab.columnconfigure(0,weight=1);self.parameter_tab.rowconfigure(0,weight=1)
        self.parameter_canvas=tk.Canvas(self.parameter_tab,highlightthickness=0,bg=self.app.colors['canvas'])
        self.parameter_canvas.grid(row=0,column=0,sticky='nsew')
        parameter_scroll=ttk.Scrollbar(self.parameter_tab,command=self.parameter_canvas.yview)
        parameter_scroll.grid(row=0,column=1,sticky='ns');self.parameter_canvas.configure(yscrollcommand=parameter_scroll.set)
        self.parameter_content=ttk.Frame(self.parameter_canvas)
        self.parameter_content.columnconfigure(0,weight=1);self.parameter_content.rowconfigure(1,weight=1)
        parameter_window=self.parameter_canvas.create_window((0,0),window=self.parameter_content,anchor='nw')
        def resize_parameters(event):
            self.parameter_canvas.itemconfigure(parameter_window,width=event.width,height=max(event.height,px(420)))
            self.parameter_canvas.configure(scrollregion=self.parameter_canvas.bbox('all'))
        self.parameter_canvas.bind('<Configure>',resize_parameters)
        self.parameter_content.bind('<Configure>',lambda e:self.parameter_canvas.configure(scrollregion=self.parameter_canvas.bbox('all')))
        self.parameter_canvas.bind('<MouseWheel>',lambda e:self.parameter_canvas.yview_scroll(-int(e.delta/120),'units'))
        options = ttk.Frame(self.parameter_content,padding=(px(12),px(4)))
        options.grid(row=0,column=0,sticky='ew')
        for column in range(3):
            options.columnconfigure(column, weight=0 if column==0 else 1, minsize=px(60) if column==0 else 0)
        self.task_var = tk.StringVar(value="分类")
        self.algorithm_var = tk.StringVar(value="逻辑回归")
        self.target_var = tk.StringVar()
        self.ratio_var = tk.StringVar(value="20")
        self.k_var = tk.StringVar(value="3")
        self.figure_var = tk.StringVar()
        self.format_var = tk.StringVar(value="PNG")
        for i, (label, var, values, width) in enumerate((
                ("任务", self.task_var, ["回归", "分类", "聚类"], 4),
                ("算法", self.algorithm_var, ["逻辑回归", "随机森林分类"], 9),
                ("目标字段", self.target_var, [], 10))):
            group = ttk.Frame(options)
            if i == 0: self.task_group = group
            group.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 8 if i < 2 else 0))
            stack(ttk.Label(group, text=label), pady=(0, px(4)))
            combo = (FieldPicker(group, self.app, var) if i == 2 else
                     ttk.Combobox(group, textvariable=var, values=values, state="readonly", width=width))
            stack(combo)
            setattr(self, ("task_combo", "algorithm_combo", "target_combo")[i], combo)
            if i == 1:
                self.algorithm_checks = CheckFieldList(group, self.app, height=62, columns=2)
                stack(self.algorithm_checks)
                self.algorithm_checks.set_fields(["线性回归", "随机森林回归", "逻辑回归", "随机森林分类"])
                self.algorithm_checks.grid_remove()
        ratio_group = ttk.Frame(options)
        self.ratio_group = ratio_group
        ratio_group.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.ratio_label = ttk.Label(ratio_group, text="测试集比例 (%)")
        inline(self.ratio_label)
        self.ratio_spin = ttk.Spinbox(ratio_group, from_=5, to=50, increment=5, textvariable=self.ratio_var, width=7)
        inline(self.ratio_spin, padx=(8, 0))
        k_group = ttk.Frame(options)
        self.k_group = k_group
        k_group.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.k_label = ttk.Label(k_group, text="聚类数 K")
        inline(self.k_label)
        self.k_spin = ttk.Spinbox(k_group, from_=2, to=20, textvariable=self.k_var, width=7)
        inline(self.k_spin, padx=(8, 0))
        self.profile_button = ttk.Button(options, text="生成群体画像雷达图", command=lambda: self.app.guard(self.generate_cluster_profile),
                                         style="Model.TButton", state="disabled")
        self.profile_button.grid(row=2, column=0, columnspan=3, sticky="ew", padx=(8, 0), pady=(8, 0))
        self.profile_button.grid_remove()
        self.analysis_button=ttk.Button(options,text='解释图 / 切分导出',style='Model.TButton',command=lambda:self.app.guard(self.open_explanation))
        self.analysis_button.grid(row=2,column=0,columnspan=3,sticky='ew',pady=(4,0))
        self.seed_var=tk.StringVar(value='42')
        self.app.add_tooltip(self.profile_button, "使用已训练 K-Means 的原始特征快照，按簇求均值后逐特征 Min-Max；至少 3 个数值特征")

        body = ttk.Frame(panel)
        stack(body, pady=(4, 0), stretch=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(self.parameter_content, padding=(px(12), 0, px(12), px(8)))
        result_viewport = ttk.Frame(body)
        left.grid(row=1, column=0, sticky="nsew")
        result_viewport.grid(row=0, column=0, sticky="nsew")
        result_viewport.columnconfigure(0, weight=1); result_viewport.rowconfigure(0, weight=1)
        self.result_canvas = tk.Canvas(result_viewport, highlightthickness=0, width=px(250), bg=self.app.colors["canvas"])
        self.result_canvas.grid(row=0, column=0, sticky="nsew")
        self.result_scroll = ttk.Scrollbar(result_viewport, command=self.result_canvas.yview)
        self.result_scroll.grid(row=0, column=1, sticky="ns")
        self.result_scroll.grid_remove()
        self.result_canvas.configure(yscrollcommand=self.result_scroll.set)
        right = self.result_content = ttk.Frame(self.result_canvas)
        self.result_window = self.result_canvas.create_window((0, 0), window=right, anchor="nw")
        self.result_canvas.bind("<Configure>", lambda e: self._resize_results())
        right.bind("<Configure>", lambda e: self.result_canvas.configure(scrollregion=self.result_canvas.bbox("all")))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)
        # 小窗口优先保留特征列表与图表空间，操作说明固定高度并可滚动。
        feature_head = ttk.Frame(left)
        feature_head.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        feature_head.columnconfigure(0, weight=1)
        feature_head.columnconfigure(1, weight=1)
        ttk.Label(feature_head, text="特征字段（多选）").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        self.select_all = ttk.Button(feature_head, text="全选", command=self._select_all, style="Model.TButton")
        self.select_all.grid(row=1, column=0, sticky="ew", padx=(0, 3))
        self.clear_features = ttk.Button(feature_head, text="清空", command=lambda: self.features.clear(), style="Model.TButton")
        self.clear_features.grid(row=1, column=1, sticky="ew", padx=(3, 0))
        list_frame = ttk.Frame(left)
        list_frame.grid(row=1, column=0, sticky="nsew")
        self.features = CheckFieldList(list_frame, self.app, height=120)
        list_frame.columnconfigure(0, weight=1); list_frame.rowconfigure(0, weight=1)
        self.features.grid(row=0, column=0, sticky="nsew")
        actions = ttk.Frame(left)
        actions.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        self.start_button = ttk.Button(actions, text="开始建模", command=lambda: self.app.guard(self.start), style="Model.Primary.TButton")
        self.start_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.export_metric_button = ttk.Button(actions, text="导出评估结果", command=lambda: self.app.guard(self.export_metrics), style="Model.TButton")
        self.export_metric_button.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        self.export_prediction_button = ttk.Button(actions, text="导出预测 / 聚类结果", command=lambda: self.app.guard(self.export_predictions), style="Model.TButton")
        self.export_prediction_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.save_figures_button = ttk.Button(actions, text="保存全部图表", command=lambda: self.app.guard(self.save_figures), style="Model.TButton")
        self.save_figures_button.grid(row=2, column=0, sticky="ew", pady=(6, 0), padx=(0, 4))
        self.format_combo = ttk.Combobox(actions, textvariable=self.format_var,
                                        values=["PNG", "JPG", "SVG"], state="readonly", width=10)
        self.format_combo.grid(row=2, column=1, sticky="ew", pady=(6, 0), padx=(4, 0))
        for widget, description in (
            (self.start_button, "使用当前数据和所选特征训练模型，并在测试集上计算评估指标"),
            (self.export_metric_button, "导出当前模型的评估指标为 CSV 或 Excel"),
            (self.export_prediction_button, "导出当前模型的测试集预测或全部聚类结果"),
            (self.save_figures_button, "按所选图片格式保存当前模型的全部配套图表"),
        ):
            self.app.add_tooltip(widget, description)
        self.note_var = tk.StringVar(value="尚未运行模型")
        note_frame = ttk.Frame(left)
        self.note_frame = note_frame
        note_frame.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self.note_text = tk.Text(note_frame, height=2, width=18, wrap="word", relief="flat",
                                 bg=self.app.colors["surface"], fg=self.app.colors["muted"],
                                 font=(self.app.font, -px(12)), insertbackground=self.app.colors["ink"])
        inline(self.note_text, stretch=True)
        note_scroll = ttk.Scrollbar(note_frame, command=self.note_text.yview)
        inline(note_scroll)
        self.note_text.configure(yscrollcommand=note_scroll.set)
        def update_note(*_):
            self.note_text.configure(state="normal")
            self.note_text.delete("1.0", "end")
            self.note_text.insert("1.0", self.note_var.get())
            self.note_text.configure(state="disabled")
        self.note_var.trace_add("write", update_note)
        update_note()

        result_head = ttk.Frame(right)
        stack(result_head, pady=(0, 4))
        inline(ttk.Label(result_head, text="评估结果"))
        self.figure_combo = ttk.Combobox(result_head, textvariable=self.figure_var, values=[], state="readonly", width=16)
        inline(self.figure_combo)
        self.figure_combo.bind("<<ComboboxSelected>>", lambda _event: self._show_figure())
        self.cache_figure_button = ttk.Button(result_head,text="缓存当前模型图",command=lambda:self.app.guard(self.cache_current_figure),style="Compact.TButton")
        inline(self.cache_figure_button,padx=4)
        self.app.add_tooltip(self.cache_figure_button,"复制当前模型图到可视化多视图缓存，支持切换、拼图、导出与固定加入报告")
        metric_holder = ttk.Frame(right, height=px(150))
        self.metric_holder = metric_holder
        stack(metric_holder)
        metric_holder.grid_propagate(False)
        self.metric_tree = self.app._tree(metric_holder)
        self.chart_frame = ttk.Frame(right, height=px(220))
        stack(self.chart_frame, pady=(8, 0), stretch=True)
        self.chart_frame.grid_propagate(False)
        self.chart_frame.columnconfigure(0, weight=1)
        self.chart_frame.rowconfigure(0, weight=1)
        self.chart_placeholder = ttk.Label(self.chart_frame, text="模型运行后显示配套图表。", style="Muted.TLabel")
        self.chart_placeholder.grid(row=0, column=0, sticky="nsew")
        self.chart_placeholder.configure(anchor="center")
        self.task_var.trace_add("write", lambda *_: self._task_changed())
        self.target_var.trace_add("write", lambda *_: self._exclude_target())
        self.algorithm_var.trace_add("write", lambda *_: self._exclude_target())
        self.mode_var.trace_add("write", lambda *_: self._mode_changed())
        self._task_changed()
        self.parent.bind("<Configure>", lambda e: self._resize_results(), add=True)

    def apply_theme(self):
        """把主题 token 同步到建模页的 Tk 原生控件和 Matplotlib 画布。

        主窗口的 ttk 样式由 DataOmniApp 统一刷新；建模页额外持有
        Listbox、Text、FigureCanvas 和导航工具栏，因此在主题即时预览时
        需要显式更新这些控件，避免深色主题残留白色背景。
        """
        colors = self.app.colors
        self.features.apply_theme()
        self.algorithm_checks.apply_theme()
        self.result_canvas.configure(bg=colors["canvas"])
        try:
            self.note_text.configure(
                bg=colors["surface"], fg=colors["muted"],
                insertbackground=colors["ink"],
                selectbackground=colors["brand"],
                selectforeground=colors["selection_fg"],
            )
        except tk.TclError:
            pass
        if self.figure is not None:
            self.app._theme_figure(self.figure)
            self._theme_comparison_labels()
            if self.canvas is not None:
                self.canvas.draw_idle()

    def _task_changed(self):
        task = self.task_var.get()
        algorithms = {"回归": ["线性回归", "随机森林回归"],
                      "分类": ["逻辑回归", "随机森林分类"], "聚类": ["K-Means"]}[task]
        self.algorithm_combo.configure(values=algorithms)
        if self.algorithm_var.get() not in algorithms:
            self.algorithm_var.set(algorithms[0])
        self.algorithm_checks.set_reasons({name: f"该算法不适合当前{task}任务；请切换任务类型"
                                          for name in self.algorithm_checks.names if name not in algorithms})
        # 仅在切换任务时默认勾选适配算法；普通状态同步不能重选用户已清空的选项。
        if getattr(self, "_comparison_task", None) != task:
            names = algorithms+[name for name in self.algorithm_checks.names if name not in algorithms]
            self.algorithm_checks.set_fields(names, selected=algorithms,
                                             reasons={name: f"该算法不适合当前{task}任务；请切换任务类型"
                                                      for name in names if name not in algorithms})
            self._comparison_task = task
        self.mode_combo.configure(values=["单模型训练"] if task == "聚类" else ["单模型训练", "多模型对比"])
        if task == "聚类" and self.mode_var.get() != "单模型训练":
            self.mode_var.set("单模型训练")
        self._show_mode_controls()
        supervised = task != "聚类"
        state = "normal" if supervised else "disabled"
        self.target_combo.configure(state="readonly" if supervised else "disabled")
        self.ratio_spin.configure(state=state)
        self.ratio_label.configure(state=state)
        self.k_spin.configure(state="normal" if task == "聚类" else "disabled")
        self.k_label.configure(state="normal" if task == "聚类" else "disabled")
        self.profile_button.grid() if task == "聚类" else self.profile_button.grid_remove()
        self.analysis_button.grid_remove() if task=='聚类' or self.mode_var.get()=='多模型对比' else self.analysis_button.grid()
        self._refresh_target_values()
        self._exclude_target()

    def _show_mode_controls(self):
        comparison = self.mode_var.get() == "多模型对比"
        if comparison:
            self.analysis_button.grid_remove()
            self.algorithm_combo.grid_remove()
            self.algorithm_checks.grid()
            self.note_frame.grid_remove()
            self.metric_holder.configure(height=self.app.px(132))
            self.ratio_group.grid(in_=self.task_group.master, row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
            self.k_group.grid_remove()
            # 对比模式保留必需的对比表/图导出，单模型预测入口切回单模型即可使用。
            # 减少一行操作，最低窗口仍保留可滚动特征区域。
            self.export_prediction_button.grid_remove()
            self.save_figures_button.grid_configure(row=1)
            self.format_combo.grid_configure(row=1)
        else:
            if self.task_var.get()!='聚类':self.analysis_button.grid()
            self.algorithm_checks.grid_remove()
            self.algorithm_combo.grid()
            self.note_frame.grid()
            self.metric_holder.configure(height=self.app.px(150))
            self.ratio_group.grid(in_=self.task_group.master, row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
            if self.task_var.get()=='聚类':
                self.k_group.grid();self.ratio_group.grid_remove()
            else:self.k_group.grid_remove()
            self.export_prediction_button.grid()
            self.save_figures_button.grid_configure(row=2)
            self.format_combo.grid_configure(row=2)
        self.start_button.configure(text="开始对比" if comparison else "开始建模")
        self._resize_results()

    def _resize_results(self):
        if not hasattr(self, "metric_holder"): return
        narrow=self.parent.winfo_width()<self.app.px(600)
        self.offline_actions.grid_configure(row=1 if narrow else 0,column=0 if narrow else 2,columnspan=3 if narrow else 1,sticky='w',pady=(self.app.px(4),0) if narrow else 0)
        comparison = self.mode_var.get() == "多模型对比"
        portrait = self.result is not None and self.result.task == "聚类" and self.figure_var.get() == "群体画像雷达图"
        compact = comparison and self.app.root.winfo_height() < self.app.px(800)
        self.metric_holder.configure(height=self.app.px(112 if portrait else 132 if comparison else 150))
        width, height = self.result_canvas.winfo_width(), self.result_canvas.winfo_height()
        # 对比模式小窗口使用局部结果滚动，保留表格两行和图表真实高度，不压成细线。
        if compact or portrait:
            self.result_scroll.grid()
            height = max(height, self.app.px(580 if portrait else 410))
        else:
            self.result_scroll.grid_remove()
            self.result_canvas.yview_moveto(0)
        self.result_canvas.itemconfigure(self.result_window, width=max(1, width), height=max(1, height))
        columns = 1 if width < self.app.px(500) else 2
        if self.algorithm_checks.columns != columns:
            self.algorithm_checks.columns = columns
            for i, button in enumerate(self.algorithm_checks.buttons):
                button.grid_configure(row=i//columns, column=i%columns)
            for i in range(2):
                self.algorithm_checks.content.columnconfigure(i, weight=1 if i < columns else 0,
                                                              uniform="check-fields" if columns == 2 else "", minsize=0)

    def _theme_comparison_labels(self):
        if isinstance(self.result, trainer.ModelComparisonResult) and self.figure is not None:
            for axis in self.figure.axes:
                for text in axis.texts: text.set_color(self.app.colors["ink"])

    def _mode_changed(self):
        if not hasattr(self, "start_button"): return
        self._task_changed()
        self.sync()

    def _exclude_target(self):
        frame = self.app.session.current
        reasons = {}
        for c in self.features.names:
            if frame is not None and c not in frame.columns:
                reasons[c] = "字段已变更，正在刷新"
            elif self.task_var.get() != "聚类" and c == self.target_var.get():
                reasons[c] = "该字段是目标 Y，不能作为特征 X，以防数据泄露"
            elif self.task_var.get() in {"回归", "聚类"} and frame is not None and (not is_numeric_dtype(frame[c]) or is_bool_dtype(frame[c])):
                reasons[c] = "该字段不是数值类型；请先在清洗页编码后再选择"
        self.features.set_reasons(reasons)

    def _refresh_target_values(self):
        frame = self.app.session.current
        columns = list(frame.columns) if frame is not None else []
        self.target_combo.configure(values=columns)
        self.target_combo.set_reasons({c: "回归目标必须是数值字段" for c in columns
                                       if self.task_var.get() == "回归" and (not is_numeric_dtype(frame[c]) or is_bool_dtype(frame[c]))}, choose=False)
        valid = [c for c in columns if c not in self.target_combo.reasons]
        if self.target_var.get() not in valid:
            preferred = next((c for c in reversed(columns)
                              if not is_numeric_dtype(frame[c]) or is_bool_dtype(frame[c])),
                             columns[-1] if columns else "") if frame is not None else ""
            self.target_var.set(preferred if preferred in valid else (valid[-1] if valid else ""))

    def refresh(self):
        frame = self.app.session.current
        self._refresh_target_values()
        columns = list(frame.columns) if frame is not None else []
        self.features.set_fields(columns, selected=[c for c in columns if self.task_var.get() == "聚类" or c != self.target_var.get()])
        self._exclude_target()
        self._refresh_target_values()
        self._clear_result()
        self.sync()

    def sync(self):
        has_data = self.app.session.current is not None
        busy = self.app.busy
        state = "normal" if has_data and not busy else "disabled"
        for widget in (self.task_combo, self.algorithm_combo, self.target_combo,
                       self.ratio_spin, self.k_spin, self.features, self.select_all, self.clear_features,
                       self.start_button, self.mode_combo, self.algorithm_checks):
            try:
                widget.configure(state=state)
            except tk.TclError:
                pass
        if has_data and not busy:
            self._task_changed()
            self.task_combo.configure(state="readonly")
            self.algorithm_combo.configure(state="readonly")
            self.mode_combo.configure(state="readonly")
        result_state = "normal" if self.result is not None and not busy else "disabled"
        for widget in (self.export_metric_button, self.export_prediction_button, self.save_figures_button):
            widget.configure(state=result_state)
        self.cache_figure_button.configure(state=result_state)
        self.figure_combo.configure(state="readonly" if self.result and not busy else "disabled")
        self.format_combo.configure(state="readonly" if self.result and not busy else "disabled")
        profile_ready = (self.result is not None and self.result.task == "聚类" and self.result.algorithm == "K-Means"
                         and self.task_var.get() == "聚类" and not busy)
        self.profile_button.configure(state="normal" if profile_ready else "disabled")
        save_ready = (self.result is not None and not isinstance(self.result, trainer.ModelComparisonResult)
                      and self.result.task in {"回归", "分类"} and not busy)
        self.save_model_button.configure(state="normal" if save_ready else "disabled")
        self.load_model_button.configure(state="disabled" if busy else "normal")
        self.analysis_button.configure(state='normal' if save_ready else 'disabled')

    def _select_all(self):
        # 监督学习的目标字段不能参与自身预测；全选仅覆盖有效特征。
        self._exclude_target()
        self.features.select_all()

    def _selected_features(self):
        selected = [self.features.get(i) for i in self.features.curselection()]
        if not selected:
            raise ValueError("请至少选择一个特征字段。")
        if self.task_var.get() != "聚类" and self.target_var.get() in selected:
            raise ValueError("目标字段不能同时作为特征，请调整字段选择。")
        return selected

    def start(self):
        frame = self.app.session.current
        if frame is None:
            raise ValueError("请先导入数据。")
        task = self.task_var.get()
        features = self._selected_features()
        algorithm = self.algorithm_var.get()
        comparison = self.mode_var.get() == "多模型对比"
        algorithms = self.algorithm_checks.selected()
        if comparison and len(algorithms) < 2:
            raise ValueError("多模型对比请至少勾选两个适配的算法。")
        target = self.target_var.get()
        if task != "聚类" and not self.target_var.get():
            raise ValueError("请选择目标字段。")
        try:
            ratio = float(self.ratio_var.get()) / 100 if task != "聚类" else .2
            k = int(self.k_var.get()) if task == "聚类" else 3
        except ValueError as exc:
            raise ValueError("测试集比例和 K 值必须填写有效数字。") from exc
        snapshot = frame.copy(deep=True)
        seed=int(self.seed_var.get())
        def work():
            if comparison:
                return trainer.train_models(snapshot, target, features, algorithms, task, ratio,seed)
            if task == "回归":
                return trainer.train_regression(snapshot, target, features, algorithm, ratio,seed)
            if task == "分类":
                return trainer.train_classification(snapshot, target, features, algorithm, ratio,seed)
            return trainer.train_clustering(snapshot, features, k,seed,cancelled=self.app.job_cancelled,progress=self.app.job_progress)
        self._clear_result()
        self.note_var.set("正在按相同测试集逐个训练，请稍候。" if comparison else "模型训练中，结果生成后会显示在右侧。")
        self.app.run_job("多模型对比" if comparison else "智能建模", work, self._show_result,
                         on_error=lambda exc: self.note_var.set("建模失败：" + str(exc)))

    def _clear_result(self):
        self._clear_figure()
        self.result = None
        self.app._fill_tree(self.metric_tree, pd.DataFrame(columns=["指标", "数值", "说明"]))
        self.figure_combo.configure(values=[])
        self.figure_var.set("")
        self.note_var.set("数据已更新，请重新运行模型。" if self.app.session.current is not None else "尚未导入数据")

    def open_explanation(self):
        result=self.result
        if result is None or isinstance(result,trainer.ModelComparisonResult) or result.task not in ('回归','分类'):
            raise ValueError('请先完成单模型回归或分类训练，再解释模型。')
        win,p=self.app._new_engineering_window('模型解释与数据集导出',680,510);self.explain_window=win
        ttk.Label(p,text=result.algorithm+' · 模型解释',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(p,text='线性系数已自动加入图表列表。置换重要性使用留出测试集，不会重新训练。\n选择 1–2 个数值特征可生成各自的 PDP，空选时仅计算置换重要性。',style='Muted.TLabel',wraplength=self.app.px(620)).grid(row=1,column=0,sticky='w',pady=12)
        fields=CheckFieldList(p,self.app,height=150,columns=2);fields.grid(row=2,column=0,sticky='ew')
        numeric=[c for c in result.feature_names if pd.api.types.is_numeric_dtype(result.explain_X[c])]
        fields.set_fields(result.feature_names,reasons={c:'PDP 仅接受数值字段' for c in result.feature_names if c not in numeric})
        self.pdp_fields=fields
        note=tk.StringVar(value='解释图可通过原模型图片导出、下拉切换与报告入口使用。')
        ttk.Label(p,textvariable=note,wraplength=self.app.px(620),style='Muted.TLabel').grid(row=3,column=0,sticky='w',pady=12)
        def go():
            chosen=fields.selected()
            if len(chosen)>2:raise ValueError('PDP 最多选择两个数值特征。')
            # Worker needs model/test snapshots, never the UI-attached Figures.
            snapshot=replace(result,figures={})
            def finish(figures):
                if self.result is not result:
                    for fig in figures.values():fig.clear()
                    return
                self._clear_figure()
                for name,fig in figures.items():
                    old=result.figures.get(name)
                    if old is not None:old.clear()
                    result.figures[name]=fig
                self.figure_combo.configure(values=list(result.figures));self.figure_var.set(next(iter(figures)));self._show_figure();self.sync()
                note.set('解释图已生成，可保存或生成报告。');return note.get()
            self.app.run_job('计算置换重要性 / PDP',lambda:trainer.explain_model(snapshot,chosen),finish)
        self.explain_generate_button=ttk.Button(p,text='生成置换重要性 / 所选 PDP',command=lambda:self.app.guard(go),style='Primary.TButton');self.explain_generate_button.grid(row=4,column=0,sticky='w')
        ttk.Button(p,text='导出真实训练集 / 测试集',command=lambda:self.app.guard(lambda:self.app.export_model_split(win))).grid(row=5,column=0,sticky='w',pady=10)
        row=ttk.Frame(p);row.grid(row=6,column=0,sticky='w');ttk.Label(row,text='下次训练使用随机种子').pack(side='left');ttk.Entry(row,textvariable=self.seed_var,width=10).pack(side='left',padx=8)
        self.app._apply_native_theme(win)

    def cache_current_figure(self):
        if self.result is None or self.figure is None:
            raise ValueError("请先完成模型训练并选择一张评估图。")
        from copy import deepcopy
        from src.core.multi_views import ViewResult, MAX_BATCH_VIEWS
        controller=self.app.multi_views
        if len(controller.views)>=MAX_BATCH_VIEWS:
            raise ValueError("缓存最多保留 8 张视图，请先删除不需要的视图。")
        name=f"{self.result.algorithm} · {self.figure_var.get()}"
        figure=deepcopy(self.figure);FigureCanvasAgg(figure);figure.dataomni_cached_view=True
        figure.dataomni_report_name=name
        controller.source=self.app.session.current
        controller.views.append(ViewResult(name,figure,{'kind':'model_snapshot'},True))
        controller.show(len(controller.views)-1)
        self.app.status_var.set("模型图已复制到多视图缓存，并固定加入报告。")

    def generate_cluster_profile(self):
        result = self.result
        if self.app.busy: return
        if result is None or result.task != "聚类":
            raise ValueError("请先完成 K-Means 聚类。")
        # 后台只读取无 Tk 引用的数据快照；不重训，不引用可能已变更的当前 DataFrame。
        snapshot = replace(result, predictions=result.predictions.copy(deep=True), feature_names=list(result.feature_names),
                           model=None, figures={}, notes=list(result.notes))
        def success(pair):
            profile, figure = pair
            if self.result is not result:
                figure.clear()
                return
            old = result.figures.get("群体画像雷达图")
            if old is self.figure: self._clear_figure()
            if old is not None: old.clear()
            result.figures["群体画像雷达图"] = figure
            # 使用独立附加快照，原模型、预测、指标与另两张聚类图不变。
            result.cluster_profile = profile
            previous_notes = getattr(result, "cluster_profile_notes", [])
            result.notes = [note for note in result.notes if note not in previous_notes] + profile.notes
            result.cluster_profile_notes = list(profile.notes)
            self.figure_combo.configure(values=list(result.figures))
            self.figure_var.set("群体画像雷达图")
            self._show_figure()
            self.note_var.set("群体画像已生成；"+"；".join(profile.notes))
            self.sync()
        self.app.run_job("生成聚类群体画像", lambda: trainer.generate_cluster_profile(snapshot), success,
                         on_error=lambda exc: self.note_var.set("画像未生成："+str(exc)))

    def _show_result(self, result):
        self._clear_figure()
        self.result = result
        if isinstance(result, trainer.ModelComparisonResult):
            # 预览优先呈现主要指标，完整指标、样本数与口径仍通过现有接口导出。
            columns = ["模型", "R²", "RMSE", "MAE"] if result.task == "回归" else ["模型", "准确率", "F1", "精确率", "召回率"]
            display = result.metrics[[c for c in columns if c in result.metrics]].copy()
            for column in display.columns[1:]:
                display[column] = display[column].map(lambda value: f"{value:.4f}" if pd.notna(value) else "无定义")
            self.app._fill_tree(self.metric_tree, display)
        else:
            self.app._fill_tree(self.metric_tree, result.metrics)
        names = list(result.figures)
        self.figure_combo.configure(values=names)
        self.figure_var.set(names[0] if names else "")
        if result.notes:
            self.note_var.set("\n".join(result.notes))
        elif result.task == "聚类":
            self.note_var.set(f"{result.algorithm} 完成；聚类与指标基于当前有效数据。")
        else:
            self.note_var.set(f"{result.algorithm} 完成；指标按留出的测试集计算。")
        if names:
            self._show_figure()
        self.sync()

    def _clear_figure(self):
        # 只销毁 Tk 侧的画布，保留结果里的 Figure 供切换预览和导出。
        # toolbar.destroy() 会按 Matplotlib 的公开生命周期解除自身回调，
        # 不再调用 Figure.clear()，避免清空可导出的原图或触碰私有 API。
        for figure, canvas, toolbar in self._figure_cache.values():
            if canvas is not self.canvas:
                canvas.get_tk_widget().update_idletasks()
                toolbar.destroy(); canvas.get_tk_widget().destroy()
                FigureCanvasAgg(figure)
        self._figure_cache.clear()
        old_figure = self.figure
        if self.canvas is not None:
            # 完成尚未执行的 draw_idle，再释放工具栏/控件，避免关闭后遗留 Tcl 回调。
            self.canvas.get_tk_widget().update_idletasks()
        if self.toolbar is not None:
            self.toolbar.destroy()
        if self.canvas is not None:
            self.canvas.get_tk_widget().destroy()
        if old_figure is not None:
            try:
                FigureCanvasAgg(old_figure)
            except (AttributeError, TypeError):
                pass
        for child in self.chart_frame.winfo_children():
            child.destroy()
        self.canvas = self.toolbar = self.figure = None
        if hasattr(self, "chart_placeholder"):
            self.chart_placeholder = ttk.Label(self.chart_frame, text="模型运行后显示配套图表。", style="Muted.TLabel")
            self.chart_placeholder.grid(row=0, column=0, sticky="nsew")
            self.chart_placeholder.configure(anchor="center")

    def _show_figure(self):
        if self.result is None:
            return
        name = self.figure_var.get()
        figure = self.result.figures.get(name)
        if figure is None:
            return
        if figure is self.figure and self.canvas is not None:
            self._resize_results()
            return
        # Keep at most two Tk previews. Figures themselves remain the model's
        # original result objects and are shared with image/report exports.
        if self.canvas is not None:
            self.canvas.get_tk_widget().grid_remove(); self.toolbar.grid_remove()
        if hasattr(self, "chart_placeholder") and self.chart_placeholder.winfo_exists():
            self.chart_placeholder.grid_remove()
        cached = self._figure_cache.pop(id(figure), None)
        if cached is None:
            canvas = FigureCanvasTkAgg(figure, master=self.chart_frame)
            toolbar = chart_toolbar(canvas, self.chart_frame, self.app)
            cached = (figure, canvas, toolbar)
        self._figure_cache[id(figure)] = cached
        self.figure, self.canvas, self.toolbar = cached
        self.toolbar.grid(row=1, column=0, sticky="ew")
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        while len(self._figure_cache) > 2:
            key = next(iter(self._figure_cache))
            old, canvas, toolbar = self._figure_cache.pop(key)
            canvas.get_tk_widget().update_idletasks()
            toolbar.destroy(); canvas.get_tk_widget().destroy(); FigureCanvasAgg(old)
        self.app._theme_figure(figure)
        self._theme_comparison_labels()
        self._resize_results()
        self.app._apply_native_theme(self.chart_frame)
        self.canvas.draw_idle()
        if name == "群体画像雷达图":
            # 等布局与画布尺寸落定后定位到画像，避免初次预览截断底部标签。
            # 只执行 idle 布局，不重入任务事件循环；指标仍可向上滚动查看。
            self.result_content.update_idletasks()
            self.result_canvas.configure(scrollregion=self.result_canvas.bbox("all"))
            self.result_canvas.yview_moveto(1)

    def _save_dialog(self, title, filetypes, default):
        return filedialog.asksaveasfilename(parent=self.app.root, title=title, defaultextension=default,
                                            filetypes=filetypes)

    def save_model(self):
        result = self.result
        if result is None or isinstance(result, trainer.ModelComparisonResult) or result.task not in {"回归", "分类"}:
            raise ValueError("请先完成单模型回归或分类训练，再保存模型。")
        path = self._save_dialog("保存离线预测模型", [("DataOmni 模型", "*.pkl")], ".pkl")
        if path:
            def success(output):
                self.note_var.set("模型已保存：" + str(output))
                messagebox.showinfo("保存模型", f"模型已保存：\n{output}", parent=self.app.root)
                return "离线预测模型已保存"
            self.app.run_job("保存模型 · Loading", lambda: trainer.save_model(result, path), success)

    def load_and_predict(self):
        model_path = filedialog.askopenfilename(parent=self.app.root, title="选择 DataOmni 模型",
                                                filetypes=[("DataOmni 模型", "*.pkl")])
        if not model_path:
            return
        # pickle/joblib 反序列化可执行代码，必须在读取前说明信任边界。
        if not messagebox.askyesno("加载本地模型", "请仅加载您自己保存或来源可信的 DataOmni 模型。\n.pkl 文件可能执行代码，是否继续？", parent=self.app.root):
            return
        data_path = filedialog.askopenfilename(parent=self.app.root, title="选择用于批量预测的新数据",
                                               filetypes=[("CSV / Excel", "*.csv *.xlsx *.xls")])
        if not data_path:
            return
        def work():
            bundle = trainer.load_model(model_path)
            predicted = trainer.predict_new_data(bundle, read_file(data_path))
            return predicted
        def success(predicted):
            count = len(predicted)
            accepted = messagebox.askyesno("批量预测成功", f"预测成功，共生成 {count:,} 条预测结果。\n是否将结果载入当前工作台供查看/导出？\n载入将替换当前数据与分析结果。", parent=self.app.root)
            if accepted:
                self.app._loaded(predicted, str(data_path), after_load=lambda: f"预测成功，已载入 {count:,} 条结果（Prediction 列）")
                self.app.preview_tabs.select(self.app.preview_data_tab)
                return None if self.app.busy else f"预测成功，已载入 {count:,} 条结果（Prediction 列）"
            self.note_var.set(f"预测成功，共 {count:,} 条；未载入，当前工作台数据保持不变。")
            return f"预测成功，共 {count:,} 条；已取消载入工作台"
        self.app.run_job("加载模型与批量预测 · Loading", work, success)

    def export_metrics(self):
        if self.result is None:
            raise ValueError("请先运行模型。")
        path = self._save_dialog("导出建模评估指标", [("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")], ".csv")
        if path:
            self.app.run_job("导出评估结果", lambda: trainer.export_metrics(self.result, path),
                             lambda output: self.note_var.set("评估结果已导出：" + str(output)))

    def export_predictions(self):
        if self.result is None:
            raise ValueError("请先运行模型。")
        path = self._save_dialog("导出预测或聚类结果", [("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")], ".csv")
        if path:
            self.app.run_job("导出预测 / 聚类结果", lambda: trainer.export_predictions(self.result, path),
                             lambda output: self.note_var.set("结果已导出：" + str(output)))

    def save_figures(self):
        if self.result is None:
            raise ValueError("请先运行模型。")
        directory = filedialog.askdirectory(parent=self.app.root, title="选择图表保存文件夹")
        if not directory:
            return
        ext = "." + self.format_var.get().lower()
        # Figure 的序列化会移除 GUI 画布；副本在主线程建立，后台仅访问 Agg。
        # 避免工作线程触碰 Tk 控件，也不替换当前正在预览的画布。
        figures = {name: deepcopy(figure) for name, figure in self.result.figures.items()}
        for figure in figures.values():
            FigureCanvasAgg(figure)
        snapshot = replace(self.result, figures=figures)
        self.app.run_job("保存建模图表", lambda: trainer.export_figures(snapshot, directory, ext),
                         lambda paths: self.note_var.set(f"已保存 {len(paths)} 张图表到：{directory}"))

    def dispose(self):
        self._clear_figure()
        if self.result:
            for figure in self.result.figures.values():
                figure.clear()
            for model in getattr(self.result, "models", {}).values():
                for figure in model.figures.values(): figure.clear()
        self.result = None
