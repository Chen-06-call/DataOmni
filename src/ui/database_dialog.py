"""SQLite/MySQL 导入配置；后台操作连接即用即关，不持久化密码。"""
import tkinter as tk
from tkinter import ttk, filedialog
from src.core.db_connector import DatabaseConnector, DatabaseConnectionError
from src.core.optimization_support import build_operation_record


def list_mysql_databases(*, host, port, user, password):
    """UI metadata adapter; reuse core timeouts, credential handling and safe errors."""
    connector = DatabaseConnector('mysql', host=host, port=port, user=user,
                                  password=password, database='information_schema')
    try:
        from sqlalchemy import text
        with connector._connection() as connection:
            return sorted({str(row[0]) for row in connection.execute(text('SHOW DATABASES'))
                           if row[0] is not None and str(row[0]).strip()})
    finally:
        connector.clear_credentials()


class DatabaseDialog:
    def __init__(self, app):
        self.app = app
        self.connector = None
        self._revision = 0
        self._job_ticket = None
        self._pending_connector = None
        self.database_names = []
        self.win = tk.Toplevel(app.root); self.win.title("连接数据库")
        self.win.transient(app.root); self.win.resizable(False, False)
        self.win.columnconfigure(0, weight=1); self.win.rowconfigure(0, weight=1)
        px = app.px
        holder = ttk.Frame(self.win);holder.grid(row=0,column=0,sticky='nsew')
        panel = app._scroll_page(holder);panel.configure(padding=px(24));panel.columnconfigure(0,weight=1)
        ttk.Label(panel,text="数据库直连导入",style="Title.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(panel,text="连接服务 → 选择数据库 → 获取数据表 → 载入分析；仅查询，不修改数据库。",style="Muted.TLabel",wraplength=px(550)).grid(row=1,column=0,sticky="w",pady=px(8))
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
        self.mysql_frame=ttk.LabelFrame(panel,text="MySQL · 分两步连接",padding=px(12))
        self.mysql_frame.grid(row=4,column=0,sticky="ew");self.mysql_frame.columnconfigure(1,weight=1)
        self.variables={name:tk.StringVar(value=default) for name,default in
                        [("Host","127.0.0.1"),("Port","3306"),("User",""),("Password",""),("Database","")]}
        self.entries=[]
        for index,(name,variable) in enumerate(self.variables.items()):
            row = {'Host':0,'Port':0,'User':1,'Password':2,'Database':4}[name]
            col = 2 if name=='Port' else 0
            ttk.Label(self.mysql_frame,text=name).grid(row=row,column=col,sticky="w",padx=(px(12) if col else 0,px(10)),pady=px(3))
            if name=='Database':
                entry=self.database_combo=ttk.Combobox(self.mysql_frame,textvariable=variable,state='normal',values=[])
            else:
                entry=ttk.Entry(self.mysql_frame,textvariable=variable,show="●" if name=="Password" else "",width=7 if name=='Port' else 24)
            entry.grid(row=row,column=col+1,columnspan=1 if name in ('Host','Port') else 3,sticky="ew",pady=px(3));self.entries.append(entry)
        self.server_button=ttk.Button(self.mysql_frame,text="1  连接数据库 / 获取数据库列表",command=lambda:app.guard(self.discover_databases),style='Primary.TButton')
        self.server_button.grid(row=3,column=0,columnspan=4,sticky='ew',pady=(px(10),px(8)))
        self.connect_button=ttk.Button(panel,text="连接并获取表名",command=lambda:app.guard(self.connect),style="Primary.TButton")
        self.connect_button.grid(row=5,column=0,sticky="ew",pady=px(12))
        self.table=tk.StringVar()
        self.table_combo=ttk.Combobox(panel,textvariable=self.table,values=[],state="disabled")
        self.table_combo.grid(row=6,column=0,sticky="ew")
        self.message=tk.StringVar(value="请选择现有 SQLite 文件，或填写 MySQL 连接参数。")
        ttk.Label(panel,textvariable=self.message,style="Muted.TLabel",wraplength=px(570),justify="left").grid(row=7,column=0,sticky="ew",pady=px(10))
        self.progress=ttk.Progressbar(panel,mode='indeterminate')
        self.progress.grid(row=8,column=0,sticky='ew');self.progress.grid_remove()
        self.replace_confirm=tk.BooleanVar(value=app.session.current is None)
        self.replace_check=ttk.Checkbutton(panel,text="将表数据作为新数据集载入，替换当前分析（请先导出需要的结果）",variable=self.replace_confirm,command=self.sync)
        self.replace_check.grid(row=9,column=0,sticky="w",pady=px(4))
        if app.session.current is None:self.replace_check.grid_remove()
        buttons=ttk.Frame(self.win,padding=(px(24),px(12)),style='Status.TFrame');buttons.grid(row=1,column=0,sticky="ew");buttons.columnconfigure(0,weight=1)
        self.cancel_button=ttk.Button(buttons,text="取消",command=self.close,style="Secondary.TButton")
        self.cancel_button.grid(row=0,column=1,padx=(0,px(8)))
        self.read_button=ttk.Button(buttons,text="读取选中表",command=lambda:app.guard(self.read),style="Primary.TButton")
        self.read_button.grid(row=0,column=2)
        self.kind.trace_add("write",self.changed)
        self.path.trace_add("write",self.changed)
        self.table.trace_add("write",lambda *_:self.sync())
        for name,variable in self.variables.items():
            variable.trace_add("write",self.database_changed if name=='Database' else self.changed)
        self.win.protocol("WM_DELETE_WINDOW",self.close)
        app._apply_native_theme(self.win)
        app.add_tooltip(self.read_button,"完整读取选中的非空表；失败保留当前数据，成功后可继续清洗、图表和建模")
        app.add_tooltip(self.server_button,'使用当前账号获取可见数据库；密码仅在本次对话中使用，不会保存')
        app.add_tooltip(self.database_combo,'可下拉选择数据库，也可手动填写已知库名；改选后需重新获取表名')
        app.add_tooltip(self.connect_button,'SQLite：获取文件中的表；MySQL：选择或填写 Database 后获取表名')
        self.sync();self.win.grab_set()

    def changed(self,*_):
        self.database_names=[];self.database_combo.configure(values=[])
        self._invalidate_tables()
        self.message.set('连接参数已变化，请重新获取数据库列表或填写已知 Database。' if self.kind.get()=='MySQL' else '请选择 SQLite 文件，再点击「获取数据表」。')
        self.sync()

    def database_changed(self,*_):
        self._invalidate_tables()
        self.message.set('已选择 Database，请点击「读取数据 / 获取数据表」。' if self.variables['Database'].get().strip() else '请先连接数据库并选择 Database。')
        self.sync()

    def _invalidate_tables(self):
        self._revision += 1
        if self.connector is not None:self.connector.clear_credentials()
        self.connector=None
        self.table_combo.configure(values=[]);self.table.set("")

    def discover_databases(self):
        if self.app.busy:return
        values={key:self.variables[key].get() for key in ('Host','Port','User','Password')}
        # Validate on the Tk thread; no connection is made by this constructor.
        check=DatabaseConnector('mysql',host=values['Host'],port=values['Port'],user=values['User'],password=values['Password'],database='information_schema')
        check.clear_credentials()
        self._invalidate_tables();self.database_names=[];self.database_combo.configure(values=[])
        revision=self._revision
        self.message.set('正在连接 MySQL 服务并获取数据库列表…可取消，当前工作区保留。')
        def work():
            return list_mysql_databases(host=values['Host'],port=values['Port'],user=values['User'],password=values['Password'])
        def success(names):
            if not self.win.winfo_exists() or revision!=self._revision:return
            self.database_names=list(names);self.database_combo.configure(values=names)
            current=self.variables['Database'].get().strip()
            # Preserve a manually entered name; some accounts cannot enumerate every database.
            if not current and names:self.variables['Database'].set(names[0])
            self.message.set(f'连接成功，发现 {len(names)} 个可见数据库；请选择 Database，再获取数据表。' if names else '连接成功，但没有可见数据库。请手动填写已知库名，或向管理员申请访问权限。')
            self.sync()
            return f'MySQL 连接成功 · {len(names)} 个数据库'
        self.app.run_job('获取 MySQL 数据库列表',work,success,on_error=self._job_error)
        self._job_ticket=self.app._active_job;self.sync()

    def _job_error(self,exc):
        if self._pending_connector is not None:self._pending_connector.clear_credentials()
        self._pending_connector=None
        if self.win.winfo_exists():self.message.set(str(exc));self.sync()

    def sync(self):
        if not self.win.winfo_exists():return
        busy=self.app.busy;mysql=self.kind.get()=="MySQL"
        self.mysql_frame.grid() if mysql else self.mysql_frame.grid_remove()
        self.sqlite_frame.grid_remove() if mysql else self.sqlite_frame.grid()
        self.win.geometry(f"{self.app.px(640)}x{min(self.app.px(720 if mysql else 460),self.win.winfo_screenheight()-self.app.px(64))}")
        for widget in self.entries+self.radios+[self.choose_button,self.connect_button,self.server_button,self.replace_check]:
            widget.configure(state="disabled" if busy else "normal")
        self.cancel_button.configure(state='normal',text='取消操作' if busy else '取消')
        self.connect_button.configure(text='2  读取数据 / 获取数据表' if mysql else '获取 SQLite 数据表')
        self.table_combo.configure(state="readonly" if not busy and self.connector is not None else "disabled")
        ready=self.connector is not None and bool(self.table.get()) and self.replace_confirm.get()
        self.read_button.configure(state="normal" if ready and not busy else "disabled")
        self.server_button.configure(style='Primary.TButton' if not self.variables['Database'].get().strip() else 'Secondary.TButton')
        self.connect_button.configure(style='Secondary.TButton' if ready or (mysql and not self.variables['Database'].get().strip()) else 'Primary.TButton')
        if busy:self.progress.grid();self.progress.start(70)
        else:self.progress.stop();self.progress.grid_remove()

    def choose_file(self):
        path=filedialog.askopenfilename(parent=self.win,title="选择 SQLite 数据库",filetypes=[("SQLite","*.db *.sqlite *.sqlite3")])
        if path:self.path.set(path)

    def connect(self):
        if self.app.busy:return
        if self.kind.get()=="SQLite":connector=DatabaseConnector("sqlite",path=self.path.get())
        else:
            values={key:variable.get() for key,variable in self.variables.items()}
            if not values['Database'].strip():
                self.message.set('请先连接数据库并选择 Database。')
                raise DatabaseConnectionError(self.message.get())
            connector=DatabaseConnector("mysql",host=values["Host"],port=values["Port"],user=values["User"],
                                        password=values["Password"],database=values["Database"])
        self._invalidate_tables();revision=self._revision
        self._pending_connector=connector
        self.message.set("正在连接并获取表名…")
        def work():
            try:return connector.list_tables()
            except Exception:
                connector.clear_credentials();raise
            finally:
                if self.app.job_cancelled():connector.clear_credentials()
        def success(tables):
            if not self.win.winfo_exists() or revision!=self._revision:
                connector.clear_credentials();return
            self._pending_connector=None
            self.connector=connector
            self.table_combo.configure(values=tables);self.table.set(tables[0] if tables else "")
            self.message.set(f"连接成功，发现 {len(tables)} 个表；请选择要读取的表。" if tables else "连接成功，但数据库中没有可读取的表。")
            self.sync()
            return f"数据库连接成功 · {len(tables)} 个表"
        self.app.run_job("连接数据库",work,success,on_error=self._job_error)
        self._job_ticket=self.app._active_job;self.sync()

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
        self.app.run_job("读取数据库表",work,success,on_error=error)
        self._job_ticket=self.app._active_job;self.sync()

    def close(self,force=False):
        if self.app.busy and not force:
            if self.app._active_job is not self._job_ticket:return
            self.app.cancel_task()
        self._revision+=1
        self.progress.stop()
        if self._pending_connector is not None:self._pending_connector.clear_credentials()
        self._pending_connector=None
        if self.connector is not None:self.connector.clear_credentials()
        self.connector=None
        # 清空 Tk 字符串，同时避免触发已销毁控件的 trace 回调。
        for variable in [self.kind,self.path,self.table,*self.variables.values()]:
            for mode,callback in variable.trace_info():variable.trace_remove(mode,callback)
        self.variables["Password"].set("")
        if self.win.winfo_exists():self.win.destroy()
        if self.app.database_dialog is self:self.app.database_dialog=None
