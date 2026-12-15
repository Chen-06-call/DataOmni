"""Theme-aware color selection. File/directory selection is owned by the OS."""
import tkinter as tk
from tkinter import ttk
from src.ui.themed_dialogs import window


class ColorPicker:
    def __init__(self,app,color=None,**options):
        self.app=app;self.result=(None,None)
        self.win,p=window(app,options.get('title','选择颜色'),520,330)
        self.value=tk.StringVar(value=color or '#0f62fe')
        ttk.Label(p,text='选择颜色',style='Section.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        self.preview=tk.Canvas(p,height=app.px(60),highlightthickness=1);self.preview.grid(row=1,column=0,columnspan=2,sticky='ew',pady=12)
        self.swatch=self.preview.create_rectangle(0,0,app.px(600),app.px(70),fill=self.value.get(),outline='')
        ttk.Label(p,text='十六进制颜色（#RRGGBB）').grid(row=2,column=0,sticky='w')
        ttk.Entry(p,textvariable=self.value).grid(row=2,column=1,sticky='ew')
        colors=ttk.Frame(p);colors.grid(row=3,column=0,columnspan=2,pady=12)
        for c in ('#0f62fe','#24a148','#da1e28','#ff832b','#8a3ffc','#009d9a','#ffffff','#161616'):
            button=tk.Button(colors,bg=c,activebackground=c,width=3,relief='flat',command=lambda v=c:self.value.set(v));button.pack(side='left',padx=3);button._color_swatch=True
        def update(*_):
            try:self.preview.itemconfigure(self.swatch,fill=self.value.get())
            except tk.TclError:pass
        self.value.trace_add('write',update)
        ttk.Button(p,text='取消',command=self.win.destroy).grid(row=4,column=0,sticky='w')
        self.confirm=ttk.Button(p,text='使用此颜色',command=lambda:app.guard(self.accept),style='Primary.TButton');self.confirm.grid(row=4,column=1,sticky='e')
        app._apply_native_theme(self.win)
    def accept(self):
        color=self.value.get().strip()
        from matplotlib.colors import to_hex,to_rgb
        try:rgb=to_rgb(color)
        except ValueError as exc:raise ValueError('颜色格式无效，请填写例如 #0f62fe。') from exc
        self.result=(tuple(int(round(v*255)) for v in rgb),to_hex(rgb));self.win.destroy()
    def run(self):self.win.grab_set();self.win.wait_window();return self.result
