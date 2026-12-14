"""Theme-aware local file and color dialogs, using the same ttk styles as the app."""
from pathlib import Path
import fnmatch,os,tkinter as tk
from tkinter import ttk
from src.ui.themed_dialogs import window,modal

class FilePicker:
    def __init__(self,app,kind,**options):
        self.app,self.kind,self.options=app,kind,options;self.result=() if kind=='askopenfilenames' else ''
        title=options.get('title') or ('保存文件' if kind=='asksaveasfilename' else '选择目录' if kind=='askdirectory' else '打开文件')
        self.win,p=window(app,title,850,590);p.rowconfigure(3,weight=1)
        self.directory=tk.StringVar(value=str(Path(options.get('initialdir') or getattr(app,'_last_file_directory',Path.home())).expanduser()))
        self.filename=tk.StringVar(value=options.get('initialfile',''));self.typevar=tk.StringVar();self.note=tk.StringVar()
        self.types=list(options.get('filetypes') or [('全部文件','*')]);self.typevar.set(self.types[0][0]);self.entries={}
        ttk.Label(p,text=title,style='Section.TLabel').grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,10))
        location=ttk.Entry(p,textvariable=self.directory);location.grid(row=1,column=0,sticky='ew');location.bind('<Return>',lambda _:app.guard(self.refresh))
        ttk.Button(p,text='转到',command=lambda:app.guard(self.refresh)).grid(row=1,column=1,padx=6)
        ttk.Button(p,text='上一级',command=lambda:app.guard(self.parent)).grid(row=1,column=2)
        favorites=ttk.Frame(p);favorites.grid(row=2,column=0,columnspan=3,sticky='w',pady=8)
        for label,path in [('用户目录',Path.home()),('桌面',Path.home()/'Desktop'),('文档',Path.home()/'Documents')]:
            ttk.Button(favorites,text=label,command=lambda target=path:self.go(target)).pack(side='left',padx=(0,6))
        holder=ttk.Frame(p);holder.grid(row=3,column=0,columnspan=3,sticky='nsew');holder.columnconfigure(0,weight=1);holder.rowconfigure(0,weight=1)
        self.tree=ttk.Treeview(holder,columns=('name','kind','size'),show='headings',selectmode='extended' if kind=='askopenfilenames' else 'browse')
        self.tree.grid(row=0,column=0,sticky='nsew')
        scroll=ttk.Scrollbar(holder,command=self.tree.yview);scroll.grid(row=0,column=1,sticky='ns');self.tree.configure(yscrollcommand=scroll.set)
        for col,text,width in [('name','名称',450),('kind','类型',100),('size','大小',110)]:self.tree.heading(col,text=text);self.tree.column(col,width=app.px(width),stretch=col=='name')
        self.tree.bind('<Double-1>',lambda _:app.guard(self.activate));self.tree.bind('<<TreeviewSelect>>',self.select)
        bottom=ttk.Frame(p);bottom.grid(row=4,column=0,columnspan=3,sticky='ew',pady=8);bottom.columnconfigure(1,weight=1)
        ttk.Label(bottom,text='文件名 / 目录').grid(row=0,column=0,padx=(0,8));self.name_entry=ttk.Entry(bottom,textvariable=self.filename);self.name_entry.grid(row=0,column=1,sticky='ew')
        self.name_entry.bind('<Return>',lambda _:app.guard(self.accept))
        self.type_combo=ttk.Combobox(bottom,textvariable=self.typevar,values=[t[0] for t in self.types],state='readonly',width=20)
        self.type_combo.grid(row=0,column=2,padx=8);self.type_combo.bind('<<ComboboxSelected>>',lambda _:app.guard(self.refresh))
        ttk.Label(p,textvariable=self.note,style='Muted.TLabel',wraplength=app.px(620)).grid(row=5,column=0,sticky='w')
        ttk.Button(p,text='取消',command=self.win.destroy).grid(row=5,column=1,padx=6)
        self.confirm=ttk.Button(p,text='保存' if kind=='asksaveasfilename' else '选择',command=lambda:app.guard(self.accept),style='Primary.TButton');self.confirm.grid(row=5,column=2)
        self.win.bind('<Escape>',lambda _:self.win.destroy());self.refresh();app._apply_native_theme(self.win)
    def go(self,path):self.directory.set(str(path));self.app.guard(self.refresh)
    def parent(self):self.go(Path(self.directory.get()).parent)
    def patterns(self):
        pattern=next((item[1] for item in self.types if item[0]==self.typevar.get()),'*')
        if isinstance(pattern,(tuple,list)):return list(pattern)
        return str(pattern).replace(';',' ').split()
    def refresh(self):
        path=Path(self.directory.get()).expanduser()
        if not path.is_dir():raise ValueError('这个目录不存在，请输入有效路径或选择上一级。')
        files=sorted(path.iterdir(),key=lambda item:(not item.is_dir(),item.name.casefold()))
        patterns=self.patterns();self.tree.delete(*self.tree.get_children());self.entries={}
        count=0
        for item in files:
            isdir=item.is_dir()
            if not isdir and (self.kind=='askdirectory' or not any(pattern in ('*','*.*') or fnmatch.fnmatch(item.name.lower(),pattern.lower()) for pattern in patterns)):continue
            key=str(count);self.entries[key]=item
            try:size='' if isdir else f'{item.stat().st_size/1024:,.1f} KB'
            except OSError:size=''
            self.tree.insert('','end',iid=key,values=(item.name,'文件夹' if isdir else item.suffix,size),tags=('even' if count%2==0 else 'odd',));count+=1
        self.directory.set(str(path.resolve()));self.note.set(f'{count} 项 · 双击文件夹进入；可直接输入完整路径。'+(' Ctrl / Shift 可多选。' if self.kind=='askopenfilenames' else ''))
        self.app._apply_native_theme(self.tree)
    def select(self,_=None):
        ids=self.tree.selection()
        if len(ids)==1 and not self.entries[ids[0]].is_dir():self.filename.set(self.entries[ids[0]].name)
    def activate(self):
        ids=self.tree.selection()
        if ids and self.entries[ids[0]].is_dir():self.go(self.entries[ids[0]])
        else:self.accept()
    def accept(self):
        base=Path(self.directory.get());typed=self.filename.get().strip();selected=[self.entries[i] for i in self.tree.selection()]
        if self.kind=='askdirectory':
            target=(Path(typed) if Path(typed).is_absolute() else base/typed) if typed else (selected[0] if selected else base)
            if not target.is_dir():raise ValueError('请选择一个现有目录。')
            self.result=str(target.resolve())
        elif self.kind=='askopenfilenames' and len(selected)>1:
            if any(not p.is_file() for p in selected):raise ValueError('请只选择文件；双击文件夹可以进入。')
            self.result=tuple(str(p.resolve()) for p in selected)
        else:
            target=Path(typed) if Path(typed).is_absolute() else base/typed
            if target.is_dir():self.go(target);return
            if not typed:raise ValueError('请填写文件名或从列表中选择文件。')
            if self.kind=='asksaveasfilename':
                if not target.suffix:
                    extension=next((p[1:] for p in self.patterns() if p.startswith('*.') and p!='*.*'),self.options.get('defaultextension',''))
                    target=target.with_suffix(extension if extension.startswith('.') else '.'+extension) if extension else target
                if not target.parent.is_dir():raise ValueError('保存目录不存在，请重新选择。')
                if target.exists() and not modal(self.app,'覆盖文件',f'文件已存在：{target.name}\n是否覆盖？','askyesno',parent=self.win):return
            elif not target.is_file():raise FileNotFoundError(str(target))
            self.result=(str(target.resolve()),) if self.kind=='askopenfilenames' else str(target.resolve())
        self.app._last_file_directory=str(base);self.win.destroy()
    def run(self):self.win.grab_set();self.win.wait_window();return self.result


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
