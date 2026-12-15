"""缺失诊断结果面板：计算交给纯函数，采纳沿用数据会话的单步事务。"""
from copy import deepcopy
import tkinter as tk
from tkinter import ttk, filedialog
import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from src.ui.lazy_canvas import LazyFigureCanvasTkAgg as FigureCanvasTkAgg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from src.core.data_cleaner import recommend_missing, apply_missing_recommendations
from src.core.chart_generator import generate_missing_matrix, save_chart
from src.ui.ui_widgets import chart_toolbar
from src.ui.data_preview import prepare_summary


class MissingPanel:
    def __init__(self, app, parent):
        self.app = app
        self.plan = self.source = self.figure = self.canvas = self.toolbar = None
        px = app.px
        parent.columnconfigure(0, weight=1); parent.rowconfigure(0, weight=1)
        panel = ttk.Frame(parent, padding=px(12)); panel.grid(row=0, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1); panel.rowconfigure(3, weight=3); panel.rowconfigure(5, weight=2)
        ttk.Label(panel, text="缺失值诊断与智能清洗建议", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        actions = ttk.Frame(panel); actions.grid(row=1, column=0, sticky="ew", pady=(px(6), px(4)))
        self.apply_button = ttk.Button(actions, text="一键采纳全部推荐", style="Primary.TButton", command=lambda: app.guard(self.adopt))
        self.apply_button.grid(row=0, column=0, sticky="w")
        self.save_button = ttk.Button(actions, text="保存诊断图", style="Secondary.TButton", command=lambda: app.guard(self.save))
        self.save_button.grid(row=0, column=1, padx=px(8), sticky="w")
        app.add_tooltip(self.apply_button, "在副本上执行全部删列/填充建议，人工处理项保留；成功后作为一步提交，可撤销")
        self.message = tk.StringVar(value="从清洗模块运行「缺失值诊断」，预览矩阵和全量建议；诊断本身不修改数据。")
        label = ttk.Label(panel, textvariable=self.message, style="Muted.TLabel", wraplength=px(600), justify="left")
        label.grid(row=2, column=0, sticky="ew", pady=(0, px(6)))
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(px(250), e.width)))
        self.chart = ttk.Frame(panel, height=px(300)); self.chart.grid(row=3, column=0, sticky="nsew")
        self.chart.grid_propagate(False)
        self.chart.columnconfigure(0, weight=1); self.chart.rowconfigure(0, weight=1)
        self.empty = ttk.Label(self.chart, text="导入数据后运行诊断", style="Muted.TLabel", anchor="center")
        self.empty.grid(row=0, column=0, sticky="nsew")
        ttk.Label(panel, text="全量推荐 · 缺失率 >60% 删列；|偏度| >1 用中位数，否则均值", style="Muted.TLabel").grid(row=4, column=0, sticky="w", pady=px(5))
        holder = ttk.Frame(panel, height=px(180)); holder.grid(row=5, column=0, sticky="nsew")
        holder.grid_propagate(False)
        self.tree = app._tree(holder)
        self.sync()

    def sync(self):
        available = self.plan is not None and self.source is self.app.session.current
        actionable = available and self.plan["策略"].isin(["drop_column", "mean", "median", "mode"]).any()
        self.apply_button.configure(state="normal" if actionable and not self.app.busy else "disabled")
        self.save_button.configure(state="normal" if self.figure is not None and not self.app.busy else "disabled")

    @staticmethod
    def calculate(frame):
        return recommend_missing(frame), generate_missing_matrix(frame)

    def diagnose(self):
        frame = self.app.session.current
        if frame is None: raise ValueError("请先导入数据。")
        snapshot = frame.copy(deep=True)
        def success(pair):
            if frame is self.app.session.current: self.present(pair, frame)
            else: pair[1].clear()
        self.app.run_job("缺失值诊断", lambda: self.calculate(snapshot), success)

    def present(self, pair, source):
        self.dispose()
        self.plan, self.figure = pair
        self.source = source
        # 优先呈现高缺失字段，避免危险性更高的删列建议藏在表格末尾；只调整展示顺序。
        display = self.plan.sort_values("缺失率", ascending=False, kind="stable")[["字段", "缺失数", "缺失率", "推荐操作", "填充值", "偏度", "依据"]].copy()
        display["填充值"] = display["填充值"].map(lambda v: f"{v:.6g}" if isinstance(v, (float, np.floating)) and np.isfinite(v) else v)
        display["缺失率"] = display["缺失率"].map(lambda x: f"{x:.1%}")
        display["偏度"] = display["偏度"].map(lambda x: "—" if x is None or not np.isfinite(x) else f"{x:.3f}")
        self.app._fill_tree(self.tree, display)
        self.empty.grid_remove()
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.chart)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        self.toolbar = chart_toolbar(self.canvas, self.chart, self.app)
        self.toolbar.grid(row=1, column=0, sticky="ew")
        actions = int(self.plan["策略"].isin(["drop_column", "mean", "median", "mode"]).sum())
        manual = int((self.plan["策略"] == "manual").sum())
        self.message.set(f"全量 {len(source):,} 行 · {len(source.columns)} 列；可采纳 {actions} 项，人工处理 {manual} 项。建议仅供参考；采纳会改变数据，可撤销。")
        self.app._apply_native_theme(self.chart)
        self.apply_theme()
        self.app.tabs.select(self.app.missing_tab)
        self.sync()

    def adopt(self):
        if self.source is not self.app.session.current or self.plan is None:
            raise ValueError("数据已变化，请重新诊断。")
        if not self.plan["策略"].isin(["drop_column", "mean", "median", "mode"]).any():
            self.message.set("没有可自动采纳的建议；人工处理项请自行确认。")
            return
        source = self.source
        plan = self.plan.copy(deep=True)
        def work():
            data = apply_missing_recommendations(source)
            pair = self.calculate(data)
            adopted = plan[plan["策略"].isin(["drop_column", "mean", "median", "mode"])]
            self.app.session.commit(data, "智能缺失清洗：采纳全部可执行推荐", operation_type="智能缺失清洗",
                                    fields=adopted["字段"].tolist(),
                                    parameters={"规则": "缺失率>60%删列；|偏度|>1或样本不足用中位数；其他数值均值；文本众数",
                                                "操作": adopted[["字段", "推荐操作", "填充值"]].to_dict("records")})
            return pair, prepare_summary(self.app.session.current)
        def success(result):
            pair, summary = result
            # 概览与采纳在同一任务完成，避免 refresh 另开任务后清掉刚显示的诊断图。
            self.app._prepared_summary = summary
            self.app.refresh()
            self.present(pair, self.app.session.current)
            self.message.set("已采纳并重新诊断；作为一步清洗记录，可点击顶部撤销。人工处理项保持不变。")
        self.app.run_job("采纳全部清洗推荐", work, success)

    def apply_theme(self):
        if self.figure is None: return
        c = self.app.colors
        self.app._theme_figure(self.figure)
        mask = self.figure.dataomni_missing_mask
        rgb = np.empty((*mask.shape, 3)); rgb[:] = to_rgb(c["brand"]); rgb[mask] = to_rgb(c["surface_alt"])
        self.figure.axes[0].images[0].set_data(rgb)
        for patch, color in zip(self.figure.legends[0].get_patches(), [c["brand"], c["surface_alt"]]):
            patch.set_facecolor(color); patch.set_edgecolor(color)
        if self.canvas is not None: self.canvas.draw_idle()

    def save(self):
        if self.figure is None: raise ValueError("请先运行缺失值诊断。")
        path = filedialog.asksaveasfilename(parent=self.app.root, title="保存缺失诊断图", defaultextension=".png",
                                          filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("SVG", "*.svg")])
        if path:
            figure = deepcopy(self.figure); FigureCanvasAgg(figure)
            self.app.run_job("保存缺失诊断图", lambda: save_chart(figure, path, dpi=300), lambda _: None)

    def invalidate(self):
        self.dispose()
        import pandas as pd
        self.app._fill_tree(self.tree, pd.DataFrame(columns=["字段", "缺失数", "推荐操作"]))
        self.message.set("数据已更新，请点击「缺失值诊断」获取最新建议。")
        self.sync()

    def dispose(self):
        if self.canvas is not None:
            self.canvas.get_tk_widget().update_idletasks()
            self.toolbar.destroy(); self.canvas.get_tk_widget().destroy()
        if self.figure is not None:
            FigureCanvasAgg(self.figure); self.figure.clear()
        self.canvas = self.toolbar = self.figure = self.plan = self.source = None
        self.empty.grid()
