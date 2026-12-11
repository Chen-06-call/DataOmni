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
    def __init__(self, widget, text, colors, *, delay=450):
        self.widget, self.text, self.colors = widget, text, colors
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
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        label = tk.Label(self.window, text=self.text, bg=c["ink"], fg=c["canvas"],
                         relief="flat", padx=10, pady=6)
        label.grid()
        self.window.update_idletasks()
        x = min(self.widget.winfo_rootx(), self.widget.winfo_screenwidth() - self.window.winfo_reqwidth() - 12)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.window.geometry(f"+{max(0, x)}+{y}")

    def hide(self, _event=None):
        if self.after_id is not None:
            self.widget.after_cancel(self.after_id)
            self.after_id = None
        if self.window is not None:
            self.window.destroy()
            self.window = None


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
    elif name == "export":
        line([(12, 3), (12, 16)])
        line([(7, 11), (12, 16), (17, 11)])
        line([(3, 15), (3, 21), (21, 21), (21, 15)])
    elif name == "settings":
        for x, y in ((6, 7), (12, 16), (18, 9)):
            line([(x, 3), (x, 21)])
            draw.ellipse(((x-2)*4, (y-2)*4, (x+2)*4, (y+2)*4), fill=color)
    elif name == "table":
        box((3, 4, 21, 20))
        line([(3, 9), (21, 9)])
        line([(9, 9), (9, 20)])
        line([(3, 14), (21, 14)])
    elif name == "chart":
        line([(4, 3), (4, 20), (22, 20)])
        line([(8, 16), (8, 11)])
        line([(13, 16), (13, 7)])
        line([(18, 16), (18, 3)])
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=master)
