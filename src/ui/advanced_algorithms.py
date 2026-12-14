"""高级数据科学工作台；计算在线程运行，表格/图表仅在 Tk 主线程呈现。"""
from copy import deepcopy
import tkinter as tk
from tkinter import ttk, filedialog
import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from src.ui.lazy_canvas import LazyFigureCanvasTkAgg as FigureCanvasTkAgg
from src.core.lazy_import import LazyModule
model_trainer=LazyModule('src.core.model_trainer')
from src.core.file_converter import export_data
from src.core.chart_generator import save_chart
from src.ui.field_selectors import CheckFieldList


class AdvancedAlgorithmsPanel:
    def __init__(self, app, parent):
        self.app=app;self.source=None;self.figure=None;self.canvas=None
        px=app.px
        parent.columnconfigure(0,weight=1);parent.rowconfigure(0,weight=1)
        self.pages=ttk.Notebook(parent);self.pages.grid(row=0,column=0,sticky='nsew')
        self.apriori_tab=ttk.Frame(self.pages,padding=px(12));self.anomaly_tab=ttk.Frame(self.pages,padding=px(12));self.stats_tab=ttk.Frame(self.pages,padding=px(12))
        for page,title in ((self.apriori_tab,'关联规则 Apriori'),(self.anomaly_tab,'孤立森林'),(self.stats_tab,'统计检验')):self.pages.add(page,text=title)
        self._build_apriori();self._build_anomaly();self._build_stats()
        self.sync()

    def _tree(self,parent,columns,*,height=12):
        frame=ttk.Frame(parent);frame.columnconfigure(0,weight=1);frame.rowconfigure(0,weight=1)
        tree=self.app._tree(frame);tree.configure(columns=columns,show='headings',height=height)
        for col in columns:tree.heading(col,text=col);tree.column(col,width=self.app.px(115),stretch=True,anchor='w')
        tree.grid(row=0,column=0,sticky='nsew')
        return frame,tree

    def _build_apriori(self):
        p=self.apriori_tab;p.columnconfigure(0,weight=1);p.rowconfigure(2,weight=1)
        ttk.Label(p,text='选择商品字段。未指定交易编号时每行视为一笔交易；多值拆分数据应保留交易编号。',style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=0,column=0,sticky='w')
        self.item_fields=CheckFieldList(p,self.app,height=125,columns=3);self.item_fields.grid(row=1,column=0,sticky='ew',pady=(self.app.px(6),self.app.px(6)))
        controls=ttk.Frame(p);controls.grid(row=2,column=0,sticky='new');controls.columnconfigure(1,weight=1)
        ttk.Label(controls,text='交易编号（可选）').grid(row=0,column=0,sticky='w',padx=(0,self.app.px(8)))
        self.transaction_var=tk.StringVar(value='')
        self.transaction_combo=ttk.Combobox(controls,textvariable=self.transaction_var,state='readonly',width=24);self.transaction_combo.grid(row=0,column=1,sticky='w')
        ttk.Label(controls,text='最小支持度').grid(row=1,column=0,sticky='w',pady=self.app.px(5))
        self.support_var=tk.StringVar(value='.10');self.support_entry=ttk.Entry(controls,textvariable=self.support_var,width=10);self.support_entry.grid(row=1,column=1,sticky='w')
        ttk.Label(controls,text='最小置信度').grid(row=2,column=0,sticky='w',pady=self.app.px(5))
        self.confidence_var=tk.StringVar(value='.50');self.confidence_entry=ttk.Entry(controls,textvariable=self.confidence_var,width=10);self.confidence_entry.grid(row=2,column=1,sticky='w')
        ttk.Label(controls,text='最大项集长度（2–5）').grid(row=3,column=0,sticky='w',pady=self.app.px(5))
        self.max_len_var=tk.StringVar(value='3');self.max_len_entry=ttk.Spinbox(controls,from_=2,to=5,textvariable=self.max_len_var,width=8);self.max_len_entry.grid(row=3,column=1,sticky='w')
        buttons=ttk.Frame(controls);buttons.grid(row=4,column=0,columnspan=2,sticky='w',pady=(self.app.px(8),self.app.px(5)))
        self.mine_button=ttk.Button(buttons,text='运行 Apriori',style='Primary.TButton',command=lambda:self.app.guard(self.mine));self.mine_button.pack(side='left')
        self.export_rules_button=ttk.Button(buttons,text='导出 CSV / Excel',command=self.export_rules);self.export_rules_button.pack(side='left',padx=self.app.px(8))
        self.rule_message=tk.StringVar(value='支持度是包含前后件交易的比例；提升度 >1 表示正向关联，不代表因果关系。')
        ttk.Label(controls,textvariable=self.rule_message,style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=5,column=0,columnspan=2,sticky='w')
        holder,self.rule_tree=self._tree(p,['前件','后件','支持度','置信度','提升度'],height=9);holder.grid(row=3,column=0,sticky='nsew',pady=(self.app.px(8),0));p.rowconfigure(3,weight=1)
        self.rule_table=None

    def _build_anomaly(self):
        p=self.anomaly_tab;p.columnconfigure(0,weight=1);p.rowconfigure(4,weight=1)
        ttk.Label(p,text='勾选数值特征。缺失值在模型副本中以中位数填充，Is_Anomaly 列将作为一次可撤销操作写入当前数据。',style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=0,column=0,sticky='w')
        self.anomaly_fields=CheckFieldList(p,self.app,height=100,columns=3);self.anomaly_fields.grid(row=1,column=0,sticky='ew',pady=self.app.px(5))
        row=ttk.Frame(p);row.grid(row=2,column=0,sticky='w')
        ttk.Label(row,text='预期异常比例').pack(side='left')
        self.contamination_var=tk.StringVar(value='.10');self.contamination_entry=ttk.Entry(row,textvariable=self.contamination_var,width=9);self.contamination_entry.pack(side='left',padx=self.app.px(8))
        self.anomaly_button=ttk.Button(row,text='运行孤立森林',style='Primary.TButton',command=lambda:self.app.guard(self.detect));self.anomaly_button.pack(side='left')
        self.save_anomaly_button=ttk.Button(row,text='保存散点图',command=self.save_anomaly);self.save_anomaly_button.pack(side='left',padx=self.app.px(8))
        self.anomaly_message=tk.StringVar(value='蓝色为正常、红色为异常。超过 2 个特征时使用标准化特征的 PCA 前两维。')
        ttk.Label(p,textvariable=self.anomaly_message,style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=3,column=0,sticky='w',pady=self.app.px(5))
        self.chart_frame=ttk.Frame(p);self.chart_frame.grid(row=4,column=0,sticky='nsew');self.chart_frame.columnconfigure(0,weight=1);self.chart_frame.rowconfigure(0,weight=1)
        self.anomaly_empty=ttk.Label(self.chart_frame,text='运行检测后显示异常分布',style='Muted.TLabel',anchor='center');self.anomaly_empty.grid(row=0,column=0,sticky='nsew')
        self.anomaly_result=None

    def _build_stats(self):
        p=self.stats_tab;p.columnconfigure(0,weight=1);p.rowconfigure(5,weight=1)
        ttk.Label(p,text='t 检验使用 Welch 独立样本（不配对）；卡方检验检查分类变量关联，不表示因果关系。',style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=0,column=0,sticky='w')
        controls=ttk.Frame(p);controls.grid(row=1,column=0,sticky='ew',pady=self.app.px(8));controls.columnconfigure(1,weight=1)
        ttk.Label(controls,text='检验方法').grid(row=0,column=0,sticky='w',padx=(0,self.app.px(8)))
        self.method_var=tk.StringVar(value='t检验');self.method_combo=ttk.Combobox(controls,textvariable=self.method_var,values=['t检验','卡方检验'],state='readonly',width=16);self.method_combo.grid(row=0,column=1,sticky='w');self.method_combo.bind('<<ComboboxSelected>>',lambda _:self._field_reasons())
        ttk.Label(controls,text='第一字段').grid(row=1,column=0,sticky='w',pady=self.app.px(5))
        self.first_var=tk.StringVar();self.first_combo=ttk.Combobox(controls,textvariable=self.first_var,state='readonly',width=30);self.first_combo.grid(row=1,column=1,sticky='w')
        ttk.Label(controls,text='第二字段').grid(row=2,column=0,sticky='w',pady=self.app.px(5))
        self.second_var=tk.StringVar();self.second_combo=ttk.Combobox(controls,textvariable=self.second_var,state='readonly',width=30);self.second_combo.grid(row=2,column=1,sticky='w')
        ttk.Label(controls,text='显著性水平 α').grid(row=3,column=0,sticky='w',pady=self.app.px(5))
        self.alpha_var=tk.StringVar(value='.05');self.alpha_entry=ttk.Entry(controls,textvariable=self.alpha_var,width=10);self.alpha_entry.grid(row=3,column=1,sticky='w')
        self.test_button=ttk.Button(controls,text='运行检验',style='Primary.TButton',command=lambda:self.app.guard(self.run_test));self.test_button.grid(row=4,column=1,sticky='w',pady=self.app.px(8))
        self.test_message=tk.StringVar(value='双侧检验；缺失行成对略过。结论只针对统计假设，不说明因果。')
        ttk.Label(p,textvariable=self.test_message,style='Section.TLabel',wraplength=self.app.px(760)).grid(row=2,column=0,sticky='ew',pady=(self.app.px(8),self.app.px(12)))
        holder,self.test_tree=self._tree(p,['检验','统计量','P值','显著性水平','有效样本','略过缺失行','结论','说明'],height=7);holder.grid(row=3,column=0,sticky='nsew');p.rowconfigure(3,weight=1)
        self.detail_frame,self.detail_tree=self._tree(p,['组别','样本数','均值'],height=6);self.detail_frame.grid(row=4,column=0,sticky='nsew',pady=(self.app.px(8),0));p.rowconfigure(4,weight=1)

    def _numeric(self,frame):return [c for c in frame if pd.api.types.is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c]) and not pd.api.types.is_complex_dtype(frame[c])]
    def _categorical(self,frame):return [c for c in frame if not (pd.api.types.is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c]))]

    def sync(self):
        frame=self.app.session.current
        same=frame is not None and frame is self.source
        enabled=frame is not None and not self.app.busy
        categories=self._categorical(frame) if frame is not None else []
        numeric=self._numeric(frame) if frame is not None else []
        self.item_fields.set_fields(categories,selected=[c for c in self.item_fields.selected() if c in categories]);self.item_fields.configure(state='normal' if enabled else 'disabled')
        transactions=['(每行一笔交易)']+list(frame.columns) if frame is not None else ['(每行一笔交易)']
        self.transaction_combo.configure(values=transactions,state='readonly' if enabled else 'disabled')
        if self.transaction_var.get() not in transactions:self.transaction_var.set(transactions[0])
        self.anomaly_fields.set_fields(numeric,selected=[c for c in self.anomaly_fields.selected() if c in numeric]);self.anomaly_fields.configure(state='normal' if enabled else 'disabled')
        self.method_combo.configure(state='readonly' if enabled else 'disabled')
        self.first_combo.configure(values=(numeric+categories) if self.method_var.get()=='t检验' else categories,state='readonly' if enabled else 'disabled')
        self.second_combo.configure(values=categories if self.method_var.get()=='t检验' else categories,state='readonly' if enabled else 'disabled')
        if self.first_var.get() not in self.first_combo['values']:self.first_var.set('')
        if self.second_var.get() not in self.second_combo['values']:self.second_var.set('')
        for widget in (self.support_entry,self.confidence_entry,self.max_len_entry,self.contamination_entry,self.alpha_entry):widget.configure(state='normal' if enabled else 'disabled')
        self.mine_button.configure(state='normal' if enabled and categories else 'disabled')
        self.anomaly_button.configure(state='normal' if enabled and numeric else 'disabled')
        self.test_button.configure(state='normal' if enabled and frame is not None else 'disabled')
        self.export_rules_button.configure(state='normal' if self.rule_table is not None and not self.app.busy else 'disabled')
        self.save_anomaly_button.configure(state='normal' if same and self.figure is not None and not self.app.busy else 'disabled')
        if frame is None:self.source=None

    def _field_reasons(self):self.sync()

    def mine(self):
        frame=self.app.session.current
        if frame is None:raise ValueError('请先导入数据。')
        cols=self.item_fields.selected();transaction=self.transaction_var.get()
        if transaction=='(每行一笔交易)':transaction=None
        support=float(self.support_var.get());confidence=float(self.confidence_var.get());max_len=int(self.max_len_var.get())
        snapshot=frame.copy(deep=True)
        def success(table):
            self.rule_table=table;display=table.copy()
            for col in ('支持度','置信度','提升度'):
                if col in display:display[col]=display[col].map(lambda x:f'{x:.4f}')
            self.app._fill_tree(self.rule_tree,display)
            count=table.attrs.get('transactions',0);empty=table.attrs.get('empty_transactions',0)
            self.rule_message.set(f'{count} 笔交易 · {len(table)} 条规则 · 支持度≥{support:g} · 置信度≥{confidence:g} · 空交易 {empty} 笔。规则为统计关联，不代表因果。')
            self.source=self.app.session.current;self.sync()
        self.app.run_job('Apriori 关联规则挖掘',lambda:model_trainer.mine_association_rules(snapshot,cols,support,confidence,transaction,max_len),success)

    def export_rules(self):
        if self.rule_table is None:raise ValueError('请先运行关联规则挖掘。')
        path=filedialog.asksaveasfilename(parent=self.app.root,title='导出关联规则',defaultextension='.csv',filetypes=[('CSV','*.csv'),('Excel XLSX','*.xlsx')])
        if path:
            table=self.rule_table.copy();self.app.run_job('导出关联规则',lambda:export_data(table,path),lambda output:self.app.status_var.set('关联规则已导出：'+str(output)))

    def detect(self):
        frame=self.app.session.current
        if frame is None:raise ValueError('请先导入数据。')
        columns=self.anomaly_fields.selected();contamination=float(self.contamination_var.get());snapshot=frame.copy(deep=True)
        def work():
            result=model_trainer.detect_isolation_forest(snapshot,columns,contamination)
            self.app.session.commit(result.data,f'孤立森林异常检测：{columns}',operation_type='异常检测',fields=columns,parameters={'算法':'IsolationForest','contamination':contamination,'标签列':'Is_Anomaly','标签含义':'1 异常，0 正常','PCA':len(columns)>2})
            # summary computation belongs to the same worker so large datasets do not
            # block Tk; refresh() consumes this prepared value on the UI thread.
            from src.ui.data_preview import prepare_summary
            return result,prepare_summary(self.app.session.current)
        def success(payload):
            result,summary=payload;self.anomaly_result=result;self.figure=result.figure;self.source=self.app.session.current
            self.app._prepared_summary=summary;self.app.refresh();self._present_anomaly(result)
            self.anomaly_message.set(f'异常 {int(result.data.Is_Anomaly.sum()):,}/{len(result.data):,} 行（{result.anomaly_ratio:.1%}）。{result.notes}')
            self.app.status_var.set(f'异常检测完成：异常占比 {result.anomaly_ratio:.1%}；已追加 Is_Anomaly，可撤销。')
        self.app.run_job('孤立森林异常检测',work,success)

    def _present_anomaly(self,result):
        if self.canvas is not None:self.canvas.get_tk_widget().destroy();self.canvas=None
        self.anomaly_empty.grid_remove()
        self.canvas=FigureCanvasTkAgg(result.figure,master=self.chart_frame);self.canvas.get_tk_widget().grid(row=0,column=0,sticky='nsew')
        self.canvas.draw_idle();self.app._theme_figure(result.figure);self.app._apply_native_theme(self.chart_frame)
        # Keep this canvas owned by the advanced panel.  The workbench chart
        # lifecycle expects a NavigationToolbar and must not be pointed at this
        # standalone canvas (which would make theme changes/cleanup fragile).
        self.app._sync_controls()

    def save_anomaly(self):
        if self.figure is None:raise ValueError('请先运行异常检测。')
        path=filedialog.asksaveasfilename(parent=self.app.root,title='保存异常检测图',defaultextension='.png',filetypes=[('PNG','*.png'),('JPEG','*.jpg'),('SVG','*.svg')])
        if path:
            figure=deepcopy(self.figure);FigureCanvasAgg(figure);self.app.run_job('保存异常检测图',lambda:save_chart(figure,path,dpi=300),lambda output:self.app.status_var.set('异常检测图已保存：'+str(output)))

    def run_test(self):
        frame=self.app.session.current
        if frame is None:raise ValueError('请先导入数据。')
        method=self.method_var.get();first=self.first_var.get();second=self.second_var.get();alpha=float(self.alpha_var.get());snapshot=frame.copy(deep=True)
        self.app.run_job('统计假设检验',lambda:model_trainer.hypothesis_test(snapshot,method,first,second,alpha),self.present_test)

    def present_test(self,result):
        row=result.iloc[0].copy();display=result.copy()
        for col in ('统计量','P值','显著性水平'):
            display[col]=display[col].map(lambda x:f'{x:.6g}')
        self.app._fill_tree(self.test_tree,display)
        detail=result.attrs.get('detail',pd.DataFrame())
        self.detail_tree.configure(columns=list(detail.columns) if len(detail.columns) else ['结果'])
        for col in self.detail_tree['columns']:self.detail_tree.heading(col,text=col);self.detail_tree.column(col,width=self.app.px(120),stretch=True)
        self.app._fill_tree(self.detail_tree,detail if not detail.empty else pd.DataFrame({'结果':['无额外明细']}))
        self.test_message.set(str(row['结论'])+' '+str(row['说明']))
        self.app.status_var.set(f"统计检验完成：P={float(row['P值']):.6g}；{row['结论']}")

    def dispose(self):
        if self.canvas is not None:
            try:self.canvas.get_tk_widget().destroy()
            except tk.TclError:pass
        self.canvas=None
