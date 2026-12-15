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
from src.core.business_analysis import calculate_rfm, resample_time_series


class AdvancedAlgorithmsPanel:
    def __init__(self, app, parent):
        self.app=app;self.source=None;self.figure=None;self.canvas=None
        px=app.px
        parent.columnconfigure(0,weight=1);parent.rowconfigure(0,weight=1)
        self.pages=ttk.Notebook(parent);self.pages.grid(row=0,column=0,sticky='nsew')
        self.apriori_tab=ttk.Frame(self.pages,padding=px(12));self.anomaly_tab=ttk.Frame(self.pages,padding=px(12));self.stats_tab=ttk.Frame(self.pages,padding=px(12))
        self.rfm_tab=ttk.Frame(self.pages,padding=px(12));self.timeseries_tab=ttk.Frame(self.pages,padding=px(12))
        for page,title in ((self.apriori_tab,'关联规则 Apriori'),(self.anomaly_tab,'孤立森林'),(self.stats_tab,'统计检验'),(self.rfm_tab,'RFM 客户分层'),(self.timeseries_tab,'时间序列')):self.pages.add(page,text=title)
        self.parameter_pages={}
        self._build_apriori();self._build_anomaly();self._build_stats();self._build_rfm();self._build_timeseries()
        for page in (self.stats_tab,self.rfm_tab,self.timeseries_tab):page.rowconfigure(1,weight=1)
        self.pages.bind('<<NotebookTabChanged>>',lambda e:self.show_parameters(),add=True)
        self.sync()

    def _parameter_host(self,page):
        tab=ttk.Frame(self.app.left_notebook)
        self.app.left_notebook.add(tab,text=self.pages.tab(page,'text'))
        self.parameter_pages[str(page)]=tab
        page.columnconfigure(0,weight=1)
        page.rowconfigure(0,weight=1)
        return self.app._scroll_page(tab)

    def show_parameters(self):
        if self.app.tabs.select()!=str(self.app.advanced_tab):return
        page=self.pages.select()
        if page in self.parameter_pages:
            self.app.left_notebook.select(self.parameter_pages[page])
            if hasattr(self.app,'property_name'):self.app.property_name.set(self.pages.tab(page,'text')+' · 参数')

    def _compact_parameters(self,widget):
        # Flatten form rows only; result tables and their scrollbars remain untouched.
        children=widget.winfo_children()
        for child in children:
            if isinstance(child,ttk.Label):child.configure(wraplength=self.app.px(260))
            if isinstance(child,(ttk.Entry,ttk.Combobox,ttk.Spinbox)):child.configure(width=18)
            if isinstance(child,ttk.Frame) and not isinstance(child,CheckFieldList):self._compact_parameters(child)
        packed=[w for w in children if w.winfo_manager()=='pack']
        gridded=[w for w in children if w.winfo_manager()=='grid']
        if packed:
            for child in packed:child.pack_forget()
            for i,child in enumerate(packed):child.grid(row=i,column=0,sticky='ew',pady=self.app.px(4))
            widget.columnconfigure(0,weight=1)
        elif gridded and any(int(w.grid_info().get('column',0))>0 for w in gridded):
            ordered=sorted(gridded,key=lambda w:(int(w.grid_info()['row']),int(w.grid_info()['column'])))
            for col in range(widget.grid_size()[0]):widget.columnconfigure(col,weight=0,minsize=0,uniform='')
            for i,child in enumerate(ordered):child.grid(row=i,column=0,columnspan=1,sticky='ew',pady=self.app.px(3),padx=0)
            widget.columnconfigure(0,weight=1)

    def _tree(self,parent,columns,*,height=12):
        frame=ttk.Frame(parent);frame.columnconfigure(0,weight=1);frame.rowconfigure(0,weight=1)
        tree=self.app._tree(frame);tree.configure(columns=columns,show='headings',height=height)
        for col in columns:tree.heading(col,text=col);tree.column(col,width=self.app.px(115),stretch=True,anchor='w')
        tree.grid(row=0,column=0,sticky='nsew')
        return frame,tree

    def _build_apriori(self):
        result_page=self.apriori_tab;p=self._parameter_host(result_page);p.columnconfigure(0,weight=1);p.rowconfigure(2,weight=1)
        ttk.Label(p,text='选择商品字段。未指定交易编号时每行视为一笔交易；多值拆分数据应保留交易编号。',style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=0,column=0,sticky='w')
        self.item_fields=CheckFieldList(p,self.app,height=125,columns=1);self.item_fields.grid(row=1,column=0,sticky='ew',pady=(self.app.px(6),self.app.px(6)))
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
        holder,self.rule_tree=self._tree(result_page,['前件','后件','支持度','置信度','提升度'],height=9);holder.grid(row=0,column=0,sticky='nsew');self._compact_parameters(p)
        self.rule_table=None;self.rule_source=None

    def _build_anomaly(self):
        result_page=self.anomaly_tab;p=self._parameter_host(result_page);p.columnconfigure(0,weight=1);p.rowconfigure(4,weight=1)
        ttk.Label(p,text='勾选数值特征。缺失值在模型副本中以中位数填充，Is_Anomaly 列将作为一次可撤销操作写入当前数据。',style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=0,column=0,sticky='w')
        self.anomaly_fields=CheckFieldList(p,self.app,height=100,columns=1);self.anomaly_fields.grid(row=1,column=0,sticky='ew',pady=self.app.px(5))
        row=ttk.Frame(p);row.grid(row=2,column=0,sticky='w')
        ttk.Label(row,text='预期异常比例').pack(side='left')
        self.contamination_var=tk.StringVar(value='.10');self.contamination_entry=ttk.Entry(row,textvariable=self.contamination_var,width=9);self.contamination_entry.pack(side='left',padx=self.app.px(8))
        self.anomaly_button=ttk.Button(row,text='运行孤立森林',style='Primary.TButton',command=lambda:self.app.guard(self.detect));self.anomaly_button.pack(side='left')
        self.save_anomaly_button=ttk.Button(row,text='保存散点图',command=self.save_anomaly);self.save_anomaly_button.pack(side='left',padx=self.app.px(8))
        self.anomaly_message=tk.StringVar(value='蓝色为正常、红色为异常。超过 2 个特征时使用标准化特征的 PCA 前两维。')
        ttk.Label(p,textvariable=self.anomaly_message,style='Muted.TLabel',wraplength=self.app.px(760)).grid(row=3,column=0,sticky='w',pady=self.app.px(5))
        self.chart_frame=ttk.Frame(result_page);self.chart_frame.grid(row=0,column=0,sticky='nsew');self.chart_frame.columnconfigure(0,weight=1);self.chart_frame.rowconfigure(0,weight=1)
        self.anomaly_empty=ttk.Label(self.chart_frame,text='运行检测后显示异常分布',style='Muted.TLabel',anchor='center');self.anomaly_empty.grid(row=0,column=0,sticky='nsew');self._compact_parameters(p)
        self.anomaly_result=None;self.anomaly_source=None

    def _build_stats(self):
        result_page=self.stats_tab;p=self._parameter_host(result_page);p.columnconfigure(0,weight=1);p.rowconfigure(5,weight=1)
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
        holder,self.test_tree=self._tree(result_page,['检验','统计量','P值','显著性水平','有效样本','略过缺失行','结论','说明'],height=7);holder.grid(row=0,column=0,sticky='nsew')
        self.detail_frame,self.detail_tree=self._tree(result_page,['组别','样本数','均值'],height=6);self.detail_frame.grid(row=1,column=0,sticky='nsew',pady=(self.app.px(8),0));self._compact_parameters(p)

    def _build_rfm(self):
        result_page=self.rfm_tab;p=self._parameter_host(result_page);p.columnconfigure(0,weight=1);p.rowconfigure(5,weight=3);p.rowconfigure(6,weight=5)
        ttk.Label(p,text="按客户汇总最近消费、消费频次和消费金额，分数范围 1–5。交易金额可不选，此时只计算 R、F。",style="Muted.TLabel",wraplength=self.app.px(820)).grid(row=0,column=0,sticky="w")
        controls=ttk.Frame(p);controls.grid(row=1,column=0,sticky="ew",pady=self.app.px(7))
        specs=(("客户标识列","rfm_customer_var","rfm_customer_combo",[]),("交易日期列","rfm_date_var","rfm_date_combo",[]),("交易金额列（可选）","rfm_amount_var","rfm_amount_combo",[""]),("统计基准日期（可选）","rfm_reference_var","rfm_reference_entry",None))
        self.rfm_customer_var=tk.StringVar();self.rfm_date_var=tk.StringVar();self.rfm_amount_var=tk.StringVar();self.rfm_reference_var=tk.StringVar()
        for col,(label,varname,attr,values) in enumerate(specs):
            var=getattr(self,varname)
            box=ttk.Frame(controls);box.grid(row=0,column=col,sticky="ew",padx=(0,self.app.px(8)))
            ttk.Label(box,text=label).pack(anchor="w")
            if attr.endswith("_entry"):
                widget=ttk.Entry(box,textvariable=var,width=16)
            else:
                widget=ttk.Combobox(box,textvariable=var,values=values,state="readonly",width=20)
            widget.pack(fill="x",pady=(self.app.px(3),0));setattr(self,attr,widget)
        controls.columnconfigure((0,1,2,3),weight=1)
        buttons=ttk.Frame(p);buttons.grid(row=2,column=0,sticky="w",pady=(0,self.app.px(4)))
        self.rfm_button=ttk.Button(buttons,text="生成 RFM 分层",style="Primary.TButton",command=lambda:self.app.guard(self.run_rfm));self.rfm_button.pack(side="left")
        self.rfm_export_button=ttk.Button(buttons,text="导出客户明细",command=self.export_rfm);self.rfm_export_button.pack(side="left",padx=self.app.px(7))
        self.rfm_save_button=ttk.Button(buttons,text="保存分层图",command=self.save_rfm);self.rfm_save_button.pack(side="left")
        self.rfm_message=tk.StringVar(value="完成后显示客户分层汇总、明细和占比图。")
        ttk.Label(p,textvariable=self.rfm_message,style="Muted.TLabel",wraplength=self.app.px(820)).grid(row=3,column=0,sticky="w")
        self.rfm_tables=ttk.Notebook(result_page);self.rfm_tables.grid(row=0,column=0,sticky="nsew",pady=(self.app.px(5),self.app.px(5)))
        summary_page=ttk.Frame(self.rfm_tables);summary_page.columnconfigure(0,weight=1);summary_page.rowconfigure(0,weight=1)
        self.rfm_summary_holder,self.rfm_summary_tree=self._tree(summary_page,["客户分层","客户数","占比","平均R","平均F","平均M"],height=6);self.rfm_summary_holder.grid(row=0,column=0,sticky="nsew")
        detail_page=ttk.Frame(self.rfm_tables);detail_page.columnconfigure(0,weight=1);detail_page.rowconfigure(0,weight=1)
        self.rfm_detail_holder,self.rfm_detail_tree=self._tree(detail_page,["客户","R","F","M","R_score","F_score","M_score","RFM_score","客户分层"],height=7);self.rfm_detail_holder.grid(row=0,column=0,sticky="nsew")
        self.rfm_tables.add(summary_page,text="分层汇总");self.rfm_tables.add(detail_page,text="客户明细")
        self.rfm_chart_frame=ttk.Frame(result_page);self.rfm_chart_frame.grid(row=1,column=0,sticky="nsew");self.rfm_chart_frame.columnconfigure(0,weight=1);self.rfm_chart_frame.rowconfigure(0,weight=1)
        self.rfm_empty=ttk.Label(self.rfm_chart_frame,text="生成后显示客户分层占比图",style="Muted.TLabel",anchor="center");self.rfm_empty.grid(row=0,column=0,sticky="nsew")
        self._compact_parameters(p)
        self.rfm_result=None;self.rfm_source=None;self.rfm_canvas=None

    def _build_timeseries(self):
        result_page=self.timeseries_tab;p=self._parameter_host(result_page);p.columnconfigure(0,weight=1);p.rowconfigure(4,weight=2);p.rowconfigure(5,weight=5)
        ttk.Label(p,text="将日期字段按日、周、月、季度或年重采样，并按选定方式汇总。无效日期会跳过并计数。",style="Muted.TLabel",wraplength=self.app.px(820)).grid(row=0,column=0,sticky="w")
        controls=ttk.Frame(p);controls.grid(row=1,column=0,sticky="ew",pady=self.app.px(7))
        self.ts_date_var=tk.StringVar();self.ts_value_var=tk.StringVar();self.ts_frequency_var=tk.StringVar(value="月");self.ts_agg_var=tk.StringVar(value="求和");self.ts_ma_var=tk.StringVar(value="")
        specs=(("日期列",self.ts_date_var,"ts_date_combo",None),("数值列（可选）",self.ts_value_var,"ts_value_combo",[""]),("粒度",self.ts_frequency_var,"ts_frequency_combo",["日","周","月","季度","年"]),("聚合方式",self.ts_agg_var,"ts_agg_combo",["求和","均值","计数","最大值","最小值"]))
        for col,(label,var,attr,values) in enumerate(specs):
            box=ttk.Frame(controls);box.grid(row=0,column=col,sticky="ew",padx=(0,self.app.px(8)))
            ttk.Label(box,text=label).pack(anchor="w")
            combo=ttk.Combobox(box,textvariable=var,values=values or [],state="readonly",width=20);combo.pack(fill="x",pady=(self.app.px(3),0));setattr(self,attr,combo)
        controls.columnconfigure((0,1,2,3),weight=1)
        actions=ttk.Frame(p);actions.grid(row=2,column=0,sticky="w")
        ttk.Label(actions,text="移动平均窗口（可选）").pack(side="left")
        ttk.Entry(actions,textvariable=self.ts_ma_var,width=8).pack(side="left",padx=(self.app.px(6),self.app.px(12)))
        self.ts_button=ttk.Button(actions,text="生成趋势图",style="Primary.TButton",command=lambda:self.app.guard(self.run_timeseries));self.ts_button.pack(side="left")
        self.ts_export_button=ttk.Button(actions,text="导出汇总表",command=self.export_timeseries);self.ts_export_button.pack(side="left",padx=self.app.px(7))
        self.ts_save_button=ttk.Button(actions,text="保存趋势图",command=self.save_timeseries);self.ts_save_button.pack(side="left")
        self.ts_message=tk.StringVar(value="日期无效行会被跳过并在结果提示。")
        ttk.Label(p,textvariable=self.ts_message,style="Muted.TLabel",wraplength=self.app.px(820)).grid(row=3,column=0,sticky="w",pady=(self.app.px(3),self.app.px(5)))
        holder,self.ts_tree=self._tree(result_page,["日期","数值","移动平均"],height=6);holder.grid(row=0,column=0,sticky="nsew",pady=(0,self.app.px(6)))
        self.ts_chart_frame=ttk.Frame(result_page);self.ts_chart_frame.grid(row=1,column=0,sticky="nsew");self.ts_chart_frame.columnconfigure(0,weight=1);self.ts_chart_frame.rowconfigure(0,weight=1)
        self.ts_empty=ttk.Label(self.ts_chart_frame,text="生成后显示趋势图",style="Muted.TLabel",anchor="center");self.ts_empty.grid(row=0,column=0,sticky="nsew")
        self._compact_parameters(p)
        self.ts_result=None;self.ts_canvas=None;self.ts_source=None

    def _numeric(self,frame):return [c for c in frame if pd.api.types.is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c]) and not pd.api.types.is_complex_dtype(frame[c])]
    def _categorical(self,frame):return [c for c in frame if not (pd.api.types.is_numeric_dtype(frame[c]) and not pd.api.types.is_bool_dtype(frame[c]))]

    def sync(self):
        frame=self.app.session.current
        same=frame is not None and frame is self.source
        enabled=frame is not None and not self.app.busy
        if self.rfm_source is not None and frame is not self.rfm_source:
            self.rfm_result=None;self.rfm_source=None;self._clear_figure("rfm")
            self.app._fill_tree(self.rfm_summary_tree,pd.DataFrame(columns=["客户分层","客户数","占比","平均R","平均F","平均M"]))
            self.app._fill_tree(self.rfm_detail_tree,pd.DataFrame(columns=["客户","R","F","M","R_score","F_score","M_score","RFM_score","客户分层"]))
            self.rfm_message.set("数据已变化，请重新生成 RFM 分层。")
        if self.ts_source is not None and frame is not self.ts_source:
            self.ts_result=None;self.ts_source=None;self._clear_figure("ts")
            self.app._fill_tree(self.ts_tree,pd.DataFrame(columns=["日期","数值","移动平均"]))
            self.ts_message.set("数据已变化，请重新生成时间序列分析。")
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
        columns=list(frame.columns) if frame is not None else []
        numeric_for_ts=self._numeric(frame) if frame is not None else []
        self.rfm_customer_combo.configure(values=columns,state='readonly' if enabled else 'disabled')
        self.rfm_date_combo.configure(values=columns,state='readonly' if enabled else 'disabled')
        self.rfm_amount_combo.configure(values=['']+numeric_for_ts,state='readonly' if enabled else 'disabled')
        self.rfm_button.configure(state='normal' if enabled and columns else 'disabled')
        self.rfm_export_button.configure(state='normal' if self.rfm_result is not None and not self.app.busy else 'disabled')
        self.rfm_save_button.configure(state='normal' if self.rfm_result is not None and not self.app.busy else 'disabled')
        for var,combo in ((self.rfm_customer_var,self.rfm_customer_combo),(self.rfm_date_var,self.rfm_date_combo),(self.rfm_amount_var,self.rfm_amount_combo)):
            if var.get() not in combo['values']:var.set('')
        self.ts_date_combo.configure(values=columns,state='readonly' if enabled else 'disabled')
        self.ts_value_combo.configure(values=['']+numeric_for_ts,state='readonly' if enabled else 'disabled')
        self.ts_frequency_combo.configure(state='readonly' if enabled else 'disabled');self.ts_agg_combo.configure(state='readonly' if enabled else 'disabled')
        self.ts_button.configure(state='normal' if enabled and columns else 'disabled')
        self.ts_export_button.configure(state='normal' if self.ts_result is not None and not self.app.busy else 'disabled')
        self.ts_save_button.configure(state='normal' if self.ts_result is not None and not self.app.busy else 'disabled')
        if self.ts_date_var.get() not in self.ts_date_combo['values']:self.ts_date_var.set('')
        if self.ts_value_var.get() not in self.ts_value_combo['values']:self.ts_value_var.set('')
        if frame is None:self.source=None

    def _clear_figure(self,kind):
        canvas=getattr(self,kind+"_canvas",None)
        if canvas is not None:
            widget=canvas.get_tk_widget()
            if widget.winfo_exists():widget.destroy()
            setattr(self,kind+"_canvas",None)
        empty=getattr(self,kind+"_empty",None)
        if empty is not None and empty.winfo_exists():empty.grid()

    def _show_figure(self,kind,figure):
        frame=getattr(self,kind+"_chart_frame")
        self._clear_figure(kind)
        getattr(self,kind+"_empty").grid_remove()
        canvas=FigureCanvasTkAgg(figure,master=frame);canvas.get_tk_widget().grid(row=0,column=0,sticky="nsew")
        setattr(self,kind+"_canvas",canvas)
        self.app._theme_figure(figure);canvas.draw_idle()

    @staticmethod
    def _format_summary(frame):
        display=frame.copy()
        if "占比" in display:display["占比"]=display["占比"].map(lambda x:f"{x:.1%}")
        for column in display.columns:
            if column.startswith("平均"):display[column]=display[column].map(lambda x:f"{x:.2f}")
        return display

    def run_rfm(self):
        frame=self.app.session.current
        if frame is None:raise ValueError("请先导入数据。")
        customer,date,amount=self.rfm_customer_var.get(),self.rfm_date_var.get(),self.rfm_amount_var.get() or None
        reference=self.rfm_reference_var.get().strip() or None
        if not customer:raise ValueError("请选择客户标识列，例如 user_id 或 customer_id。")
        if not date:raise ValueError("请选择交易日期列。")
        def success(result):
            if self.app.session.current is not frame:return
            self.rfm_result=result;self.rfm_source=frame
            self.app._fill_tree(self.rfm_summary_tree,self._format_summary(result.summary))
            detail=result.detail.copy()
            detail=detail.rename(columns={customer:"客户"})
            detail=detail.rename(columns={"R_score":"R得分","F_score":"F得分","M_score":"M得分","RFM_score":"RFM总分","RF_score":"RF总分"})
            self.app._fill_tree(self.rfm_detail_tree,detail)
            self._show_figure("rfm",result.figure)
            amount_text="R、F、M" if result.used_amount else "R、F（未选择金额列）"
            self.rfm_message.set(f"基准日期 {result.reference_date:%Y-%m-%d} · {len(detail):,} 位客户 · 使用 {amount_text} 分层"+("；"+" ".join(result.notes) if result.notes else ""))
            self.app.status_var.set("RFM 客户分层完成，可导出客户明细或将结果加入报告。");self.sync()
        self.app.run_job("RFM 客户分层",lambda:calculate_rfm(frame,customer,date,amount,reference),success)

    def export_rfm(self):
        if self.rfm_result is None:raise ValueError("请先生成 RFM 分层。")
        path=filedialog.asksaveasfilename(parent=self.app.root,title="导出 RFM 客户明细",defaultextension=".xlsx",filetypes=[("Excel XLSX","*.xlsx"),("CSV","*.csv")])
        if path:
            data=self.rfm_result.detail.copy()
            self.app.run_job("导出 RFM 明细",lambda:export_data(data,path),lambda out:self.app.status_var.set("RFM 明细已导出："+str(out)))

    def save_rfm(self):
        if self.rfm_result is None:raise ValueError("请先生成 RFM 分层。")
        path=filedialog.asksaveasfilename(parent=self.app.root,title="保存 RFM 分层图",defaultextension=".png",filetypes=[("PNG","*.png"),("JPEG","*.jpg"),("SVG","*.svg")])
        if path:
            figure=deepcopy(self.rfm_result.figure);FigureCanvasAgg(figure)
            self.app.run_job("保存 RFM 分层图",lambda:save_chart(figure,path,dpi=300),lambda out:self.app.status_var.set("RFM 分层图已保存："+str(out)))

    def run_timeseries(self):
        frame=self.app.session.current
        if frame is None:raise ValueError("请先导入数据。")
        date,value=self.ts_date_var.get(),self.ts_value_var.get() or None
        frequency,aggregation=self.ts_frequency_var.get(),self.ts_agg_var.get()
        moving=self.ts_ma_var.get().strip()
        if moving and not moving.isdecimal():raise ValueError("移动平均窗口请输入整数，例如 7；留空则不叠加。")
        moving=int(moving) if moving else None
        if not date:raise ValueError("请选择日期列。")
        def success(result):
            if self.app.session.current is not frame:return
            self.ts_result=result;self.ts_source=frame
            display=result.table.copy()
            if "日期" in display:display["日期"]=pd.to_datetime(display["日期"]).dt.strftime("%Y-%m-%d")
            for column in ('数值','移动平均'):
                if column in display:display[column]=display[column].map(lambda value:f'{value:,.2f}' if pd.notna(value) else '—')
            self.app._fill_tree(self.ts_tree,display)
            self.ts_message.set(f"{result.frequency} · {result.aggregation} · {len(result.table):,} 个时间点"+("；"+" ".join(result.notes) if result.notes else ""))
            self._show_figure("ts",result.figure)
            self.app.status_var.set("时间序列趋势图已生成。");self.sync()
        self.app.run_job("时间序列重采样",lambda:resample_time_series(frame,date,value,frequency,aggregation,moving),success)

    def export_timeseries(self):
        if self.ts_result is None:raise ValueError("请先生成时间序列趋势。")
        path=filedialog.asksaveasfilename(parent=self.app.root,title="导出时间序列汇总",defaultextension=".xlsx",filetypes=[("Excel XLSX","*.xlsx"),("CSV","*.csv")])
        if path:
            data=self.ts_result.table.copy()
            self.app.run_job("导出时间序列汇总",lambda:export_data(data,path),lambda out:self.app.status_var.set("时间序列汇总已导出："+str(out)))

    def save_timeseries(self):
        if self.ts_result is None:raise ValueError("请先生成时间序列趋势。")
        path=filedialog.asksaveasfilename(parent=self.app.root,title="保存时间序列图",defaultextension=".png",filetypes=[("PNG","*.png"),("JPEG","*.jpg"),("SVG","*.svg")])
        if path:
            figure=deepcopy(self.ts_result.figure);FigureCanvasAgg(figure)
            self.app.run_job("保存时间序列图",lambda:save_chart(figure,path,dpi=300),lambda out:self.app.status_var.set("时间序列图已保存："+str(out)))

    def report_items(self):
        items=[]
        if self.rfm_result is not None and self.rfm_source is self.app.session.current:
            items.append({"title":"RFM 客户分层","summary":self.rfm_message.get(),"table":self.rfm_result.summary.copy(),"detail":self.rfm_result.detail.copy(),"figure":self.rfm_result.figure})
        if self.ts_result is not None and self.ts_source is self.app.session.current:
            items.append({"title":"时间序列重采样","summary":self.ts_message.get(),"table":self.ts_result.table.copy(),"figure":self.ts_result.figure})
        return items

    def _field_reasons(self):self.sync()

    def mine(self):
        frame=self.app.session.current
        if frame is None:raise ValueError('请先导入数据。')
        cols=self.item_fields.selected();transaction=self.transaction_var.get()
        if transaction=='(每行一笔交易)':transaction=None
        support=float(self.support_var.get());confidence=float(self.confidence_var.get());max_len=int(self.max_len_var.get())
        snapshot=frame.copy(deep=True)
        def success(table):
            self.rule_table=table;self.rule_source=self.app.session.current;display=table.copy()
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
            result,summary=payload;self.anomaly_result=result;self.anomaly_source=self.app.session.current;self.figure=result.figure;self.source=self.app.session.current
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
        self.stats_result=result.copy(deep=True)
        self.stats_result.attrs['detail']=detail.copy(deep=True)
        self.stats_source=self.app.session.current
        self.app.status_var.set(f"统计检验完成：P={float(row['P值']):.6g}；{row['结论']}")

    def report_advanced_items(self):
        """返回当前数据版本对应的高级算法结果快照，供 Word/Markdown 导出。"""
        items=[]
        if self.rule_table is not None and self.rule_source is self.app.session.current:
            table=self.rule_table.copy(deep=True)
            items.append({"title":"Apriori 关联规则挖掘",
                          "summary":self.rule_message.get(),"table":table})
        if self.anomaly_result is not None and self.anomaly_source is self.app.session.current:
            result=self.anomaly_result
            data=getattr(result,"data",None)
            table=(data[["Is_Anomaly"]].value_counts(dropna=False).rename_axis("异常标记").reset_index(name="数量")
                   if isinstance(data,pd.DataFrame) and "Is_Anomaly" in data else pd.DataFrame())
            items.append({"title":"孤立森林异常检测","summary":self.anomaly_message.get(),
                          "table":table,"figure":getattr(result,"figure",None)})
        if getattr(self,"stats_result",None) is not None and getattr(self,"stats_source",None) is self.app.session.current:
            result=self.stats_result.copy(deep=True)
            row=result.iloc[0] if not result.empty else {}
            summary=(f"{row.get('结论','统计检验已完成')}；{row.get('说明','')}" if len(result) else "统计检验已完成。")
            items.append({"title":"统计假设检验","summary":summary,"table":result})
        return items

    def dispose(self):
        if self.canvas is not None:
            try:self.canvas.get_tk_widget().destroy()
            except tk.TclError:pass
        self.canvas=None
        if self.ts_canvas is not None:
            try:self.ts_canvas.get_tk_widget().destroy()
            except tk.TclError:pass
        self.ts_canvas=None
        self._clear_figure('rfm')

    def apply_theme(self):
        for figure, canvas in ((self.figure,self.canvas),
                               (getattr(self.rfm_result,'figure',None),self.rfm_canvas),
                               (getattr(self.ts_result,'figure',None),self.ts_canvas)):
            if figure is not None:
                self.app._theme_figure(figure)
                if canvas is not None:canvas.draw_idle()
