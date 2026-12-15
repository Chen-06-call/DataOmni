"""主窗口内的设置视图；主题预览事务和更新结果都交给 Tk 主线程。"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from src.core import updater
from src.ui.ui_theme import THEMES, LAYOUTS, DEFAULT_THEME, DEFAULT_LAYOUT, save_theme
from src.version import __version__


class SettingsFrame(ttk.Frame):
    def __init__(self, app, parent):
        super().__init__(parent)
        self.app = app
        self.previous_layout = app.layout_key
        self.selected_layout = tk.StringVar(value=self.previous_layout)
        self.previous = app.theme_key
        self.selected = tk.StringVar(value=self.previous)
        self.auto_check = tk.BooleanVar(value=app.preferences["auto_check_updates"])
        self.notify_updates = tk.BooleanVar(value=app.preferences["notify_updates"])
        self.auto_restore=tk.BooleanVar(value=app.preferences.get('auto_restore',True))
        self.message = tk.StringVar(value="选择主题可即时预览；保存后下次启动继续使用。")
        self.update_message = tk.StringVar(value="启动时自动检查；也可以在此手动检查新版本。")
        self.checking = False
        self.closed = False
        self.update_results = queue.Queue()
        self.poll_id = None
        self.active_update = None
        self.download_cancel = threading.Event()
        self.download_thread = None
        self.download_window = None
        self.download_events = queue.Queue()
        self.download_poll_id = None
        self.download_progress_lock = threading.Lock()
        self.download_latest_progress = None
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
        ttk.Label(heading, text="调整工作环境，查看软件版本与更新状态。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(px(6), 0))
        self.back_button = ttk.Button(heading, text="返回工作台", command=self.back, style="Secondary.TButton")
        self.back_button.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Separator(self).grid(row=1, column=0, sticky="ew")

        holder=ttk.Frame(self)
        holder.grid(row=2,column=0,sticky='nsew')
        body=self.app._scroll_page(holder)
        body.columnconfigure(0, weight=3, uniform="settings-body")
        body.columnconfigure(1, weight=2, uniform="settings-body")
        body.rowconfigure(1, weight=1)
        general = ttk.LabelFrame(body, text="常规设置", padding=px(20))
        general.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, px(24)))
        for col in (0, 1):
            general.columnconfigure(col, weight=1, uniform="themes")
        ttk.Label(general, text="界面主题", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(general, text="六套主题同步作用于工作台、表格、图表与设置页。", style="Muted.TLabel",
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
        ttk.Label(general, text="布局 · 与主题独立", style="Section.TLabel").grid(row=5, column=0, columnspan=2, sticky="w")
        layouts = ttk.Frame(general)
        layouts.grid(row=6, column=0, columnspan=2, sticky="ew")
        for col, (key, label) in enumerate(LAYOUTS.items()):
            ttk.Radiobutton(layouts, text=f"{key} · {label}", variable=self.selected_layout, value=key,
                            command=self.preview).grid(row=col, column=0, sticky="w",pady=px(4))
        ttk.Label(general, textvariable=self.message, style="Muted.TLabel", wraplength=px(430), justify="left").grid(
            row=7, column=0, columnspan=2, sticky="nw", pady=(px(8), 0))
        self.auto_check_button = ttk.Checkbutton(general, text="启动时自动检查更新", variable=self.auto_check)
        self.auto_check_button.grid(row=8, column=0, columnspan=2, sticky="w", pady=(px(12), 0))
        self.notify_button = ttk.Checkbutton(general, text="发现新版本时弹窗提醒", variable=self.notify_updates)
        self.notify_button.grid(row=9, column=0, columnspan=2, sticky="w", pady=px(4))
        ttk.Label(general, text="保存后生效；关闭弹窗仍可在设置或底部通知中查看新版。\n启动检查仅一次，手动检查始终可用。", style="Muted.TLabel",
                  wraplength=px(430)).grid(row=10, column=0, columnspan=2, sticky="w")
        general.rowconfigure(11, weight=1)
        self.auto_restore_button=ttk.Checkbutton(general,text='自动保存会话，下次启动时提示恢复',variable=self.auto_restore)
        self.auto_restore_button.grid(row=11,column=0,columnspan=2,sticky='nw',pady=px(8))
        ttk.Label(general,text='仅保存在本机用户配置目录；关闭此项会删除临时恢复文件。',style='Muted.TLabel',wraplength=px(430)).grid(row=12,column=0,columnspan=2,sticky='w')

        ttk.Button(general,text='管理最近文件',command=self.app.open_recent).grid(row=13,column=0,columnspan=2,sticky='w',pady=px(12))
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
        self.download_button = ttk.Button(about, text="立即更新", command=self.download_update, style="Primary.TButton")
        self.download_button.grid(row=6, column=0, sticky="w", pady=px(8))
        self.download_button.grid_remove()

        footer = ttk.Frame(self, padding=(px(32), px(16)), style="Status.TFrame")
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, text="返回工作台会保留数据、图表和建模结果。", style="Status.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(footer, text="恢复默认", command=self.restore_defaults).grid(row=0, column=3, padx=px(8))
        self.cancel_button = ttk.Button(footer, text="取消更改", command=self.cancel, style="Secondary.TButton")
        self.cancel_button.grid(row=0, column=4, padx=px(8))
        self.save_button = ttk.Button(footer, text="保存设置", command=self.save, style="Primary.TButton")
        self.save_button.grid(row=0, column=5)

    def enter(self):
        self.previous = self.app.theme_key
        self.previous_layout = self.app.layout_key
        self.selected.set(self.previous)
        self.selected_layout.set(self.previous_layout)
        self.auto_check.set(self.app.preferences["auto_check_updates"])
        self.notify_updates.set(self.app.preferences["notify_updates"])
        self.auto_restore.set(self.app.preferences.get('auto_restore',True))
        self.message.set("选择主题可即时预览；未保存直接返回将恢复原主题。")

    def restore_defaults(self):
        self.selected.set(DEFAULT_THEME)
        self.selected_layout.set(DEFAULT_LAYOUT)
        self.auto_check.set(True)
        self.notify_updates.set(True)
        self.auto_restore.set(True)
        self.preview()

    def preview(self):
        self.app.set_layout(self.selected_layout.get())
        self.app.set_theme(self.selected.get())
        self.message.set("主题与布局预览中，点击保存后下次启动继续使用。")

    def back(self):
        self.cancel()

    def cancel(self):
        self.app.set_layout(self.previous_layout)
        self.app.set_theme(self.previous)
        self.app.status_var.set("更改已取消" if self.selected.get() != self.previous or self.selected_layout.get() != self.previous_layout else "已返回工作台")
        self.app.show_workbench()

    def save(self):
        try:
            save_theme(self.selected.get(), auto_check_updates=self.auto_check.get(), notify_updates=self.notify_updates.get(),auto_restore=self.auto_restore.get(), layout=self.selected_layout.get())
        except Exception as exc:
            self.message.set("保存失败：" + str(exc))
            self.app.error(exc)
            return
        self.app.set_theme(self.selected.get())
        self.app.set_layout(self.selected_layout.get())
        self.previous_layout = self.selected_layout.get()
        self.previous = self.selected.get()
        self.app.preferences.update(layout=self.previous_layout,theme=self.previous, auto_check_updates=self.auto_check.get(), notify_updates=self.notify_updates.get(),auto_restore=self.auto_restore.get())
        if not self.auto_restore.get():
            if self.app._recovery_timer is not None:self.app.root.after_cancel(self.app._recovery_timer);self.app._recovery_timer=None
            # Existing queued writes must finish before the checkpoint is removed.
            self.app.disable_recovery()
        else:self.app.schedule_checkpoint()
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
        if self.active_update is None or self.download_thread is not None and self.download_thread.is_alive():
            return
        if self.app.busy:
            self.app.status_var.set("当前任务仍在处理中，请完成后再更新。")
            return
        if not messagebox.askyesno("确认更新", "更新将重启软件，未保存的当前数据可能丢失，是否继续？", parent=self):
            return
        self._close_download_window()
        self.download_cancel.clear()
        self.download_latest_progress = None
        self.download_events = queue.Queue()
        win = tk.Toplevel(self)
        self.download_window = win
        win.title("正在下载 DataOmni 更新")
        win.transient(self.winfo_toplevel())
        win.grab_set()
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.cancel_download)
        panel = ttk.Frame(win, padding=self.app.px(22))
        panel.pack(fill="both", expand=True)
        title = ttk.Label(panel, text=f"下载 v{self.active_update.version} 更新包", style="Section.TLabel")
        title.grid(row=0, column=0, columnspan=2, sticky="w")
        self.download_detail = tk.StringVar(value="准备下载…")
        ttk.Label(panel, textvariable=self.download_detail, style="Muted.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 10))
        self.download_progress = ttk.Progressbar(panel, mode="determinate", length=self.app.px(360), maximum=100)
        self.download_progress.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.download_cancel_button = ttk.Button(panel, text="取消下载", command=self.cancel_download, style="Secondary.TButton")
        self.download_cancel_button.grid(row=3, column=1, sticky="e", pady=(16, 0))
        self.download_retry_button = ttk.Button(panel, text="重试", command=self.download_update, style="Primary.TButton")
        self.download_retry_button.grid(row=3, column=0, sticky="w", pady=(16, 0))
        self.download_retry_button.grid_remove()
        self.app._apply_native_theme(win)
        win.update_idletasks()
        win.geometry(f"+{max(0, self.app.root.winfo_rootx() + (self.app.root.winfo_width()-win.winfo_reqwidth())//2)}+{max(0, self.app.root.winfo_rooty() + (self.app.root.winfo_height()-win.winfo_reqheight())//2)}")
        info = self.active_update
        def progress(done, total, elapsed):
            with self.download_progress_lock:
                self.download_latest_progress = (done, total, elapsed)
        def worker():
            try:
                result = updater.download_update(info.download_url, cancel_event=self.download_cancel,
                                                 progress_callback=progress, expected_sha256=info.sha256)
                self.download_events.put(("finished", result))
            except updater.UpdateCancelled:
                self.download_events.put(("cancelled", None))
            except Exception as exc:
                self.download_events.put(("failed", exc))
        self.download_thread = threading.Thread(target=worker, daemon=True, name="DataOmni-download")
        self.download_thread.start()
        self.download_poll_id = self.after(100, self._poll_download)

    def _poll_download(self):
        self.download_poll_id = None
        if self.closed:
            return
        with self.download_progress_lock:
            progress = self.download_latest_progress
            self.download_latest_progress = None
        if progress:
            self._download_progress(*progress)
        try:
            kind, value = self.download_events.get_nowait()
        except queue.Empty:
            self.download_poll_id = self.after(100, self._poll_download)
            return
        if self.download_cancel.is_set():
            self._download_cancelled()
        elif kind == "finished":
            self._download_finished(value)
        elif kind == "cancelled":
            self._download_cancelled()
        else:
            self._download_failed(value)

    def _download_progress(self, done, total, elapsed):
        if not self.download_window or not self.download_window.winfo_exists():
            return
        done_mb = done / 1048576
        rate = done / max(elapsed, 1e-6)
        if total:
            self.download_progress.stop()
            self.download_progress.configure(mode="determinate")
            percent = min(100, done * 100 / total)
            self.download_progress.configure(value=percent)
            remain = max(0, total - done) / max(rate, 1e-6)
            self.download_detail.set(f"{percent:.1f}% · {done_mb:.1f}/{total/1048576:.1f} MB · 剩余约 {remain:.0f} 秒")
        else:
            if self.download_progress.cget("mode") != "indeterminate":
                self.download_progress.configure(mode="indeterminate")
                self.download_progress.start(15)
            self.download_detail.set(f"已下载 {done_mb:.1f} MB · 大小未知，剩余时间待估算")

    def cancel_download(self):
        self.download_cancel.set()
        self.download_cancel_button.configure(state="disabled")
        self.download_detail.set("正在取消下载…")

    def _download_cancelled(self):
        self.download_thread = None
        if self.download_window and self.download_window.winfo_exists():
            self.download_window.grab_release(); self.download_window.destroy()
        self.download_window = None
        self.app.status_var.set("更新下载已取消")

    def _download_failed(self, exc):
        self.download_thread = None
        if self.download_window and self.download_window.winfo_exists():
            self.download_progress.stop()
            self.download_detail.set("更新失败：" + str(exc)[:100])
            self.download_window.protocol("WM_DELETE_WINDOW", self._close_download_window)
            self.download_cancel_button.configure(text="关闭", state="normal", command=self._close_download_window)
            self.download_retry_button.grid()
        self.app.status_var.set("更新包下载失败，可重试")

    def _close_download_window(self):
        if self.download_window and self.download_window.winfo_exists():
            self.download_window.grab_release(); self.download_window.destroy()
        self.download_window = None

    def _download_finished(self, result):
        self.download_thread = None
        try:
            if self.app.busy:
                raise RuntimeError("当前任务仍在处理中，请完成后再更新。")
            if not messagebox.askyesno("准备重启更新", "更新包已下载。即将重启并更新，请确认当前工作已保存。\n现在安装并重启？选择“否”可继续分析。", parent=self.download_window or self):
                self._close_download_window()
                self.app.status_var.set("更新包已下载，已取消本次安装；当前数据保留")
                return
            script = updater.create_update_script(result.path)
            updater.launch_update_script(script)
            self._close_download_window()
            self.app.close(force=True)
        except Exception as exc:
            self._download_failed(exc)

    def dispose(self):
        self.closed = True
        self.download_cancel.set()
        if self.download_poll_id is not None:
            self.after_cancel(self.download_poll_id)
            self.download_poll_id = None
        if self.download_window and self.download_window.winfo_exists():
            self.download_window.grab_release(); self.download_window.destroy()
            self.download_window = None
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None
        self.check_progress.stop()
