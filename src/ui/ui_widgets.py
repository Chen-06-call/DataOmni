"""纯界面辅助：DPI、矢量线图标、Tooltip、Grid 与表格布局。"""
from __future__ import annotations

import ctypes
import sys


def enable_windows_dpi():
    """必须在首个 Tk 窗口创建前执行；宿主已设置 DPI 时不重复改变它。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def stack(widget, *, pady=0, padx=0, stretch=False):
    """在单列 Grid 中追加一行，用于操作表单，不依赖 Pack 的请求尺寸。"""
    parent = widget.master
    row = parent.grid_size()[1]
    parent.columnconfigure(0, weight=1)
    if stretch:
        parent.rowconfigure(row, weight=1)
    widget.grid(row=row, column=0, sticky="nsew" if stretch else "ew", pady=pady, padx=padx)
    return widget


def inline(widget, *, padx=0, pady=0, stretch=False):
    """在工具/字段行里追加一列；仅明确标记的列分配额外宽度。"""
    parent = widget.master
    column = parent.grid_size()[0]
    parent.columnconfigure(column, weight=1 if stretch else 0)
    widget.grid(row=0, column=column, sticky="nsew", padx=padx, pady=pady)
    return widget


class Tooltip:
    """悬停与键盘焦点均可查看；离开、按键、销毁时取消定时任务。"""
    def __init__(self, widget, text, colors, *, delay=500):
        self.widget, self.text, self.colors = widget, text, colors
        self._base_text = text
        self.disabled_reason = None
        self.delay, self.after_id, self.window = delay, None, None
        for event in ("<Enter>", "<FocusIn>"):
            widget.bind(event, self.schedule, add=True)
        for event in ("<Leave>", "<FocusOut>", "<ButtonPress>", "<KeyPress>", "<Destroy>"):
            widget.bind(event, self.hide, add=True)

    def schedule(self, _event=None):
        self.hide()
        self.after_id = self.widget.after(self.delay, self.show)

    def show(self):
        import tkinter as tk
        self.after_id = None
        if not self.widget.winfo_exists():
            return
        c = self.colors()
        text=self.text
        try:
            disabled=('disabled' in self.widget.state()) if hasattr(self.widget,'state') else str(self.widget.cget('state'))=='disabled'
            if disabled:
                from src.ui.themed_dialogs import app_for
                app=app_for(self.widget)
                # Field checkboxes already carry a precise type/target-leakage reason.
                specific_field = self.widget.winfo_class() == 'TCheckbutton' and self.text and app is not None and app.session.current is not None and not app.busy
                if callable(self.disabled_reason):text=self.disabled_reason()
                elif not specific_field and app is not None and hasattr(app,'disabled_reason'):text=app.disabled_reason(self.widget)
        except (tk.TclError,AttributeError):pass
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        label = tk.Label(self.window, text=text, bg=c["ink"], fg=c["canvas"],
                         relief="flat", padx=10, pady=6, wraplength=min(520,max(240,self.widget.winfo_screenwidth()//2)),justify="left")
        label.grid()
        self.window.update_idletasks()
        x = min(self.widget.winfo_rootx(), self.widget.winfo_screenwidth() - self.window.winfo_reqwidth() - 12)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        if y+self.window.winfo_reqheight()>self.widget.winfo_screenheight()-12:
            y=max(12,self.widget.winfo_rooty()-self.window.winfo_reqheight()-6)
        self.window.geometry(f"+{max(0, x)}+{y}")

    def hide(self, _event=None):
        if self.after_id is not None:
            self.widget.after_cancel(self.after_id)
            self.after_id = None
        if self.window is not None:
            window,self.window=self.window,None
            try:
                if window.winfo_exists():window.destroy()
            except Exception:pass


def icon_image(master, name, color, size=20):
    """从几何线条高倍采样生成 PhotoImage，避开彩色 emoji 的字体依赖。"""
    from PIL import Image, ImageDraw, ImageTk
    image = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(image)
    def line(points, width=7):
        draw.line([(x * 4, y * 4) for x, y in points], fill=color, width=width, joint="curve")
    def box(coords):
        draw.rectangle(tuple(v * 4 for v in coords), outline=color, width=7)
    if name == "open":
        line([(3, 19), (3, 5), (9, 5), (11, 8), (21, 8), (21, 12)])
        line([(3, 19), (7, 11), (22, 11), (18, 19), (3, 19)])
    elif name == "undo":
        line([(8, 4), (3, 9), (8, 14)])
        line([(3, 9), (14, 9), (19, 12), (19, 16), (16, 19), (10, 19)])
    elif name == "reset":
        draw.arc((12, 12, 84, 84), 35, 310, fill=color, width=7)
        line([(16, 3), (21, 5), (20, 10)])
    elif name == "convert":
        line([(3, 7), (20, 7), (16, 3)])
        line([(21, 17), (4, 17), (8, 21)])
    elif name == "report":
        line([(5, 3), (15, 3), (20, 8), (20, 21), (5, 21), (5, 3)])
        line([(15, 3), (15, 8), (20, 8)])
        line([(8, 12), (17, 12)])
        line([(8, 16), (15, 16)])
    elif name == "export":
        line([(12, 3), (12, 16)])
        line([(7, 11), (12, 16), (17, 11)])
        line([(3, 15), (3, 21), (21, 21), (21, 15)])
    elif name == "settings":
        for x, y in ((6, 7), (12, 16), (18, 9)):
            line([(x, 3), (x, 21)])
            draw.ellipse(((x-2)*4, (y-2)*4, (x+2)*4, (y+2)*4), fill=color)
    elif name == "help":
        draw.ellipse((8, 8, 88, 88), outline=color, width=7)
        line([(8, 8), (9, 6), (14, 6), (16, 8), (16, 10), (12, 13), (12, 15)])
        draw.ellipse((44, 70, 52, 78), fill=color)
    elif name == "table":
        box((3, 4, 21, 20))
        line([(3, 9), (21, 9)])
        line([(9, 9), (9, 20)])
        line([(3, 14), (21, 14)])
    elif name == "clean":
        line([(5, 3), (19, 3), (14, 10), (14, 20), (10, 18), (10, 10), (5, 3)])
    elif name == "analysis":
        box((3, 3, 21, 21));line([(3, 9), (21, 9)]);line([(9, 3), (9, 21)]);line([(9, 15), (21, 15)])
    elif name == "model":
        for x,y in ((5,6),(18,5),(12,18)):
            draw.ellipse(((x-2)*4,(y-2)*4,(x+2)*4,(y+2)*4),outline=color,width=6)
        line([(7,6),(16,5)]);line([(6,8),(11,16)]);line([(17,7),(13,16)])
    elif name == "chart":
        line([(4, 3), (4, 20), (22, 20)])
        line([(8, 16), (8, 11)])
        line([(13, 16), (13, 7)])
        line([(18, 16), (18, 3)])
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=master)


def chart_toolbar(canvas, parent, app):
    """保留 Matplotlib 导航命令，仅将默认英文提示换成统一的中文延时提示。"""
    from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

    class ChineseToolbar(NavigationToolbar2Tk):
        # 不注册库自带提示，防止同一按钮出现中英文两套悬浮窗。
        toolitems = tuple((name, None, image, command)
                          for name, _tip, image, command in NavigationToolbar2Tk.toolitems)

    toolbar = ChineseToolbar(canvas, parent, pack_toolbar=False)
    labels = {
        "Home": "恢复图表的初始视图", "Back": "返回上一个图表视图", "Forward": "前进到下一个图表视图",
        "Pan": "平移图表：拖动鼠标移动视图，再次点击退出", "Zoom": "框选缩放：拖出矩形放大，再次点击退出",
        "Subplots": "调整子图边距与间距", "Save": "保存当前图表为图片；高清导出可在可视化页设置 DPI",
    }
    toolbar.dataomni_tooltips = [app.add_tooltip(button, labels.get(name, f"图表操作：{name}"))
                                for name, button in toolbar._buttons.items()]
    return toolbar


def table_column_guides(tree, colors, px):
    """在 Treeview 内容区绘制细列线；跟随拉伸/水平滚动，不改底层表格数据。"""
    import tkinter as tk
    lines, pending = [], [None]
    def paint():
        pending[0] = None
        if not tree.winfo_exists(): return
        for line in lines: line.destroy()
        lines.clear()
        display = tree["displaycolumns"]
        columns = tree["columns"] if display == ("#all",) else display
        if not tree.get_children(): return
        widths = [tree.column(c, "width") for c in columns]
        bounds = next((tree.bbox(item) for item in tree.get_children() if tree.bbox(item)), ())
        top = bounds[1] if bounds else px(40)
        left = -round(tree.xview()[0]*sum(widths))+1
        for width in widths[:-1]:
            left += width
            if 1 < left < tree.winfo_width()-2:
                line = tk.Frame(tree, width=1, bg=colors()["border"], borderwidth=0)
                line.place(x=left, y=top, width=1, height=max(0, tree.winfo_height()-top-1))
                lines.append(line)
    def schedule(_event=None):
        if pending[0] is None: pending[0] = tree.after_idle(paint)
    def dispose(event):
        if event.widget is tree and pending[0] is not None:
            tree.after_cancel(pending[0]); pending[0] = None
    for event in ("<Configure>", "<B1-Motion>", "<ButtonRelease-1>", "<MouseWheel>"):
        tree.bind(event, schedule, add=True)
    tree.bind("<Destroy>", dispose, add=True)
    tree.refresh_guides = schedule
    return schedule
