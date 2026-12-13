"""SQLite/MySQL 导入配置；后台操作连接即用即关，不持久化密码。"""
import tkinter as tk
from tkinter import ttk, filedialog
from src.core.db_connector import DatabaseConnector, DatabaseConnectionError
from src.core.optimization_support import build_operation_record


class DatabaseDialog:
    def __init__(self, app):
        self.app = app
        self.connector = None
        self.win = tk.Toplevel(app.root); self.win.title("连接数据库")
        self.win.transient(app.root); self.win.resizable(False, False)
        self.win.columnconfigure(0, weight=1); self.win.rowconfigure(0, weight=1)
        px = app.px
        panel = ttk.Frame(self.win, padding=px(24));panel.grid(row=0,column=0,sticky="nsew");panel.columnconfigure(0,weight=1)
        ttk.Label(panel,text="数据库直连导入",style="Title.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(panel,text="连接 → 选择表 → 载入分析；仅查询数据，不提供数据库修改操作。",style="Muted.TLabel",wraplength=px(570)).grid(row=1,column=0,sticky="w",pady=px(8))
        self.kind = tk.StringVar(value="SQLite")
        types = ttk.Frame(panel);types.grid(row=2,column=0,sticky="ew",pady=px(8))
        self.radios=[]
        for i,name in enumerate(("SQLite","MySQL")):
            radio=ttk.Radiobutton(types,text=name,value=name,variable=self.kind);radio.grid(row=0,column=i,padx=(0,px(24)))
            self.radios.append(radio)
        self.path=tk.StringVar()
        self.sqlite_frame=ttk.LabelFrame(panel,text="SQLite 本地文件",padding=px(12))
        self.sqlite_frame.grid(row=3,column=0,sticky="ew");self.sqlite_frame.columnconfigure(0,weight=1)
        self.path_entry=ttk.Entry(self.sqlite_frame,textvariable=self.path,state="readonly")
        self.path_entry.grid(row=0,column=0,sticky="ew")
        self.choose_button=ttk.Button(self.sqlite_frame,text="选择 .db 文件",command=self.choose_file,style="Secondary.TButton")
        self.choose_button.grid(row=0,column=1,padx=(px(8),0))
        self.mysql_frame=ttk.LabelFrame(panel,text="MySQL 连接参数",padding=px(12))
        self.mysql_frame.grid(row=4,column=0,sticky="ew");self.mysql_frame.columnconfigure(1,weight=1)
        self.variables={name:tk.StringVar(value=default) for name,default in
                        [("Host","127.0.0.1"),("Port","3306"),("User",""),("Password",""),("Database","")]}
        self.entries=[]
        for row,(name,variable) in enumerate(self.variables.items()):
            ttk.Label(self.mysql_frame,text=name).grid(row=row,column=0,sticky="w",padx=(0,px(14)),pady=px(3))
            entry=ttk.Entry(self.mysql_frame,textvariable=variable,show="●" if name=="Password" else "")
            entry.grid(row=row,column=1,sticky="ew",pady=px(3));self.entries.append(entry)
        self.connect_button=ttk.Button(panel,text="连接并获取表名",command=lambda:app.guard(self.connect),style="Primary.TButton")
        self.connect_button.grid(row=5,column=0,sticky="ew",pady=px(12))
        self.table=tk.StringVar()
        self.table_combo=ttk.Combobox(panel,textvariable=self.table,values=[],state="disabled")
        self.table_combo.grid(row=6,column=0,sticky="ew")
        self.message=tk.StringVar(value="请选择现有 SQLite 文件，或填写 MySQL 连接参数。")
        ttk.Label(panel,textvariable=self.message,style="Muted.TLabel",wraplength=px(570),justify="left").grid(row=7,column=0,sticky="ew",pady=px(10))
        self.replace_confirm=tk.BooleanVar(value=app.session.current is None)
        self.replace_check=ttk.Checkbutton(panel,text="将表数据作为新数据集载入，替换当前分析（请先导出需要的结果）",variable=self.replace_confirm,command=self.sync)
        self.replace_check.grid(row=8,column=0,sticky="w",pady=px(4))
        if app.session.current is None:self.replace_check.grid_remove()
        buttons=ttk.Frame(panel);buttons.grid(row=9,column=0,sticky="ew",pady=(px(10),0));buttons.columnconfigure(0,weight=1)
        self.cancel_button=ttk.Button(buttons,text="取消",command=self.close,style="Secondary.TButton")
        self.cancel_button.grid(row=0,column=1,padx=(0,px(8)))
        self.read_button=ttk.Button(buttons,text="读取选中表",command=lambda:app.guard(self.read),style="Primary.TButton")
        self.read_button.grid(row=0,column=2)
        self.kind.trace_add("write",self.changed)
        self.path.trace_add("write",self.changed)
        self.table.trace_add("write",lambda *_:self.sync())
        for variable in self.variables.values():variable.trace_add("write",self.changed)
        self.win.protocol("WM_DELETE_WINDOW",self.close)
        app._apply_native_theme(self.win)
        app.add_tooltip(self.read_button,"完整读取选中的非空表；失败保留当前数据，成功后可继续清洗、图表和建模")
        self.sync();self.win.grab_set()

    def changed(self,*_):
        if self.connector is not None:self.connector.clear_credentials()
        self.connector=None
        self.table_combo.configure(values=[]);self.table.set("")
        self.message.set("连接参数已变化，请重新连接并获取表名。")
        self.sync()

    def sync(self):
        if not self.win.winfo_exists():return
        busy=self.app.busy;mysql=self.kind.get()=="MySQL"
        self.mysql_frame.grid() if mysql else self.mysql_frame.grid_remove()
        self.sqlite_frame.grid_remove() if mysql else self.sqlite_frame.grid()
        self.win.geometry(f"{self.app.px(640)}x{self.app.px(700 if mysql else 460)}")
        for widget in self.entries+self.radios+[self.choose_button,self.connect_button,self.cancel_button,self.replace_check]:
            widget.configure(state="disabled" if busy else "normal")
        self.table_combo.configure(state="readonly" if not busy and self.connector is not None else "disabled")
        ready=self.connector is not None and bool(self.table.get()) and self.replace_confirm.get()
        self.read_button.configure(state="normal" if ready and not busy else "disabled")

    def choose_file(self):
        path=filedialog.askopenfilename(parent=self.win,title="选择 SQLite 数据库",filetypes=[("SQLite","*.db *.sqlite *.sqlite3")])
        if path:self.path.set(path)

    def connect(self):
        if self.app.busy:return
        if self.kind.get()=="SQLite":connector=DatabaseConnector("sqlite",path=self.path.get())
        else:
            values={key:variable.get() for key,variable in self.variables.items()}
            connector=DatabaseConnector("mysql",host=values["Host"],port=values["Port"],user=values["User"],
                                        password=values["Password"],database=values["Database"])
        if self.connector is not None:self.connector.clear_credentials()
        self.connector=None;self.table_combo.configure(values=[]);self.table.set("")
        self.message.set("正在连接并获取表名…")
        def work():
            try:return connector.list_tables()
            except Exception:
                connector.clear_credentials();raise
        def success(tables):
            self.connector=connector
            self.table_combo.configure(values=tables);self.table.set(tables[0] if tables else "")
            self.message.set(f"连接成功，发现 {len(tables)} 个表；请选择要读取的表。" if tables else "连接成功，但数据库中没有可读取的表。")
            self.sync()
            return f"数据库连接成功 · {len(tables)} 个表"
        def error(exc):
            self.message.set(str(exc));self.sync()
        self.app.run_job("连接数据库",work,success,on_error=error);self.sync()

    def read(self):
        if self.app.busy:return
        if self.connector is None or not self.table.get():raise DatabaseConnectionError("请先连接并选择数据表。")
        if not self.replace_confirm.get():raise DatabaseConnectionError("请先确认替换当前分析。")
        connector,table=self.connector,self.table.get()
        source=connector.source_label(table)
        def work():
            frame = connector.read_table(table)
            record={"数据库类型":connector.database_type,"数据表":table,"行数":len(frame),"列数":len(frame.columns)}
            return frame, build_operation_record("数据库导入",frame.columns,record,None,frame)
        def success(payload):
            frame, operation = payload
            summary=f"数据库导入成功：{len(frame):,} 行 × {len(frame.columns)} 列（{table}）"
            def loaded():
                self.app.session.history.append(summary)
                self.app.session.operation_records.append(operation)
                self.app.preview_tabs.select(self.app.preview_data_tab)
                self.close(force=True)
                return summary
            return self.app._loaded(frame,source,after_load=loaded)
        def error(exc):
            self.message.set(str(exc));self.sync()
        self.app.run_job("读取数据库表",work,success,on_error=error);self.sync()

    def close(self,force=False):
        if self.app.busy and not force:return
        if self.connector is not None:self.connector.clear_credentials()
        self.connector=None
        # 清空 Tk 字符串，同时避免触发已销毁控件的 trace 回调。
        for variable in [self.kind,self.path,self.table,*self.variables.values()]:
            for mode,callback in variable.trace_info():variable.trace_remove(mode,callback)
        self.variables["Password"].set("")
        if self.win.winfo_exists():self.win.destroy()
        if self.app.database_dialog is self:self.app.database_dialog=None
