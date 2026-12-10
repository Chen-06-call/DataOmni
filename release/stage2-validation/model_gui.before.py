"""第二阶段智能建模 Tkinter 面板，业务计算委托给 model_trainer。"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from pandas.api.types import is_bool_dtype, is_numeric_dtype

import model_trainer as trainer


class ModelPanel:
    def __init__(self, app, parent):
        self.app = app
        self.parent = parent
        self.result = None
        self.canvas = None
        self.toolbar = None
        self.figure = None
        self._build()

    def _build(self):
        panel = ttk.Frame(self.parent, padding=(16, 12))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="智能建模", style="Section.TLabel").pack(anchor="w")
        ttk.Label(panel, text="使用当前清洗后的完整数据；监督模型按测试集指标评估，预处理仅在训练集拟合。",
                  style="Muted.TLabel", wraplength=820).pack(anchor="w", pady=(4, 12))

        options = ttk.Frame(panel)
        options.pack(fill="x")
        self.task_var = tk.StringVar(value="分类")
        self.algorithm_var = tk.StringVar(value="逻辑回归")
        self.target_var = tk.StringVar()
        self.ratio_var = tk.StringVar(value="20")
        self.k_var = tk.StringVar(value="3")
        self.figure_var = tk.StringVar()
        for i, (label, var, values, width) in enumerate((
                ("任务", self.task_var, ["回归", "分类", "聚类"], 10),
                ("算法", self.algorithm_var, ["逻辑回归", "随机森林分类"], 18),
                ("目标字段", self.target_var, [], 18))):
            ttk.Label(options, text=label).grid(row=0, column=i * 2, sticky="w", padx=(0, 8))
            combo = ttk.Combobox(options, textvariable=var, values=values, state="readonly", width=width)
            combo.grid(row=0, column=i * 2 + 1, sticky="ew", padx=(0, 16))
            setattr(self, ("task_combo", "algorithm_combo", "target_combo")[i], combo)
        self.ratio_label = ttk.Label(options, text="测试集 %")
        self.ratio_label.grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.ratio_spin = ttk.Spinbox(options, from_=5, to=50, increment=5, textvariable=self.ratio_var, width=8)
        self.ratio_spin.grid(row=1, column=1, sticky="w", pady=(10, 0))
        self.k_label = ttk.Label(options, text="聚类数 K")
        self.k_label.grid(row=1, column=2, sticky="w", pady=(10, 0))
        self.k_spin = ttk.Spinbox(options, from_=2, to=20, textvariable=self.k_var, width=8)
        self.k_spin.grid(row=1, column=3, sticky="w", pady=(10, 0))
        options.columnconfigure(1, weight=1)
        options.columnconfigure(3, weight=1)
        options.columnconfigure(5, weight=1)

        body = ttk.Panedwindow(panel, orient="horizontal")
        body.pack(fill="both", expand=True, pady=(14, 10))
        left = ttk.Frame(body, padding=(0, 0, 12, 0))
        right = ttk.Frame(body)
        body.add(left, weight=0)
        body.add(right, weight=1)
        ttk.Label(left, text="特征字段（可多选）").pack(anchor="w", pady=(0, 6))
        list_frame = ttk.Frame(left)
        list_frame.pack(fill="both", expand=True)
        self.features = tk.Listbox(list_frame, selectmode="extended", exportselection=False,
                                   width=28, height=12, bg="#f4f4f4", fg="#161616",
                                   selectbackground="#0f62fe", selectforeground="#ffffff",
                                   relief="flat", highlightthickness=1, highlightbackground="#e0e0e0")
        self.features.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(list_frame, command=self.features.yview)
        scroll.pack(side="right", fill="y")
        self.features.configure(yscrollcommand=scroll.set)
        self.select_all = ttk.Button(left, text="选择全部字段", command=self._select_all)
        self.select_all.pack(fill="x", pady=(8, 0))

        actions = ttk.Frame(left)
        actions.pack(fill="x", pady=(12, 0))
        self.start_button = ttk.Button(actions, text="开始建模", command=lambda: self.app.guard(self.start), style="Primary.TButton")
        self.start_button.pack(fill="x")
        self.export_metric_button = ttk.Button(actions, text="导出评估结果", command=lambda: self.app.guard(self.export_metrics))
        self.export_metric_button.pack(fill="x", pady=(6, 0))
        self.export_prediction_button = ttk.Button(actions, text="导出预测 / 聚类结果", command=lambda: self.app.guard(self.export_predictions))
        self.export_prediction_button.pack(fill="x", pady=(6, 0))
        self.save_figures_button = ttk.Button(actions, text="保存全部图表", command=lambda: self.app.guard(self.save_figures))
        self.save_figures_button.pack(fill="x", pady=(6, 0))
        self.note_var = tk.StringVar(value="尚未运行模型")
        ttk.Label(left, textvariable=self.note_var, style="Muted.TLabel", wraplength=250).pack(anchor="w", pady=(10, 0))

        result_head = ttk.Frame(right)
        result_head.pack(fill="x", pady=(0, 8))
        ttk.Label(result_head, text="评估结果").pack(side="left")
        self.figure_combo = ttk.Combobox(result_head, textvariable=self.figure_var, values=[], state="readonly", width=22)
        self.figure_combo.pack(side="right")
        ttk.Label(result_head, text="图表预览").pack(side="right", padx=(0, 8))
        self.figure_combo.bind("<<ComboboxSelected>>", lambda _event: self._show_figure())
        self.metric_tree = self.app._tree(right)
        self.chart_frame = ttk.Frame(right, height=300)
        self.chart_frame.pack(fill="both", expand=True, pady=(8, 0))
        self.chart_frame.pack_propagate(False)
        self.chart_placeholder = ttk.Label(self.chart_frame, text="模型运行后显示配套图表。", style="Muted.TLabel")
        self.chart_placeholder.pack(expand=True)
        self.task_var.trace_add("write", lambda *_: self._task_changed())
        self._task_changed()

    def _task_changed(self):
        task = self.task_var.get()
        algorithms = {"回归": ["线性回归", "随机森林回归"],
                      "分类": ["逻辑回归", "随机森林分类"], "聚类": ["K-Means"]}[task]
        self.algorithm_combo.configure(values=algorithms)
        if self.algorithm_var.get() not in algorithms:
            self.algorithm_var.set(algorithms[0])
        supervised = task != "聚类"
        state = "normal" if supervised else "disabled"
        self.target_combo.configure(state="readonly" if supervised else "disabled")
        self.ratio_spin.configure(state=state)
        self.ratio_label.configure(state=state)
        self.k_spin.configure(state="normal" if task == "聚类" else "disabled")
        self.k_label.configure(state="normal" if task == "聚类" else "disabled")
        self._refresh_target_values()

    def _refresh_target_values(self):
        frame = self.app.session.current
        columns = list(frame.columns) if frame is not None else []
        self.target_combo.configure(values=columns)
        if self.target_var.get() not in columns:
            preferred = next((c for c in reversed(columns)
                              if not is_numeric_dtype(frame[c]) or is_bool_dtype(frame[c])),
                             columns[-1] if columns else "") if frame is not None else ""
            self.target_var.set(preferred)

    def refresh(self):
        frame = self.app.session.current
        self._refresh_target_values()
        self.features.configure(state="normal")
        self.features.delete(0, "end")
        if frame is not None:
            for column in frame.columns:
                self.features.insert("end", column)
            target = self.target_var.get()
            selected = [i for i, c in enumerate(frame.columns)
                        if (self.task_var.get() == "聚类" or c != target)]
            for i in selected:
                self.features.selection_set(i)
        self._refresh_target_values()
        self._clear_result()
        self.sync()

    def sync(self):
        has_data = self.app.session.current is not None
        busy = self.app.busy
        state = "normal" if has_data and not busy else "disabled"
        for widget in (self.task_combo, self.algorithm_combo, self.target_combo,
                       self.ratio_spin, self.k_spin, self.features, self.select_all,
                       self.start_button):
            try:
                widget.configure(state=state)
            except tk.TclError:
                pass
        if has_data and not busy:
            self._task_changed()
            self.task_combo.configure(state="readonly")
            self.algorithm_combo.configure(state="readonly")
        result_state = "normal" if self.result is not None and not busy else "disabled"
        for widget in (self.export_metric_button, self.export_prediction_button, self.save_figures_button):
            widget.configure(state=result_state)
        self.figure_combo.configure(state="readonly" if self.result and not busy else "disabled")

    def _select_all(self):
        # 监督学习的目标字段不能参与自身预测；全选仅覆盖有效特征。
        self.features.selection_clear(0, "end")
        target = self.target_var.get() if self.task_var.get() != "聚类" else None
        for i in range(self.features.size()):
            if self.features.get(i) != target:
                self.features.selection_set(i)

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
        target = self.target_var.get()
        if task != "聚类" and not self.target_var.get():
            raise ValueError("请选择目标字段。")
        try:
            ratio = float(self.ratio_var.get()) / 100 if task != "聚类" else .2
            k = int(self.k_var.get()) if task == "聚类" else 3
        except ValueError as exc:
            raise ValueError("测试集比例和 K 值必须填写有效数字。") from exc
        snapshot = frame.copy(deep=True)
        def work():
            if task == "回归":
                return trainer.train_regression(snapshot, target, features, algorithm, ratio)
            if task == "分类":
                return trainer.train_classification(snapshot, target, features, algorithm, ratio)
            return trainer.train_clustering(snapshot, features, k)
        self.note_var.set("模型训练中，结果生成后会显示在右侧。")
        self.app.run_job("智能建模", work, self._show_result)

    def _clear_result(self):
        self._clear_figure()
        self.result = None
        self.app._fill_tree(self.metric_tree, pd.DataFrame(columns=["指标", "数值", "说明"]))
        self.figure_combo.configure(values=[])
        self.figure_var.set("")
        self.note_var.set("数据已更新，请重新运行模型。" if self.app.session.current is not None else "尚未导入数据")

    def _show_result(self, result):
        self._clear_figure()
        self.result = result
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
        old_figure = self.figure
        if self.toolbar is not None:
            self.toolbar.destroy()
        if self.canvas is not None:
            self.canvas.get_tk_widget().destroy()
        if old_figure is not None:
            try:
                old_figure.set_canvas(None)
            except (AttributeError, TypeError):
                pass
        for child in self.chart_frame.winfo_children():
            child.destroy()
        self.canvas = self.toolbar = self.figure = None
        if hasattr(self, "chart_placeholder"):
            self.chart_placeholder = ttk.Label(self.chart_frame, text="模型运行后显示配套图表。", style="Muted.TLabel")
            self.chart_placeholder.pack(expand=True)

    def _show_figure(self):
        if self.result is None:
            return
        name = self.figure_var.get()
        figure = self.result.figures.get(name)
        if figure is None:
            return
        self._clear_figure()
        for child in self.chart_frame.winfo_children():
            child.destroy()
        self.figure = figure
        self.canvas = FigureCanvasTkAgg(figure, master=self.chart_frame)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.chart_frame, pack_toolbar=False)
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.draw_idle()

    def _save_dialog(self, title, filetypes, default):
        return filedialog.asksaveasfilename(parent=self.app.root, title=title, defaultextension=default,
                                            filetypes=filetypes)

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
        path = self._save_dialog("选择图表格式（保存全部）", [("PNG", "*.png"), ("JPEG", "*.jpg"), ("SVG", "*.svg")], ".png")
        if not path:
            return
        ext = Path(path).suffix.lower()
        self.app.run_job("保存建模图表", lambda: trainer.export_figures(self.result, directory, ext),
                         lambda paths: self.note_var.set(f"已保存 {len(paths)} 张图表到：{directory}"))

    def dispose(self):
        self._clear_figure()
        if self.result:
            for figure in self.result.figures.values():
                figure.clear()
        self.result = None
