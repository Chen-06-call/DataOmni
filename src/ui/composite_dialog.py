"""两组参数分别配置，后台生成同一 Figure，沿用主界面展示/导出。"""
import tkinter as tk
from tkinter import ttk
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from src.ui.field_selectors import FieldPicker
from src.core.composite_charts import PANEL_TYPES, AGGREGATIONS, DISTRIBUTION_KINDS
from src.core.chart_generator import generate_chart


class ChartSpecPanel:
    def __init__(self, parent, app, title, *, default_kind="bar", default_y=False, default_agg="平均值"):
        self.app = app
        self.frame = ttk.LabelFrame(parent, text=title, padding=10)
        frame = app.session.current
        cols = list(frame.columns)
        self.numeric = [c for c in cols if is_numeric_dtype(frame[c]) and not is_bool_dtype(frame[c])]
        self.kind = tk.StringVar(value=default_kind)
        self.x = tk.StringVar(value=(self.numeric or cols)[0])
        self.y = tk.StringVar(value=(self.numeric[1:] or self.numeric or [""])[0] if default_y else "")
        self.hue = tk.StringVar(); self.color = tk.StringVar(); self.aggregation = tk.StringVar(value=default_agg)
        self.pickers = []
        self.frame.columnconfigure(0, weight=1)
        for row, (label, var, role) in enumerate((("图表类型", self.kind, "kind"), ("X 轴字段", self.x, "x"),
                                                 ("Y 轴数值（留空=频次）", self.y, "y"), ("聚合方式", self.aggregation, "agg"),
                                                 ("分类着色（可选）", self.hue, "hue"), ("数值颜色映射 Colorbar", self.color, "color"))):
            ttk.Label(self.frame, text=label, style="Muted.TLabel").grid(row=row*2, column=0, sticky="w", pady=(4, 2))
            if role in {"kind", "agg"}:
                widget = ttk.Combobox(self.frame, textvariable=var, values=list(PANEL_TYPES) if role == "kind" else list(AGGREGATIONS), state="readonly", width=20)
                if role == "kind": self.kind_combo = widget
                else: self.aggregation_combo = widget
            else:
                widget = FieldPicker(self.frame, app, var, optional=role != "x")
                widget.configure(values=([""] if role != "x" else [])+cols)
                self.pickers.append((widget, role))
            widget.grid(row=row*2+1, column=0, sticky="ew")
        self.kind.trace_add("write", lambda *_: self.update())
        self.hue.trace_add("write", lambda *_: self.update())
        self.color.trace_add("write", lambda *_: self.update())
        self.update()

    def update(self):
        distribution = PANEL_TYPES.get(self.kind.get()) in DISTRIBUTION_KINDS
        if distribution:
            self.aggregation.set("不聚合")
        self.aggregation_combo.configure(state="disabled" if distribution else "readonly")
        for widget, role in self.pickers:
            if role == "x":
                widget.set_reasons({c: "箱线图/小提琴图的 X 轴需要分类字段（非数值）" for c in widget.values if c in self.numeric} if distribution else {}, choose=True)
            if role == "y" or role == "color":
                widget.set_reasons({c: "请选择数值字段" for c in widget.values if c and c not in self.numeric}, choose=False)
            if role == "color":
                widget.configure(state="readonly" if self.kind.get() == "散点图" and not self.hue.get() else "disabled")
            if role == "hue":
                widget.configure(state="disabled" if self.kind.get() == "散点图" and self.color.get() else "readonly")

    def snapshot(self):
        return {"kind": self.kind.get(), "x": self.x.get(), "y": self.y.get() or None,
                "aggregation": self.aggregation.get(), "hue": self.hue.get() or None,
                "color_col": (self.color.get() or None) if self.kind.get() == "散点图" else None}

    def close(self):
        for picker, _ in self.pickers: picker.close()


class CompositeDialog:
    def __init__(self, app, kind):
        self.app, self.kind = app, kind
        self.win = tk.Toplevel(app.root); self.win.title("组合叠加图")
        self.win.transient(app.root)
        self.win.geometry(f"{app.px(700)}x{app.px(675)}+{app.root.winfo_rootx()+app.px(35)}+{app.root.winfo_rooty()+app.px(20)}")
        self.win.minsize(app.px(620), app.px(640)); self.win.columnconfigure(0, weight=1); self.win.rowconfigure(0, weight=1)
        content = ttk.Frame(self.win, padding=12); content.grid(row=0, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1); content.columnconfigure(1, weight=1)
        ttk.Label(content, text=self.win.title(), style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.left = ChartSpecPanel(content, app, "主图（左 Y 轴）", default_kind="散点图", default_y=True, default_agg="不聚合")
        self.right = ChartSpecPanel(content, app, "副图（右 Y 轴可选）", default_kind="折线图", default_y=True)
        self.left.frame.grid(row=1, column=0, sticky="nsew", padx=(0, 5)); self.right.frame.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        options = ttk.Frame(content); options.grid(row=2, column=0, columnspan=2, sticky="ew", pady=8)
        self.dual_y = tk.BooleanVar(value=True); self.mean_line = tk.BooleanVar(value=False)
        for row, (text, var) in enumerate((("使用双 Y 轴（主图左，副图右）", self.dual_y), ("添加总体均值水平参考线", self.mean_line))):
            ttk.Checkbutton(options, text=text, variable=var).grid(row=row, column=0, sticky="w")
        self.generate_button = ttk.Button(content, text="生成图表", style="Primary.TButton", command=lambda: app.guard(self.generate))
        self.generate_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.batch_button = ttk.Button(content, text="＋ 添加到批量配置", command=lambda: app.guard(self.add_to_batch))
        self.batch_button.grid(row=4, column=0, columnspan=2, sticky="ew", pady=4)
        self.note = tk.StringVar(value="箱线/小提琴保留原始分布，叠加散点自动抖动；含条形图统一横向，双数值轴改为下/上 X 轴。")
        ttk.Label(content, textvariable=self.note, style="Muted.TLabel", wraplength=app.px(640)).grid(row=5, column=0, columnspan=2, sticky="ew", pady=6)
        self.win.protocol("WM_DELETE_WINDOW", self.close); app._apply_native_theme(self.win)

    def snapshot(self):
        frame = self.app.session.current
        if frame is None: raise ValueError("请先导入数据。")
        primary, secondary = self.left.snapshot(), self.right.snapshot()
        return dict(style=self.app.current_style(),primary=primary, secondary=secondary, dual_y=self.dual_y.get(), mean_line=self.mean_line.get(),
                      title=self.app.chart_title_var.get().strip() or None, palette=self.app.current_palette(),
                      colors=self.app.current_chart_colors())

    def add_to_batch(self):
        self.app.multi_views.add_spec('combo', dict(x='', **self.snapshot()), '组合叠加图')
        self.note.set('已添加到多视图配置，可关闭本窗口继续添加其他图表。')

    def generate(self):
        frame = self.app.session.current
        params = self.snapshot()
        self.generate_button.configure(state="disabled"); self.note.set("正在聚合与生成图表…")
        def finish(fig):
            self.app._present_chart(fig, select_tab=True)
            if self.win.winfo_exists(): self.generate_button.configure(state="normal"); self.note.set(fig.dataomni_chart_notice)
            return fig.dataomni_chart_notice
        def failed(exc):
            if self.win.winfo_exists(): self.generate_button.configure(state="normal"); self.note.set(str(exc))
        self.app.run_job("聚合与组合绘图 · Loading", lambda: generate_chart(frame, self.kind, "", **params), finish, on_error=failed)

    def close(self):
        self.left.close(); self.right.close(); self.win.destroy()
