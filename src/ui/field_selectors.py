"""可滚动字段控件：不适配字段保留可见并置灰，键盘/全选也不能选中。"""
import tkinter as tk
from tkinter import ttk
from src.ui.ui_widgets import Tooltip


class CheckFieldList(ttk.Frame):
    def __init__(self, parent, app, *, height=140, command=None, columns=1):
        super().__init__(parent)
        self.app, self.command = app, command
        self.columns = columns
        self.names, self.variables, self.buttons, self.reasons, self.tips = [], [], [], {}, []
        self.enabled = True
        self.columnconfigure(0, weight=1); self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, height=app.px(height), width=app.px(150), highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self, command=self.canvas.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.content = ttk.Frame(self.canvas)
        self.window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        for column in range(columns): self.content.columnconfigure(column, weight=1, uniform="check-fields")
        self.content.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.apply_theme()

    def _wheel(self, event):
        self.canvas.yview_scroll(-int(event.delta/120), "units")
        return "break"

    def apply_theme(self):
        self.canvas.configure(bg=self.app.colors["canvas"])

    def set_fields(self, names, *, selected=(), reasons=None):
        names = list(names)
        # Busy/status refreshes must not destroy and rebuild unchanged field widgets.
        # Reusing them also preserves local scrolling and keyboard focus.
        if names == self.names and len(self.buttons) == len(names):
            for name, var in zip(names, self.variables):
                value = name in selected and name not in (reasons or {})
                if var.get() != value: var.set(value)
            self.set_reasons(reasons or {})
            return
        for tip in self.tips: tip.hide()
        self.tips = []
        for child in self.content.winfo_children(): child.destroy()
        self.names, self.variables, self.buttons = list(names), [], []
        self.reasons = reasons or {}
        for i, name in enumerate(self.names):
            var = tk.BooleanVar(value=name in selected and name not in self.reasons)
            button = ttk.Checkbutton(self.content, text=str(name), variable=var, command=self._changed,
                                     padding=(self.app.px(6), self.app.px(4)))
            button.grid(row=i//self.columns, column=i%self.columns, sticky="ew")
            button.bind("<MouseWheel>", self._wheel)
            self.variables.append(var); self.buttons.append(button)
            tip=Tooltip(button, self.reasons.get(name, f"勾选特征：{name}"), lambda: self.app.colors)
            button._dataomni_tip=tip
            self.tips.append(tip)
        self.set_reasons(self.reasons)

    def set_reasons(self, reasons):
        self.reasons = reasons
        for name, var, button, tip in zip(self.names, self.variables, self.buttons, self.tips):
            if name in reasons: var.set(False)
            button.configure(state="normal" if self.enabled and name not in reasons else "disabled")
            tip.text = reasons.get(name, f"勾选特征：{name}")

    def _changed(self):
        if self.command: self.command()

    def selected(self):
        return [self.names[i] for i in self.curselection()]

    # 保留旧面板调用的窄接口，旧测试/字段映射可渐进迁移，控件本身为真正 Checkbutton。
    def size(self): return len(self.names)
    def get(self, index): return self.names[int(index)]
    def curselection(self):
        return tuple(i for i, (name, var) in enumerate(zip(self.names, self.variables)) if var.get() and name not in self.reasons)
    def _range(self, start, end=None):
        return range(int(start), len(self.names) if end == "end" else int(end)+1 if end is not None else int(start)+1)
    def selection_set(self, start, end=None):
        for i in self._range(start, end):
            if i < len(self.names) and self.names[i] not in self.reasons: self.variables[i].set(True)
    def selection_clear(self, start=0, end="end"):
        for i in self._range(start, end):
            if i < len(self.names): self.variables[i].set(False)
    def select_all(self):
        self.selection_set(0, "end"); self._changed()
    def clear(self):
        self.selection_clear(); self._changed()
    def configure(self, cnf=None, **kwargs):
        state = kwargs.pop("state", None)
        if state is not None:
            self.enabled = state != "disabled"
            self.set_reasons(self.reasons)
        return super().configure(cnf, **kwargs) if cnf or kwargs else None


class FieldPicker(ttk.Frame):
    """单字段选择；下拉列表使用可禁用的单选项，弥补 Combobox 不支持逐项置灰。"""
    def __init__(self, parent, app, variable, *, optional=False, empty_label=None):
        super().__init__(parent)
        self.app, self.variable, self.optional = app, variable, optional
        self.empty_label = empty_label
        # 显示文案与字段实际值分离：空值仍是 ""，不会和真实同名字段混淆。
        self.display_var = tk.StringVar(value=variable.get() or empty_label or "")
        self._variable_trace = variable.trace_add("write", lambda *_: self.display_var.set(variable.get() or self.empty_label or ""))
        self.bind("<Destroy>", self._dispose_trace, add=True)
        self.values, self.reasons, self.enabled = [], {}, True
        self.popup = None
        self.columnconfigure(0, weight=1)
        self.button = ttk.Button(self, textvariable=self.display_var, command=self.open, style="Field.TButton")
        self.button.grid(row=0, column=0, sticky="ew")
        self.mark = ttk.Label(self, text="▾", style="Muted.TLabel")
        self.mark.grid(row=0, column=1)
        self.mark.bind("<Button-1>", lambda e: self.open())
        self.tip = app.add_tooltip(self.button, "展开字段列表；灰色字段不适合当前图表")

    def _dispose_trace(self, event):
        if event.widget is self:
            self.variable.trace_remove("write", self._variable_trace)

    def configure(self, cnf=None, **kwargs):
        if "values" in kwargs:
            values = list(kwargs.pop("values"))
            if values != self.values: self.close()
            self.values = values
        state = kwargs.pop("state", None)
        if state is not None:
            self.enabled = state != "disabled"
            self.button.configure(state="normal" if self.enabled else "disabled")
            if not self.enabled: self.close()
        return super().configure(cnf, **kwargs) if cnf or kwargs else None

    def __getitem__(self, key):
        if key == "values": return tuple(self.values)
        if key == "state": return "readonly" if self.enabled else "disabled"
        return super().__getitem__(key)

    def instate(self, states, callback=None, *args):
        match = all((not self.enabled if s == "disabled" else self.enabled if s == "!disabled" else True) for s in states)
        return callback(*args) if match and callback else match

    def set_reasons(self, reasons, *, choose=True):
        if reasons != self.reasons: self.close()
        self.reasons = reasons
        valid = [v for v in self.values if v not in reasons]
        if choose and (self.variable.get() not in valid):
            self.variable.set(valid[0] if valid else "")

    def open(self):
        if not self.enabled: return
        previous = getattr(self.app, "active_field_picker", None)
        if previous is not None and previous is not self: previous.close()
        self.app.active_field_picker = self
        self.close()
        self.popup = win = tk.Toplevel(self)
        win.title("选择字段（灰色项不可用）")
        win.transient(self.winfo_toplevel())
        win.configure(bg=self.app.colors["canvas"])
        win.geometry(f"{self.app.px(340)}x{self.app.px(330)}+{self.winfo_rootx()}+{self.winfo_rooty()+self.winfo_height()}")
        win.columnconfigure(0, weight=1); win.rowconfigure(0, weight=1)
        self.popup_list = CheckFieldList(win, self.app, height=250)
        self.popup_list.grid(row=0, column=0, sticky="nsew")
        self.popup_list.set_fields([])
        self.popup_buttons = []
        for i, name in enumerate(self.values):
            text = (str(name) if name != "" else self.empty_label or "不选择（按记录数 / 不分组）")
            reason = self.reasons.get(name)
            button = ttk.Radiobutton(self.popup_list.content, text=text, variable=self.variable, value=name,
                                     command=self.close, padding=self.app.px(7), state="disabled" if reason else "normal")
            button.grid(row=i, column=0, sticky="ew")
            button.bind("<MouseWheel>", self.popup_list._wheel)
            self.popup_buttons.append(button)
            self.popup_list.tips.append(Tooltip(button, reason or text, lambda: self.app.colors))
        ttk.Button(win, text="关闭", command=self.close).grid(row=1, column=0, sticky="ew")
        win.bind("<Escape>", lambda e: self.close())

    def close(self):
        if self.popup is not None:
            if self.popup.winfo_exists():
                for tip in self.popup_list.tips: tip.hide()
                self.popup.destroy()
            self.popup = None
