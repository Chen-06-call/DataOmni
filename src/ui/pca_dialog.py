"""PCA 配置仅在用户打开时创建，计算通过现有后台任务提交。"""
import tkinter as tk
from tkinter import ttk
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from src.ui.field_selectors import CheckFieldList, FieldPicker
from src.core.chart_generator import perform_pca_and_plot


class PcaDialog:
    def __init__(self, app):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("PCA 降维分析")
        self.win.transient(app.root)
        self.win.geometry(f"{app.px(330)}x{app.px(590)}+{app.root.winfo_rootx()+app.px(24)}+{app.root.winfo_rooty()+app.px(180)}")
        self.win.minsize(app.px(300), app.px(530))
        self.win.columnconfigure(0, weight=1); self.win.rowconfigure(0, weight=1)
        content = ttk.Frame(self.win, padding=12)
        content.grid(row=0, column=0, sticky="nsew"); content.columnconfigure(0, weight=1); content.rowconfigure(3, weight=1)
        ttk.Label(content, text="PCA 降维分析", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(content, text="勾选至少两个数值特征；先标准化，\n再投影到 2D / 3D。缺失行会略过。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=8)
        actions = ttk.Frame(content); actions.grid(row=2, column=0, sticky="ew")
        ttk.Button(actions, text="全选", command=lambda: self.features.select_all()).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(actions, text="清空", command=lambda: self.features.clear()).grid(row=0, column=1)
        self.features = CheckFieldList(content, app, height=160)
        self.features.grid(row=3, column=0, sticky="nsew", pady=6)
        frame = app.session.current
        numeric = [c for c in frame if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
        self.features.set_fields(list(frame.columns), selected=numeric,
                                 reasons={c: "PCA 只接受数值特征，请先清洗或编码" for c in frame if c not in numeric})
        ttk.Label(content, text="目标维度").grid(row=4, column=0, sticky="w")
        self.dimension_var = tk.StringVar(value="2D")
        self.dimension = ttk.Combobox(content, values=["2D", "3D"], textvariable=self.dimension_var, state="readonly")
        self.dimension.grid(row=5, column=0, sticky="ew", pady=(4, 8))
        ttk.Label(content, text="颜色分组（可选，数值标签也可作为类别）").grid(row=6, column=0, sticky="w")
        self.color_var = tk.StringVar()
        self.color = FieldPicker(content, app, self.color_var, optional=True, empty_label="（不分组）")
        self.color.configure(values=[""]+list(frame.columns)); self.color.grid(row=7, column=0, sticky="ew", pady=(4, 8))
        self.generate_button = ttk.Button(content, text="生成 PCA 图表", style="Primary.TButton", command=lambda: app.guard(self.generate))
        self.generate_button.grid(row=8, column=0, sticky="ew")
        self.batch_button = ttk.Button(content, text="＋ 添加到批量配置", command=lambda: app.guard(self.add_to_batch))
        self.batch_button.grid(row=9, column=0, sticky="ew", pady=4)
        self.note = tk.StringVar(value="解释率基于全部有效样本；最多显示 20,000 点。")
        ttk.Label(content, textvariable=self.note, style="Muted.TLabel", wraplength=app.px(280)).grid(row=10, column=0, sticky="ew", pady=8)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.apply_theme()

    def apply_theme(self):
        if self.win.winfo_exists():
            self.features.apply_theme()
            self.app._apply_native_theme(self.win)

    def snapshot(self):
        if self.app.session.current is None:
            raise ValueError("请先导入数据。")
        features = self.features.selected()
        if len(features) < 2:
            raise ValueError("PCA 降维至少需要 2 个数值特征")
        dimensions = 3 if self.dimension_var.get() == "3D" else 2
        if len(features) < dimensions:
            raise ValueError("生成 3D PCA 至少需要 3 个数值特征。")
        return dict(feature_cols=features, n_components=dimensions, color_col=self.color_var.get() or None)

    def add_to_batch(self):
        self.app.multi_views.add_spec('pca', dict(self.snapshot(),style=self.app.current_style()), 'PCA 降维分析')
        self.note.set('已添加到多视图配置。')

    def generate(self):
        params = self.snapshot()
        frame = self.app.session.current
        self.note.set("正在计算降维…")
        self.generate_button.configure(state="disabled")
        def finish(pair):
            figure, ratios = pair
            self.app._present_chart(figure, select_tab=True)
            message = figure.dataomni_chart_notice
            if self.win.winfo_exists():
                self.generate_button.configure(state="normal")
                self.note.set(message)
            return message
        def failed(exc):
            if self.win.winfo_exists():
                self.generate_button.configure(state="normal"); self.note.set(str(exc))
        self.app.run_job("正在计算降维 · Loading", lambda: perform_pca_and_plot(frame, **params), finish, on_error=failed)

    def close(self):
        self.color.close()
        for tip in self.features.tips: tip.hide()
        self.win.destroy()
