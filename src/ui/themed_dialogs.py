"""Theme-aware confirmations, notifications and prompts. Native file pickers stay OS-owned."""
import tkinter as tk
from tkinter import ttk

_original={}
def app_for(parent):
    widget=parent or tk._default_root
    while widget is not None:
        if getattr(widget,'_dataomni_app',None) is not None:return widget._dataomni_app
        widget=getattr(widget,'master',None)
    return None

def install():
    from tkinter import messagebox
    for name in ('showinfo','showwarning','showerror','askyesno','askokcancel','askyesnocancel'):
        if name not in _original:_original[name]=getattr(messagebox,name)
        def method(title=None,message=None,_name=name,**kwargs):
            parent=kwargs.get('parent');root=parent.winfo_toplevel() if parent is not None else tk._default_root
            app=getattr(root,'_dataomni_app',None)
            if app is None and root is not None:
                master=getattr(root,'master',None)
                if master is not None:app=getattr(master.winfo_toplevel(),'_dataomni_app',None)
            if app is None:return _original[_name](title,message,**kwargs)
            return modal(app,title or '提示',message or '',_name,parent=parent)
        setattr(messagebox,name,method)
    from tkinter import filedialog,colorchooser
    for name in ('askopenfilename','askopenfilenames','asksaveasfilename','askdirectory'):
        key='file_'+name
        if key not in _original:_original[key]=getattr(filedialog,name)
        def choose(_name=name,**kwargs):
            app=app_for(kwargs.get('parent'))
            if app is None:return _original['file_'+_name](**kwargs)
            from src.ui.file_dialogs import native_file_dialog
            return native_file_dialog(app,_name,_original['file_'+_name],**kwargs)
        setattr(filedialog,name,choose)
    if 'askcolor' not in _original:_original['askcolor']=colorchooser.askcolor
    def askcolor(color=None,**kwargs):
        app=app_for(kwargs.get('parent'))
        if app is None:return _original['askcolor'](color,**kwargs)
        from src.ui.themed_files import ColorPicker
        return ColorPicker(app,color,**kwargs).run()
    colorchooser.askcolor=askcolor

def window(app,title,width=650,height=480):
    win=tk.Toplevel(app.root);win.title(title);win.transient(app.root)
    win.geometry(f'{app.px(width)}x{app.px(height)}+{app.root.winfo_rootx()+app.px(70)}+{app.root.winfo_rooty()+app.px(50)}')
    win.columnconfigure(0,weight=1);win.rowconfigure(0,weight=1)
    frame=ttk.Frame(win,padding=app.px(18));frame.grid(sticky='nsew');frame.columnconfigure(0,weight=1)
    app._apply_native_theme(win);return win,frame

def modal(app,title,message,kind='showinfo',parent=None):
    win,panel=window(app,title,560,260);win.geometry('')
    value=[None];ttk.Label(panel,text=title,style='Section.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Label(panel,text=str(message),wraplength=app.px(520),justify='left').grid(row=1,column=0,sticky='ew',pady=app.px(16))
    buttons=ttk.Frame(panel);buttons.grid(row=2,column=0,sticky='e')
    if kind=='showerror':
        def copy_details():
            win.clipboard_clear();win.clipboard_append(str(message)+'\n'+getattr(app,'last_error_details',''))
        ttk.Button(buttons,text='复制详情',command=copy_details).pack(side='left',padx=6)
    def finish(result):value[0]=result;win.destroy()
    if kind.startswith('ask'):
        ttk.Button(buttons,text='取消' if kind=='askokcancel' else '否',command=lambda:finish(False)).pack(side='left',padx=6)
        if kind=='askyesnocancel':ttk.Button(buttons,text='取消',command=lambda:finish(None)).pack(side='left',padx=6)
        ttk.Button(buttons,text='确定' if kind=='askokcancel' else '是',style='Primary.TButton',command=lambda:finish(True)).pack(side='left')
    else:ttk.Button(buttons,text='确定',command=lambda:finish('ok'),style='Primary.TButton').pack(side='left')
    win.protocol('WM_DELETE_WINDOW',lambda:finish(None if kind=='askyesnocancel' else False))
    win.bind('<Escape>',lambda _:finish(None if kind=='askyesnocancel' else False));app._apply_native_theme(win)
    win.grab_set();win.wait_window();return value[0]
