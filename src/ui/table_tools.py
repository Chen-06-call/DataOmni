"""Visual filter builder and pivot workspace using existing async/export paths."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from src.core.table_analysis import OPERATORS, AGGREGATIONS, create_pivot, pivot_export_frame, pivot_heatmap
from src.core.file_converter import export_data
from src.ui.data_preview import prepare_summary


class TableTools:
    def open_filter(self):
        app=self
        if app.session.current is None:raise ValueError('请先导入数据。')
        existing=getattr(app,'filter_window',None)
        if existing is not None and existing.winfo_exists():existing.lift();return
        win=app.filter_window=tk.Toplevel(app.root);win.title('条件过滤 / 子集抽取');win.transient(app.root)
        win.geometry(f'{app.px(780)}x{app.px(460)}')
        panel=ttk.Frame(win,padding=app.px(18));panel.grid(sticky='nsew');win.columnconfigure(0,weight=1);win.rowconfigure(0,weight=1)
        panel.columnconfigure(0,weight=1);panel.rowconfigure(2,weight=1)
        ttk.Label(panel,text='条件过滤 / 子集抽取',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(panel,text='条件作用于当前筛选的全量基表；生成分析子集。清空筛选会恢复筛选前全量数据（保留手动列名）。',wraplength=app.px(680),style='Muted.TLabel').grid(row=1,column=0,sticky='ew',pady=8)
        holder=ttk.Frame(panel);holder.grid(row=2,column=0,sticky='nsew');holder.columnconfigure(0,weight=1)
        canvas=tk.Canvas(holder,highlightthickness=0,height=app.px(200));canvas.grid(row=0,column=0,sticky='nsew');holder.rowconfigure(0,weight=1)
        scroll=ttk.Scrollbar(holder,command=canvas.yview);scroll.grid(row=0,column=1,sticky='ns');canvas.configure(yscrollcommand=scroll.set)
        content=ttk.Frame(canvas);ident=canvas.create_window((0,0),window=content,anchor='nw')
        content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(ident,width=e.width))
        rows=[]; app.filter_rows=rows
        base=app.session.filter_base if app.session.filter_base is not None else app.session.current
        columns=list(base)
        def add():
            row=ttk.Frame(content);row.grid(row=len(rows),column=0,sticky='ew',pady=4)
            col=tk.StringVar(value=str(columns[0]));op=tk.StringVar(value='>=');value=tk.StringVar();upper=tk.StringVar()
            for i,(var,values,width) in enumerate(((col,columns,19),(op,OPERATORS,12))):ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=width).grid(row=0,column=i,padx=3)
            first=ttk.Entry(row,textvariable=value,width=16);first.grid(row=0,column=2,padx=3)
            second=ttk.Entry(row,textvariable=upper,width=14);second.grid(row=0,column=3,padx=3)
            def sync(*_):
                first.configure(state='disabled' if op.get() in ('为空','非空') else 'normal')
                second.configure(state='normal' if op.get()=='between' else 'disabled')
            op.trace_add('write',sync);sync()
            record={'frame':row,'column':col,'operator':op,'value':value,'upper':upper};rows.append(record)
            def remove():
                rows.remove(record);row.destroy()
                for i,r in enumerate(rows):r['frame'].grid(row=i,column=0,sticky='ew',pady=4)
            ttk.Button(row,text='删除',command=remove,width=5).grid(row=0,column=4)
        bottom=ttk.Frame(panel);bottom.grid(row=3,column=0,sticky='ew',pady=10)
        ttk.Button(bottom,text='添加条件',command=add).grid(row=0,column=0)
        app.filter_combine=tk.StringVar(value='AND')
        ttk.Combobox(bottom,textvariable=app.filter_combine,values=['AND','OR'],width=7,state='readonly').grid(row=0,column=1,padx=10)
        ttk.Label(bottom,text='between：左框下界、右框上界，均包含').grid(row=0,column=2)
        def apply():
            if app.busy:return
            conditions=[{k:r[k].get() for k in ('column','operator','value','upper')} for r in rows]
            combine=app.filter_combine.get()
            def work():
                counts=app.session.apply_filter(conditions,combine)
                return counts,prepare_summary(app.session.current)
            def finish(result):
                counts,summary=result;app._prepared_summary=summary;app.refresh()
                if win.winfo_exists():win.destroy()
                return f'条件筛选：{counts[0]:,} → {counts[1]:,} 行；当前子集用于画图、建模和导出'
            app.run_job('条件筛选',work,finish)
        app.filter_apply_button=ttk.Button(panel,text='应用条件并进入分析子集',style='Primary.TButton',command=lambda:app.guard(apply));app.filter_apply_button.grid(row=4,column=0,sticky='e')
        add();app._apply_native_theme(win)

    def clear_filters(self):
        if self.session.filter_base is None:
            self.status_var.set('当前没有条件筛选。');return
        if not messagebox.askyesno('清空筛选','恢复筛选前的全量数据？筛选之后对子集的清洗操作也将由全量数据替换，可撤销。',parent=self.root):return
        def work():
            count=self.session.clear_filter();return count,prepare_summary(self.session.current)
        def finish(result):
            count,summary=result;self._prepared_summary=summary;self.refresh();return f'已清空筛选，恢复 {count:,} 行完整数据'
        self.run_job('清空筛选',work,finish)

    def open_pivot(self):
        if self.session.current is None:raise ValueError('请先导入数据。')
        if not hasattr(self,'pivot_panel'):
            self.pivot_tab=ttk.Frame(self.tabs);self.tabs.add(self.pivot_tab,text='数据透视')
            self.pivot_panel=PivotPanel(self,self.pivot_tab)
        self.pivot_panel.sync();self.tabs.select(self.pivot_tab)


class PivotPanel:
    def __init__(self,app,parent):
        self.app=app;self.table=None;self.source=None
        parent.columnconfigure(0,weight=1);parent.rowconfigure(2,weight=1)
        ttk.Label(parent,text='数据透视表 · 交叉汇总',style='Section.TLabel').grid(row=0,column=0,sticky='w',padx=12,pady=10)
        self.parameter_tab=ttk.Frame(app.left_notebook);app.left_notebook.add(self.parameter_tab,text='透视表参数')
        controls=app._scroll_page(self.parameter_tab)
        self.variables=[tk.StringVar() for _ in range(3)];self.aggregation=tk.StringVar(value='均值');self.combos=[]
        for i,(label,var) in enumerate(zip(['行维度','列维度','聚合指标'],self.variables)):
            group=ttk.Frame(controls);group.grid(row=i,column=0,sticky='ew',pady=app.px(6));controls.columnconfigure(0,weight=1)
            ttk.Label(group,text=label).grid(row=0,column=0,sticky='w')
            combo=ttk.Combobox(group,textvariable=var,width=16,state='readonly');combo.grid(row=1,column=0,sticky='ew');self.combos.append(combo)
        ttk.Combobox(controls,textvariable=self.aggregation,values=list(AGGREGATIONS),state='readonly',width=7).grid(row=3,column=0,sticky='ew',pady=app.px(8))
        buttons=ttk.Frame(controls);buttons.grid(row=4,column=0,sticky='ew',pady=10);buttons.columnconfigure(0,weight=1)
        self.generate_button=ttk.Button(buttons,text='生成透视表',command=lambda:app.guard(self.generate),style='Primary.TButton');self.generate_button.grid(row=0,column=0,sticky='ew')
        self.export_button=ttk.Button(buttons,text='导出 CSV / Excel',command=lambda:app.guard(self.export));self.export_button.grid(row=1,column=0,sticky='ew',pady=4)
        self.heat_button=ttk.Button(buttons,text='生成热力图',command=lambda:app.guard(self.heatmap));self.heat_button.grid(row=2,column=0,sticky='ew',pady=4)
        self.note=tk.StringVar(value='生成后可查看交叉统计、导出完整透视结果或绘制热力图。')
        ttk.Label(controls,textvariable=self.note,style='Muted.TLabel',wraplength=app.px(260)).grid(row=5,column=0,sticky='w')
        self.holder=ttk.Frame(parent);self.holder.grid(row=2,column=0,sticky='nsew');self.tree=app._tree(self.holder)
        self.sync()

    def sync(self):
        frame=self.app.session.current;enabled=frame is not None and not self.app.busy
        columns=list(frame) if frame is not None else []
        for i,(var,combo) in enumerate(zip(self.variables,self.combos)):
            combo.configure(values=columns,state='readonly' if enabled else 'disabled')
            if var.get() not in columns:var.set(str(columns[min(i,len(columns)-1)]) if columns else '')
        self.generate_button.configure(state='normal' if enabled else 'disabled')
        for button in (self.export_button,self.heat_button):button.configure(state='normal' if enabled and self.table is not None and self.source is frame else 'disabled')

    def generate(self):
        frame=self.app.session.current;values=[v.get() for v in self.variables];aggregation=self.aggregation.get()
        def finish(table):
            self.table=table;self.source=frame;self.app._fill_tree(self.tree,pivot_export_frame(table))
            self.note.set(f'{table.shape[0]:,} 行维度 × {table.shape[1]:,} 列维度；{values[2]} · {aggregation}。表格预览最多 1000 行，导出完整透视结果。')
            return '数据透视表已生成'
        self.app.run_job('生成数据透视表',lambda:create_pivot(frame,*values,aggregation),finish)

    def export(self):
        if self.table is None:raise ValueError('请先生成透视表。')
        path=filedialog.asksaveasfilename(parent=self.app.root,title='导出数据透视表',defaultextension='.xlsx',filetypes=[('Excel','*.xlsx'),('CSV','*.csv')])
        if path:
            table=pivot_export_frame(self.table);self.app.run_job('导出数据透视表',lambda:export_data(table,path),lambda p:'透视表已导出：'+str(p))

    def heatmap(self):
        if self.table is None:raise ValueError('请先生成透视表。')
        table=self.table.copy();self.app.run_job('生成透视热力图',lambda:pivot_heatmap(table),lambda f:self.app._present_chart(f,select_tab=True))
