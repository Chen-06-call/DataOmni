"""主窗口内的设置视图；主题预览事务和更新结果都交给 Tk 主线程。"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk

from src.core import updater
from src.core.header_translator import load_dictionary
from src.paths import DICTIONARY_PATH
from src.ui.ui_theme import THEMES, save_theme
from src.version import __version__


class SettingsFrame(ttk.Frame):
    def __init__(self, app, parent):
        super().__init__(parent)
        self.app = app
        self.previous = app.theme_key
        self.selected = tk.StringVar(value=self.previous)
        self.auto_check = tk.BooleanVar(value=app.preferences["auto_check_updates"])
        self.notify_updates = tk.BooleanVar(value=app.preferences["notify_updates"])
        self.message = tk.StringVar(value="选择主题可即时预览；保存后下次启动继续使用。")
        self.update_message = tk.StringVar(value="启动时自动检查；也可以在此手动检查新版本。")
        self.dictionary_message = tk.StringVar(value="进入设置时检查本地词典。")
        self.checking = False
        self.closed = False
        self.update_results = queue.Queue()
        self.poll_id = None
        self.active_update = None
        self.theme_buttons = []
        self._build()

    def _build(self):
        px = self.app.px
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        heading = ttk.Frame(self, padding=tuple(px(v) for v in (32, 24, 32, 20)))
        heading.grid(row=0, column=0, sticky="ew")
        heading.columnconfigure(0, weight=1)
        ttk.Label(heading, text="设置", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(heading, text="调整工作环境，查看版本与本地资源状态。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(px(6), 0))
        self.back_button = ttk.Button(heading, text="返回工作台", command=self.back, style="Secondary.TButton")
        self.back_button.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Separator(self).grid(row=1, column=0, sticky="ew")

        body = ttk.Frame(self, padding=px(32))
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=3, uniform="settings-body")
        body.columnconfigure(1, weight=2, uniform="settings-body")
        body.rowconfigure(1, weight=1)
        general = ttk.LabelFrame(body, text="常规设置", padding=px(20))
        general.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, px(24)))
        for col in (0, 1):
            general.columnconfigure(col, weight=1, uniform="themes")
        ttk.Label(general, text="界面主题", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(general, text="四套主题同步作用于工作台、表格、图表与设置页。", style="Muted.TLabel",
                  wraplength=px(430)).grid(row=1, column=0, columnspan=2, sticky="w", pady=(px(6), px(20)))
        for index, (key, palette) in enumerate(THEMES.items()):
            card = ttk.Frame(general, padding=px(12), style="Surface.TFrame")
            card.grid(row=2+index//2, column=index%2, sticky="nsew", padx=(0, px(8)), pady=(0, px(12)))
            card.columnconfigure(0, weight=1)
            radio = ttk.Radiobutton(card, text=palette["label"], value=key, variable=self.selected, command=self.preview)
            radio.grid(row=0, column=0, sticky="w", pady=(0, px(10)))
            self.theme_buttons.append(radio)
            strip = tk.Canvas(card, width=px(160), height=px(56), highlightthickness=0)
            strip.grid(row=1, column=0, sticky="ew")
            strip.create_rectangle(0, 0, px(220), px(56), fill=palette["canvas"], outline="")
            strip.create_rectangle(px(8), px(8), px(44), px(48), fill=palette["surface_alt"], outline="")
            strip.create_rectangle(px(52), px(8), px(146), px(18), fill=palette["brand"], outline="")
            strip.create_rectangle(px(52), px(26), px(146), px(32), fill=palette["muted"], outline="")
            strip.create_rectangle(px(52), px(40), px(120), px(46), fill=palette["surface_alt"], outline="")
        ttk.Label(general, textvariable=self.message, style="Muted.TLabel", wraplength=px(430), justify="left").grid(
            row=4, column=0, columnspan=2, sticky="nw", pady=(px(8), 0))
        self.auto_check_button = ttk.Checkbutton(general, text="启动时自动检查更新", variable=self.auto_check)
        self.auto_check_button.grid(row=5, column=0, columnspan=2, sticky="w", pady=(px(12), 0))
        self.notify_button = ttk.Checkbutton(general, text="发现新版本时弹窗提醒", variable=self.notify_updates)
        self.notify_button.grid(row=6, column=0, columnspan=2, sticky="w", pady=px(4))
        ttk.Label(general, text="保存后生效；关闭弹窗仍可在设置或底部通知中查看新版。\n启动检查仅一次，手动检查始终可用。", style="Muted.TLabel",
                  wraplength=px(430)).grid(row=7, column=0, columnspan=2, sticky="w")
        general.rowconfigure(8, weight=1)

        about = ttk.LabelFrame(body, text="关于", padding=px(20))
        about.grid(row=0, column=1, sticky="new")
        about.columnconfigure(0, weight=1)
        ttk.Label(about, text="智数全析 DataOmni", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(about, text=f"软件版本  {__version__}").grid(row=1, column=0, sticky="w", pady=px(8))
        ttk.Label(about, text="多源数据分析与零代码可视化工作台", style="Muted.TLabel", wraplength=px(330)).grid(row=2, column=0, sticky="w")
        self.check_button = ttk.Button(about, text="检查更新", command=self.check_updates, style="Secondary.TButton")
        self.check_button.grid(row=3, column=0, sticky="w", pady=(px(16), px(8)))
        self.check_progress = ttk.Progressbar(about, mode="indeterminate", length=px(130))
        self.check_progress.grid(row=4, column=0, sticky="ew")
        self.check_progress.grid_remove()
        ttk.Label(about, textvariable=self.update_message, style="Muted.TLabel", wraplength=px(310), justify="left").grid(
            row=5, column=0, sticky="ew", pady=(px(4), 0))
        self.download_button = ttk.Button(about, text="前往下载新版本", command=self.download_update, style="Primary.TButton")
        self.download_button.grid(row=6, column=0, sticky="w", pady=px(8))
        self.download_button.grid_remove()

        dictionary = ttk.LabelFrame(body, text="词典路径", padding=px(20))
        dictionary.grid(row=1, column=1, sticky="new", pady=(px(24), 0))
        dictionary.columnconfigure(0, weight=1)
        ttk.Label(dictionary, text="本地 StarDict", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self.dictionary_path = tk.Text(dictionary, height=4, width=22, wrap="char", relief="flat",
                                       font=(self.app.font, -px(12)), padx=px(8), pady=px(8))
        self.dictionary_path.grid(row=1, column=0, sticky="ew", pady=px(10))
        self.dictionary_path.insert("1.0", str(DICTIONARY_PATH))
        self.dictionary_path.configure(state="disabled")
        ttk.Label(dictionary, textvariable=self.dictionary_message, style="Muted.TLabel", wraplength=px(310), justify="left").grid(
            row=2, column=0, sticky="ew")
        footer = ttk.Frame(self, padding=(px(32), px(16)), style="Status.TFrame")
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, text="返回工作台会保留数据、图表和建模结果。", style="Status.TLabel").grid(row=0, column=0, sticky="w")
        self.cancel_button = ttk.Button(footer, text="取消更改", command=self.cancel, style="Secondary.TButton")
        self.cancel_button.grid(row=0, column=1, padx=px(8))
        self.save_button = ttk.Button(footer, text="保存设置", command=self.save, style="Primary.TButton")
        self.save_button.grid(row=0, column=2)

    def enter(self):
        self.previous = self.app.theme_key
        self.selected.set(self.previous)
        self.auto_check.set(self.app.preferences["auto_check_updates"])
        self.notify_updates.set(self.app.preferences["notify_updates"])
        self.message.set("选择主题可即时预览；未保存直接返回将恢复原主题。")
        try:
            dictionary = load_dictionary()
            size = dictionary.path.stat().st_size / (1024*1024)
            self.dictionary_message.set(f"词典可用 · {size:.1f} MiB\n只读查询，不修改数据库或原始数据。")
        except (OSError, ValueError) as exc:
            self.dictionary_message.set("词典不可用：" + str(exc))

    def preview(self):
        self.app.set_theme(self.selected.get())
        self.message.set("主题预览中，点击保存后下次启动继续使用。")

    def back(self):
        self.cancel()

    def cancel(self):
        self.app.set_theme(self.previous)
        self.app.status_var.set("主题更改已取消" if self.selected.get() != self.previous else "已返回工作台")
        self.app.show_workbench()

    def save(self):
        try:
            save_theme(self.selected.get(), auto_check_updates=self.auto_check.get(), notify_updates=self.notify_updates.get())
        except Exception as exc:
            self.message.set("保存失败：" + str(exc))
            self.app.error(exc)
            return
        self.app.set_theme(self.selected.get())
        self.previous = self.selected.get()
        self.app.preferences.update(theme=self.previous, auto_check_updates=self.auto_check.get(), notify_updates=self.notify_updates.get())
        self.app.status_var.set("主题与更新设置已保存")
        self.app.show_workbench()

    def check_updates(self):
        """使用既有更新接口；手动检查反馈留在设置页，不阻塞训练或主循环。"""
        if self.checking or self.closed:
            return
        self.checking = True
        self.check_button.configure(state="disabled")
        self.active_update = None
        self.download_button.grid_remove()
        self.update_message.set("正在检查更新…")
        self.check_progress.grid()
        self.check_progress.start(12)
        def worker():
            try:
                result = updater.check_update_status()
            except Exception:
                result = updater.UpdateCheckResult("error")
            self.update_results.put(result)
        threading.Thread(target=worker, daemon=True, name="DataOmni-manual-update").start()
        self.poll_id = self.after(100, self._poll_updates)

    def _poll_updates(self):
        self.poll_id = None
        if self.closed:
            return
        try:
            result = self.update_results.get_nowait()
        except queue.Empty:
            self.poll_id = self.after(100, self._poll_updates)
            return
        self.checking = False
        self.check_button.configure(state="normal")
        self.check_progress.stop()
        self.check_progress.grid_remove()
        if result.status == "latest":
            self.update_message.set(f"当前已是最新版本 (v{__version__})")
        elif result.status == "update_available" and result.info is not None:
            self.active_update = result.info
            self.update_message.set(f"发现新版本 v{result.info.version}\n{result.info.release_notes[:240]}")
            self.download_button.grid()
        elif result.status == "remote_older" and result.info is not None:
            self.update_message.set(f"当前版本 v{__version__} 高于远端版本 v{result.info.version}，无需更新。")
        else:
            self.update_message.set("检查更新失败，请检查网络连接")

    def download_update(self):
        if self.active_update is None:
            return
        import webbrowser
        try:
            if not webbrowser.open(self.active_update.download_url):
                raise RuntimeError("无法打开默认浏览器，请稍后重试。")
        except Exception as exc:
            self.app.error(exc)

    def dispose(self):
        self.closed = True
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None
        self.check_progress.stop()
