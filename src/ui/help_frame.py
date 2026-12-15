"""主窗口内的新手教程；示意图只负责说明，示例导入复用现有异步流程。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


STEPS = (
    ("数据导入", "从一张表开始", "点击顶部文件图标导入本地表格，或先体验鸢尾花示例。导入后，在中央检查前 10 行、字段与缺失概览。", "入口：文件 → 导入数据 / 空白工作区"),
    ("数据清洗", "先检查，再处理", "在参数窗格选择字段，处理缺失值、识别异常值或去重。操作后查看质量对比；需要时可「撤销上一步」。", "入口：清洗 → 参数窗格"),
    ("一键可视化", "让数据呈现分布", "在「可视化」选择图表与字段。小提琴图用分类 X 和数值 Y；气泡图还需大小字段。可自定义配色。", "入口：可视化 → 图表与多视图"),
    ("智能建模", "用指标理解结果", "回归预测数值，分类预测类别，聚类发现分组。选择特征与目标后开始建模，查看 MAE、R²、F1 或轮廓系数。", "入口：建模 → 训练与模型对比"),
    ("导出结果", "把分析带走", "顶部「生成报告」汇总为 Word 或 Markdown。也可分别导出当前数据、图片、模型指标及预测结果。", "入口：顶部「生成报告」 / 数据与建模导出"),
)


class HelpFrame(ttk.Frame):
    """复用堆叠视图；返回只抬升工作台，不重新创建会话或图表。"""
    def __init__(self, app, parent):
        super().__init__(parent)
        self.app = app
        self.cards = []
        self.illustrations = []
        self.wrap_labels = []
        self.confirming = False
        self.message = tk.StringVar(value="示例在本地加载，无需联网；训练与导出由你按步骤操作。")
        self._build()
        self.apply_theme()

    def _build(self):
        app, px = self.app, self.app.px
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        heading = ttk.Frame(self, padding=(px(32), px(24), px(32), px(20)))
        heading.grid(row=0, column=0, sticky="ew")
        heading.columnconfigure(0, weight=1)
        ttk.Label(heading, text="新手教程", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(heading, text="从第一份数据到可分享的结果，跟着五步开始分析。", style="Muted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(px(6), 0))
        self.back_button = ttk.Button(heading, text="返回工作台", command=app.show_workbench, style="Secondary.TButton")
        self.back_button.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Separator(self).grid(row=1, column=0, sticky="ew")

        # 教程内容独立滚动，最小窗口和高 DPI 下仍能看到固定的返回/体验按钮。
        viewport = ttk.Frame(self)
        viewport.grid(row=2, column=0, sticky="nsew", padx=px(32), pady=(px(12), 0))
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(viewport, highlightthickness=0, borderwidth=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=self.canvas.yview, style="Help.Vertical.TScrollbar")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.content = ttk.Frame(self.canvas)
        window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        for col in range(3):
            self.content.columnconfigure(col, weight=1, uniform="help-cards")
        self.content.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        intro = ttk.Frame(self.content, padding=(0, px(4), 0, px(16)))
        intro.grid(row=0, column=0, columnspan=3, sticky="ew")
        intro.columnconfigure(0, weight=1)
        ttk.Label(intro, text="导入 → 清洗 → 可视化 → 建模 → 导出", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(intro, text="下方图形均为操作示意", style="Muted.TLabel").grid(row=0, column=1, sticky="e")
        for index, (title, subtitle, body, location) in enumerate(STEPS):
            card = ttk.Frame(self.content, padding=px(20), style="Surface.TFrame")
            card.grid(row=1+index//3, column=index%3, sticky="nsew", padx=(0, px(12)), pady=(0, px(12)))
            card.columnconfigure(1, weight=1)
            self.cards.append(card)
            ttk.Label(card, text=f"0{index+1}", style="Help.Number.TLabel").grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, px(12)))
            ttk.Label(card, text=title, style="Help.Heading.TLabel").grid(row=0, column=1, sticky="w")
            ttk.Label(card, text=subtitle, style="Help.Muted.TLabel").grid(row=1, column=1, sticky="w", pady=(px(2), 0))
            drawing = tk.Canvas(card, height=px(76), width=1, highlightthickness=0, borderwidth=0)
            drawing.grid(row=2, column=0, columnspan=2, sticky="ew", pady=px(12))
            drawing.bind("<Configure>", lambda _e, i=index: self._draw(i))
            self.illustrations.append(drawing)
            label = ttk.Label(card, text=body, style="Help.Body.TLabel", justify="left", wraplength=px(350))
            label.grid(row=3, column=0, columnspan=2, sticky="new")
            route = ttk.Label(card, text=location, style="Help.Muted.TLabel", wraplength=px(350))
            route.grid(row=4, column=0, columnspan=2, sticky="sw", pady=(px(12), 0))
            card.rowconfigure(3, weight=1)
            card.bind("<Configure>", lambda e, labels=(label, route): self._wrap(e, labels))
            self.wrap_labels.extend((label, route))

        faq = ttk.Frame(self.content, padding=px(20), style="Surface.TFrame")
        faq.grid(row=2, column=2, sticky="nsew", padx=(0, px(12)), pady=(0, px(12)))
        faq.columnconfigure(0, weight=1)
        self.faq_card = faq
        ttk.Label(faq, text="常见问题", style="Help.Heading.TLabel").grid(row=0, column=0, sticky="w", pady=(0, px(10)))
        faq_labels = []
        for index, (question, answer) in enumerate((
            ("为什么我的图表出不来？", "先导入数据并选好字段；直方图等需要数值列。气泡图的大小列不能含负值，修改后请重新生成。"),
            ("怎么汉化英文列名？", "在中央「数据预览」点击「自定义汉化」，或双击表头手动改名；「恢复原文」可恢复最初列名，操作支持撤销。"),
            ("离开教程会丢失分析吗？", "切换页面保留数据、图表和模型。退出程序前请导出；加载示例会替换当前数据。"),
        )):
            q = ttk.Label(faq, text=question, style="Help.Question.TLabel", wraplength=px(350))
            a = ttk.Label(faq, text=answer, style="Help.Muted.TLabel", wraplength=px(350), justify="left")
            q.grid(row=1+index*2, column=0, sticky="w", pady=(px(6), px(4)))
            a.grid(row=2+index*2, column=0, sticky="w", pady=(0, px(6)))
            faq_labels.extend((q, a))
        faq.bind("<Configure>", lambda e: self._wrap(e, faq_labels))

        def wheel(event):
            # 只绑定教程子树，避免隐藏教程抢走工作台滚轮事件。
            self.canvas.yview_scroll(-int(event.delta/120), "units")
        def bind_tree(widget):
            widget.bind("<MouseWheel>", wheel, add=True)
            for child in widget.winfo_children():
                bind_tree(child)
        bind_tree(viewport)

        footer = ttk.Frame(self, padding=(px(32), px(16), px(32), px(20)))
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, text="用鸢尾花数据练习一次", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self.message_label = ttk.Label(footer, textvariable=self.message, style="Muted.TLabel", wraplength=px(660))
        self.message_label.grid(row=1, column=0, sticky="w", pady=(px(4), 0))
        self.demo_button = app._button(footer, "一键体验完整流程", self.start_demo, primary=True)
        self.demo_button.grid(row=0, column=1, rowspan=2, sticky="e", padx=(px(20), 0))
        footer.bind("<Configure>", lambda e: self.message_label.configure(wraplength=max(px(250), e.width-self.demo_button.winfo_reqwidth()-px(100))))
        self.confirm_row = ttk.Frame(footer)
        self.confirm_row.grid(row=2, column=0, columnspan=2, sticky="w", pady=(px(10), 0))
        self.confirm_button = app._button(self.confirm_row, "继续加载示例", lambda: self.start_demo(confirmed=True))
        self.confirm_button.grid(row=0, column=0)
        self.keep_button = ttk.Button(self.confirm_row, text="保留当前数据", command=self._cancel_demo)
        self.keep_button.grid(row=0, column=1, padx=px(8))
        self.confirm_row.grid_remove()

    def _wrap(self, event, labels):
        for label in labels:
            label.configure(wraplength=max(self.app.px(150), event.width-self.app.px(40)))

    def enter(self):
        self._cancel_demo()
        self.canvas.yview_moveto(0)
        self.app._sync_controls()

    def _cancel_demo(self):
        self.confirming = False
        self.confirm_row.grid_remove()
        self.message.set("示例在本地加载，无需联网；训练与导出由你按步骤操作。")

    def start_demo(self, *, confirmed=False):
        if self.app.busy:
            self.message.set("当前任务正在处理中，请完成后再加载示例。")
            return
        # 显式确认留在页面内；防止体验按钮无提示覆盖用户正在分析的数据。
        if self.app.session.current is not None and not confirmed:
            self.confirming = True
            self.message.set("当前已有数据。请先返回工作台导出需要保留的结果；继续加载将替换本次数据与图表。")
            self.confirm_row.grid()
            return
        self._cancel_demo()
        self.app.start_tutorial_demo()

    def apply_theme(self):
        c, px = self.app.colors, self.app.px
        style = ttk.Style(self)
        style.configure("Help.Vertical.TScrollbar", background=c["border"], troughcolor=c["canvas"],
                        bordercolor=c["canvas"], lightcolor=c["canvas"], darkcolor=c["canvas"],
                        arrowcolor=c["muted"], borderwidth=0, relief="flat")
        style.map("Help.Vertical.TScrollbar", background=[("active", c["surface_alt"]), ("!active", c["border"])])
        for name, size, weight, color in (
            ("Number", 22, "bold", "brand"), ("Heading", 16, "bold", "ink"),
            ("Body", 14, "normal", "ink"), ("Muted", 12, "normal", "muted"),
            ("Question", 13, "bold", "ink"),
        ):
            style.configure(f"Help.{name}.TLabel", background=c["surface"], foreground=c[color],
                            font=(self.app.font, -px(size), weight))
        for index in range(len(self.illustrations)):
            self._draw(index)

    def _draw(self, index):
        """以主题色绘制数据操作示意，避免外部图片和 emoji 在高 DPI 下失真。"""
        canvas = self.illustrations[index]
        c, px = self.app.colors, self.app.px
        canvas.configure(bg=c["surface"])
        canvas.delete("all")
        width = max(canvas.winfo_width(), px(200))
        # 使用固定逻辑高度和自适应横向坐标，窄窗口不会裁掉图示。
        sx = lambda v: v/320*width
        sy = lambda v: px(v)
        def line(points, color="border", **kwargs):
            coords = [coordinate for x, y in points for coordinate in (sx(x), sy(y))]
            canvas.create_line(*coords, fill=c[color], width=px(2), **kwargs)
        def box(x, y, w, h, color="border", fill="surface"):
            canvas.create_rectangle(sx(x), sy(y), sx(x+w), sy(y+h), outline=c[color], fill=c[fill], width=px(1))
        def text(x, y, value, color="muted"):
            canvas.create_text(sx(x), sy(y), text=value, fill=c[color], font=(self.app.font, -px(11)))
        if index == 0:
            box(4, 3, 308, 68)
            box(4, 3, 308, 16, fill="surface_alt")
            for x in (107, 210): line([(x, 3), (x, 71)])
            for y in (36, 53): line([(4, y), (312, y)])
            for x, value in ((55, "花萼"), (158, "花瓣"), (262, "品种")):
                text(x, 11, value)
            for x, y in ((30, 27), (132, 27), (233, 27), (30, 44), (233, 44), (30, 61), (132, 61)):
                line([(x, y), (x+45, y)], color="brand")
        elif index == 1:
            for offset, caption in ((4, "检查"), (200, "处理")):
                text(offset+52, 10, caption)
                for row in range(3):
                    for col in range(4):
                        missing = offset == 4 and (row, col) in ((0, 2), (2, 1))
                        box(offset+col*25, 23+row*16, 18, 10, fill="surface_alt" if missing else "brand")
            line([(124, 44), (176, 44)], color="muted", arrow="last")
        elif index == 2:
            line([(8, 66), (310, 66)])
            for center, spread in ((57, 26), (159, 38), (260, 19)):
                points = [(center, 5), (center-spread*.3, 19), (center-spread, 40), (center-spread*.5, 54),
                          (center, 64), (center+spread*.5, 54), (center+spread, 40), (center+spread*.3, 19), (center, 5)]
                coords = [v for x, y in points for v in (sx(x), sy(y))]
                canvas.create_polygon(*coords, fill=c["surface_alt"], outline=c["brand"], smooth=True, width=px(2))
                line([(center, 23), (center, 53)], color="brand")
        elif index == 3:
            line([(8, 4), (8, 67), (310, 67)])
            line([(24, 60), (288, 12)], color="brand")
            for x, y in ((34, 53), (66, 57), (110, 39), (141, 45), (186, 25), (230, 30), (280, 13)):
                canvas.create_oval(sx(x-3), sy(y-3), sx(x+3), sy(y+3), fill=c["brand"], outline="")
        else:
            box(12, 4, 100, 66)
            for y in (22, 38, 54): line([(23, y), (100, y)])
            for x in (48, 77): line([(x, 14), (x, 63)])
            line([(130, 39), (185, 39)], color="muted", arrow="last")
            box(206, 4, 100, 66)
            line([(217, 60), (217, 16)], color="muted")
            for x, y in ((234, 42), (259, 23), (284, 31)):
                box(x, y, 12, 60-y, color="brand", fill="brand")
