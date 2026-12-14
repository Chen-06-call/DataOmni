"""批量导入配置窗口；读取/合并在线程完成，成功后才切换数据会话。"""
import tkinter as tk
from tkinter import ttk
from src.core.file_converter import batch_import_and_merge
from src.core.optimization_support import build_operation_record


class BatchImportDialog:
    def __init__(self, app, inspection):
        self.app, self.inspection = app, inspection
        px = app.px
        self.win = tk.Toplevel(app.root)
        self.win.title("批量导入与合并")
        self.win.transient(app.root)
        self.win.geometry(f"{px(660)}x{px(625)}")
        self.win.resizable(False, False)
        self.win.columnconfigure(0, weight=1);self.win.rowconfigure(0, weight=1)
        panel = ttk.Frame(self.win, padding=px(24));panel.grid(row=0,column=0,sticky="nsew")
        panel.columnconfigure(0, weight=1)
        ttk.Label(panel,text="批量导入与合并",style="Title.TLabel").grid(row=0,column=0,sticky="w")
        self.message = tk.StringVar(value=f"已检查 {len(inspection['paths'])} 个文件；确认后重新读取并合并，Excel 使用首张工作表。")
        ttk.Label(panel,textvariable=self.message,style="Muted.TLabel",wraplength=px(590)).grid(row=1,column=0,sticky="ew",pady=px(8))
        self.files = tk.Text(panel,height=4,wrap="word",relief="flat",font=(app.font,-px(12)))
        self.files.grid(row=2,column=0,sticky="ew",pady=(0,px(10)))
        self.files.insert("1.0","\n".join(f"{i}. {f['name']} · {f['rows']:,} 行 × {f['columns']} 列" for i,f in enumerate(inspection['files'],1)))
        self.files.configure(state="disabled")
        self.mode = tk.StringVar(value="纵向追加（上下拼）")
        ttk.Label(panel,text="合并方式").grid(row=3,column=0,sticky="w")
        self.mode_combo=ttk.Combobox(panel,textvariable=self.mode,values=["纵向追加（上下拼）","横向连接（左右拼）"],state="readonly")
        self.mode_combo.grid(row=4,column=0,sticky="ew",pady=(px(4),px(10)))
        self.key_mode=tk.StringVar(value="使用共有列关联" if inspection['common_columns'] else "按索引（行位置）拼接")
        self.key=tk.StringVar(value=inspection['default_key'] or next(iter(inspection['common_columns']),""))
        self.how=tk.StringVar(value="outer")
        self.horizontal=ttk.LabelFrame(panel,text="横向连接设置",padding=px(12))
        self.horizontal.grid(row=5,column=0,sticky="ew");self.horizontal.columnconfigure(1,weight=1)
        self.key_mode_combo=ttk.Combobox(self.horizontal,textvariable=self.key_mode,values=["使用共有列关联","按索引（行位置）拼接"],state="readonly")
        self.key_mode_combo.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,px(8)))
        ttk.Label(self.horizontal,text="关联键 Key").grid(row=1,column=0,sticky="w",padx=(0,px(10)))
        self.key_combo=ttk.Combobox(self.horizontal,textvariable=self.key,values=inspection['common_columns'],state="readonly")
        self.key_combo.grid(row=1,column=1,sticky="ew")
        ttk.Label(self.horizontal,text="连接方式").grid(row=2,column=0,sticky="w",pady=px(8))
        self.how_combo=ttk.Combobox(self.horizontal,textvariable=self.how,values=["outer","inner","left","right"],state="readonly")
        self.how_combo.grid(row=2,column=1,sticky="ew",pady=px(8))
        self.hint=tk.StringVar()
        ttk.Label(panel,textvariable=self.hint,style="Muted.TLabel",wraplength=px(590),justify="left").grid(row=6,column=0,sticky="ew",pady=px(10))
        self.replace_confirm=tk.BooleanVar(value=app.session.current is None)
        self.replace_check=ttk.Checkbutton(panel,text="将结果作为新数据集载入，替换当前分析（请先导出需要保留的数据）",variable=self.replace_confirm,command=self.sync)
        self.replace_check.grid(row=7,column=0,sticky="w",pady=px(4))
        if app.session.current is None:self.replace_check.grid_remove()
        actions=ttk.Frame(panel);actions.grid(row=8,column=0,sticky="ew",pady=(px(12),0))
        actions.columnconfigure(0,weight=1)
        self.cancel_button=ttk.Button(actions,text="取消",command=self.close,style="Secondary.TButton")
        self.cancel_button.grid(row=0,column=1,padx=(0,px(8)))
        self.confirm_button=ttk.Button(actions,text="确认合并",command=lambda:app.guard(self.confirm),style="Primary.TButton")
        self.confirm_button.grid(row=0,column=2)
        self.widgets=[self.mode_combo,self.key_mode_combo,self.key_combo,self.how_combo]
        self.win.protocol("WM_DELETE_WINDOW",self.close)
        self.mode.trace_add("write",lambda *_:self.sync())
        self.key_mode.trace_add("write",lambda *_:self.sync())
        self.how.trace_add("write",lambda *_:self.sync())
        app._apply_native_theme(self.win)
        app.add_tooltip(self.key_combo,"仅列出全部文件共有字段；空键或两侧重复键会提示处理，不自动猜测匹配")
        self.sync();self.win.grab_set()

    def sync(self):
        if not self.win.winfo_exists():return
        busy=self.app.busy
        horizontal=self.mode.get()=="横向连接（左右拼）"
        self.horizontal.grid() if horizontal else self.horizontal.grid_remove()
        self.win.geometry(f"{self.app.px(660)}x{self.app.px(625 if horizontal else 480)}")
        key=horizontal and self.key_mode.get()=="使用共有列关联"
        self.mode_combo.configure(state="disabled" if busy else "readonly")
        self.key_mode_combo.configure(state="readonly" if horizontal and not busy else "disabled")
        self.key_combo.configure(state="readonly" if key and not busy and self.inspection['common_columns'] else "disabled")
        self.how_combo.configure(state="readonly" if horizontal and not busy else "disabled")
        self.cancel_button.configure(state="normal", text="取消任务" if busy else "取消", command=self.app.cancel_task if busy else self.close)
        self.replace_check.configure(state="disabled" if busy else "normal")
        self.confirm_button.configure(state="normal" if not busy and self.replace_confirm.get() else "disabled")
        if not horizontal:
            self.hint.set("纵向按字段名对齐，保留全部行与字段；表头不一致时自动补空值。不会去重。")
        elif key:
            self.hint.set("按 Key 匹配；非键同名列保留并加文件编号后缀。"+("默认 outer 外连接保留全部键。" if self.how.get()=="outer" else "注意：inner/left/right 可能不保留全部记录。")+
                          ("\n当前没有共有列；请选择按索引（行位置）拼接。" if not self.inspection['common_columns'] else ""))
        else:
            self.hint.set("按各文件第 1 行、第 2 行…拼接，不代表同一业务对象；默认 outer 保留最长表的全部行。"+
                          ("\n注意：inner/left/right 可能不保留全部行。" if self.how.get()!="outer" else ""))

    def confirm(self):
        if self.app.busy:return
        if not self.replace_confirm.get():raise ValueError("请先确认替换当前分析，或取消并导出当前数据。")
        merge_type="concat" if self.mode.get()=="纵向追加（上下拼）" else "merge"
        use_index=merge_type=="merge" and self.key_mode.get()=="按索引（行位置）拼接"
        on=self.key.get() if merge_type=="merge" and not use_index else None
        if merge_type=="merge" and not use_index and not on:
            raise ValueError("找不到共有关联键；请选择按索引（行位置）拼接。")
        how=self.how.get() if merge_type=="merge" else "outer"
        def success(payload):
            frame, operation = payload
            report=frame.attrs["batch_import_report"]
            def loaded():
                self.app.session.history.append(report['summary']+"\n"+"；".join(report['warnings']))
                self.app.session.operation_records.append(operation)
                self.app.preview_tabs.select(self.app.preview_data_tab)
                self.close(force=True)
                return report['summary']+("；"+"；".join(report['warnings']) if report['warnings'] else "")
            return self.app._loaded(frame,f"批量合并 {report['file_count']} 个文件",after_load=loaded)
        def work():
            frame = batch_import_and_merge(self.inspection["paths"],merge_type,how,on=on,use_index=use_index)
            report = frame.attrs["batch_import_report"]
            operation = build_operation_record("批量导入与合并",frame.columns,report,None,frame)
            return frame, operation
        def failure(exc):
            self.message.set("合并失败，当前数据保留："+str(exc));self.sync()
        self.app.run_job("批量导入与合并",work,success,on_error=failure)
        self.sync()

    def close(self,force=False):
        if self.app.busy and not force:return
        if self.win.winfo_exists():self.win.destroy()
        if self.app.batch_dialog is self:self.app.batch_dialog=None
