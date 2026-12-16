"""Workflow templates, chart toolbox, sampling and local recovery UI."""
from pathlib import Path
from copy import deepcopy
import json,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from src.ui.themed_dialogs import window
from src.ui.ui_widgets import stack,inline
from src.core.workflow_templates import TemplateStore,replay_pipeline,validate_style,apply_figure_style
from src.core.user_workspace import UserWorkspace
from src.core.sampling import sample_data,export_split


class EngineeringTools:
    def _init_engineering(self):
        from src.ui.ui_theme import preference_path
        self.user_directory=preference_path().parent
        self.template_store=TemplateStore(self.user_directory);self.workspace=UserWorkspace(self.user_directory)
        self.style_name_var=tk.StringVar();self.chart_width_var=tk.StringVar(value='8');self.chart_height_var=tk.StringVar(value='4.8')
        self.report_template='标准版';self.report_sections={'overview','cleaning','charts','model','advanced','business','sentiment'}
        self.report_content_selection=None
        self._recovery_pending=False;self._recovery_timer=None;self._checkpoint_sequence=0
        self._checkpoint_queue=None;self._checkpoint_thread=None;self._closing_after_save=False
        self._checkpoint_retiring=False
        self._engineering_windows=[]

    def _build_engineering(self):
        clean=self.clean_page
        stack(ttk.Label(clean,text='模板与抽样',style='Section.TLabel'),pady=(12,4))
        self.pipeline_button=self._button(clean,'清洗流水线模板 · 保存 / 重放',lambda:self.guard(self.open_clean_templates),rule='data');stack(self.pipeline_button,pady=4)
        stack(self._button(clean,'数据脱敏',lambda:self.guard(self.open_mask),rule='data'),pady=4)
        self.sampling_button=self._button(clean,'抽样与训练/测试集导出',lambda:self.guard(self.open_sampling),rule='data');stack(self.sampling_button,pady=4)
        row=ttk.LabelFrame(self.viz_page,text='图表样式模板',padding=8);stack(row,pady=8)
        row.columnconfigure(0,weight=1)
        self.style_combo=ttk.Combobox(row,textvariable=self.style_name_var,values=self.template_store.names('styles'),state='readonly')
        self.style_combo.grid(row=0,column=0,sticky='ew');self.style_combo.bind('<<ComboboxSelected>>',lambda _:self.guard(self.apply_selected_style))
        ttk.Button(row,text='命名保存 / 覆盖 / 删除',command=lambda:self.guard(self.open_styles)).grid(row=1,column=0,sticky='ew',pady=4)
        ttk.Button(self.import_page,text='最近打开文件',command=lambda:self.guard(self.open_recent)).grid(row=self.import_page.grid_size()[1],column=0,sticky='ew',pady=8)
        self.toolbox_button=ttk.Button(self.multi_views.bar,text='图表工具箱 ▾',command=lambda:self.guard(self.open_chart_toolbox))
        self.toolbox_button.grid(row=0,column=4,padx=4)
        self.multi_views.delete_button.grid_remove();self.multi_views.clear_button.grid_remove()
        self.add_tooltip(self.toolbox_button,'高清导出、复制、加入报告、样式模板与视图管理；当前激活视图生效')
        for name in ('kind_var','x_var','y_var','size_var','hue_var','text_var','max_words_var','word_background_var','chart_title_var','chart_xlabel_var','chart_ylabel_var','chart_palette_var','color_var','custom_colors_var','chart_width_var','chart_height_var','chart_dpi_var','preview_range_var','preview_custom_var','alignment_var'):
            getattr(self,name).trace_add('write',lambda *_:self.schedule_checkpoint())

    def _new_engineering_window(self,title,width=700,height=520):
        win,panel=window(self,title,width,height);self._engineering_windows.append(win)
        def forget(event):
            if event.widget is win and win in self._engineering_windows:self._engineering_windows.remove(win)
        win.bind('<Destroy>',forget,add=True);return win,panel

    def current_style(self):
        return validate_style(dict(title=self.chart_title_var.get(),xlabel=self.chart_xlabel_var.get(),ylabel=self.chart_ylabel_var.get(),
            palette=self.current_palette(),color=self.color_var.get(),colors=self.current_chart_colors() or [],
            width=self.chart_width_var.get(),height=self.chart_height_var.get(),dpi=self.chart_dpi_var.get()))

    def apply_selected_style(self):
        value=self.template_store.get('styles',self.style_name_var.get());self.set_style(value)
        self.status_var.set('已套用样式模板：'+self.style_name_var.get()+'；下次单图或批量生成使用此样式。')

    def set_style(self,value):
        self._style_custom=True
        value=validate_style(value)
        for name,key in (('chart_title_var','title'),('chart_xlabel_var','xlabel'),('chart_ylabel_var','ylabel'),('chart_palette_var','palette'),('color_var','color'),('chart_width_var','width'),('chart_height_var','height'),('chart_dpi_var','dpi')):
            getattr(self,name).set(value[key])
        self.custom_colors_var.set(','.join(value['colors']))

    def open_styles(self):
        win,p=self._new_engineering_window('图表样式模板',660,520);self.style_window=win
        p.rowconfigure(6,weight=1)
        ttk.Label(p,text='保存配色与版式，下次一键套用',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(p,text='标题、坐标轴名称与颜色使用左侧当前设置。尺寸单位为英寸。',style='Muted.TLabel',wraplength=self.px(600)).grid(row=1,column=0,sticky='w',pady=8)
        form=ttk.Frame(p);form.grid(row=2,column=0,sticky='ew')
        for col,(label,var) in enumerate((('宽度',self.chart_width_var),('高度',self.chart_height_var),('DPI',self.chart_dpi_var))):
            ttk.Label(form,text=label).grid(row=0,column=col*2,padx=4);ttk.Entry(form,textvariable=var,width=8).grid(row=0,column=col*2+1,padx=4)
        name=tk.StringVar(value=self.style_name_var.get());self.style_edit_name=name
        ttk.Entry(p,textvariable=name).grid(row=3,column=0,sticky='ew',pady=8)
        listing=ttk.Combobox(p,values=self.template_store.names('styles'),state='readonly');listing.grid(row=4,column=0,sticky='ew')
        note=tk.StringVar(value='输入名称后保存；选择已有模板可套用或覆盖。')
        ttk.Label(p,textvariable=note,wraplength=self.px(590),style='Muted.TLabel').grid(row=6,column=0,sticky='nw',pady=12)
        def select(_=None):
            name.set(listing.get());self.style_name_var.set(listing.get());self.apply_selected_style();note.set(json.dumps(self.current_style(),ensure_ascii=False,indent=2))
        listing.bind('<<ComboboxSelected>>',lambda e:self.guard(select))
        def save():
            current=name.get().strip();exists=current in self.template_store.names('styles')
            if exists and not messagebox.askyesno('覆盖样式模板',f'覆盖「{current}」？',parent=win):return
            self.template_store.save('styles',current,self.current_style(),overwrite=exists)
            self.style_name_var.set(current);listing.configure(values=self.template_store.names('styles'));self.style_combo.configure(values=self.template_store.names('styles'));note.set('样式已保存：'+current)
        def delete():
            if not messagebox.askyesno('删除样式模板',f'删除「{name.get()}」？',parent=win):return
            self.template_store.delete('styles',name.get());listing.configure(values=self.template_store.names('styles'));self.style_combo.configure(values=self.template_store.names('styles'));self.style_name_var.set('');note.set('模板已删除，当前图不变。')
        actions=ttk.Frame(p);actions.grid(row=5,column=0,sticky='w',pady=8)
        self.style_save_button=ttk.Button(actions,text='保存 / 覆盖',command=lambda:self.guard(save),style='Primary.TButton');inline(self.style_save_button)
        ttk.Button(actions,text='删除',command=lambda:self.guard(delete)).grid(row=0,column=1,padx=8)
        self._apply_native_theme(win)

    def open_clean_templates(self):
        win,p=self._new_engineering_window('清洗流水线模板',750,580);self.pipeline_window=win;p.rowconfigure(3,weight=1)
        ttk.Label(p,text='清洗流水线 · 保存与重放',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(p,text='当前清洗步骤可保存为模板。重放全部成功才提交；一步撤销可恢复重放前数据。',style='Muted.TLabel',wraplength=self.px(680)).grid(row=1,column=0,sticky='w',pady=8)
        row=ttk.Frame(p);row.grid(row=2,column=0,sticky='ew');row.columnconfigure(0,weight=1)
        name=tk.StringVar();self.pipeline_name=name
        combo=ttk.Combobox(row,textvariable=name,values=self.template_store.names('cleaning'));combo.grid(row=0,column=0,sticky='ew')
        text=tk.Text(p,wrap='word',relief='flat',height=12,font=(self.font,-self.px(13)),padx=8,pady=8);text.grid(row=3,column=0,sticky='nsew',pady=8);self.pipeline_detail=text
        note=tk.StringVar();ttk.Label(p,textvariable=note,style='Muted.TLabel',wraplength=self.px(680)).grid(row=4,column=0,sticky='w')
        def display(steps):
            text.configure(state='normal');text.delete('1.0','end')
            text.insert('1.0','\n\n'.join(f"{i+1}. {s['operation']}\n字段：{s['fields']}\n参数：{s['parameters']}" for i,s in enumerate(steps)) or '尚未清洗。请先去重、填充缺失值或执行其他清洗步骤。')
            text.configure(state='disabled')
        display(self.session.pipeline_steps)
        def view(_=None):display(self.template_store.get('cleaning',name.get()))
        combo.bind('<<ComboboxSelected>>',lambda e:self.guard(view))
        def save():
            exists=name.get().strip() in self.template_store.names('cleaning')
            if exists and not messagebox.askyesno('覆盖清洗模板',f'覆盖「{name.get()}」？',parent=win):return
            self.template_store.save('cleaning',name.get(),self.session.pipeline_steps,overwrite=exists)
            combo.configure(values=self.template_store.names('cleaning'));note.set('已保存 '+name.get());display(self.session.pipeline_steps)
        def replay():
            steps=self.template_store.get('cleaning',name.get());label=name.get()
            from src.ui.data_preview import prepare_summary
            def work():
                replay_pipeline(self.session,steps,label,self.job_cancelled,self.job_progress)
                return prepare_summary(self.session.current)
            def finish(summary):self._prepared_summary=summary;self.refresh();note.set(f'已重放「{label}」全部 {len(steps)} 步；可撤销。');return note.get()
            self.run_job('重放清洗模板',work,finish)
        def delete():
            if not messagebox.askyesno('删除模板',f'删除「{name.get()}」？',parent=win):return
            self.template_store.delete('cleaning',name.get());combo.configure(values=self.template_store.names('cleaning'));note.set('已删除模板。')
        actions=ttk.Frame(p);actions.grid(row=5,column=0,sticky='ew',pady=8)
        self.pipeline_save_button=ttk.Button(actions,text='将当前步骤保存为模板',command=lambda:self.guard(save));inline(self.pipeline_save_button)
        self.pipeline_replay_button=ttk.Button(actions,text='一键重放',style='Primary.TButton',command=lambda:self.guard(replay));inline(self.pipeline_replay_button,padx=8)
        ttk.Button(actions,text='查看',command=lambda:self.guard(view)).grid(row=0,column=2,padx=4)
        ttk.Button(actions,text='删除',command=lambda:self.guard(delete)).grid(row=0,column=3,padx=4)
        self._apply_native_theme(win)

    def open_mask(self):
        frame=self.session.current
        if frame is None:raise ValueError('请先导入数据。')
        win,p=self._new_engineering_window('数据脱敏',510,290)
        col=tk.StringVar(value=str(frame.columns[0]));start=tk.StringVar(value='3');end=tk.StringVar(value='4')
        ttk.Label(p,text='选择需要脱敏的字段',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Combobox(p,textvariable=col,values=list(frame.columns),state='readonly').grid(row=1,column=0,sticky='ew',pady=8)
        row=ttk.Frame(p);row.grid(row=2,column=0)
        for i,(label,var) in enumerate((('保留前',start),('保留后',end))):ttk.Label(row,text=label).grid(row=0,column=2*i);ttk.Entry(row,textvariable=var,width=5).grid(row=0,column=2*i+1,padx=6)
        def go():
            column=col.get();a=int(start.get());b=int(end.get())
            from src.core.data_cleaner import mask_columns
            win.destroy();self._apply('数据脱敏：'+column,lambda f:mask_columns(f,[column],a,b),operation_type='数据脱敏',fields=[column],parameters={'保留前':a,'保留后':b})
        ttk.Button(p,text='确认脱敏',command=lambda:self.guard(go),style='Primary.TButton').grid(row=3,column=0,pady=12)
        self._apply_native_theme(win)

    def open_sampling(self):
        frame=self.session.current
        if frame is None:raise ValueError('请先导入数据，再抽样。')
        win,p=self._new_engineering_window('抽样与数据集导出',700,530);self.sampling_window=win
        ttk.Label(p,text='可复现抽样与训练/测试集',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        form=ttk.Frame(p);form.grid(row=1,column=0,sticky='ew',pady=12)
        mode=tk.StringVar(value='随机抽样');unit=tk.StringVar(value='比例 (%)');amount=tk.StringVar(value='20');seed=tk.StringVar(value='42');group=tk.StringVar()
        self.sample_variables=(mode,unit,amount,seed,group)
        for i,(label,var,values) in enumerate((('抽样方式',mode,['随机抽样','分层抽样']),('取样数量',unit,['比例 (%)','样本数']),('比例/样本数',amount,None),('随机种子',seed,None),('分层字段',group,['']+list(frame.columns)))):
            ttk.Label(form,text=label).grid(row=i,column=0,sticky='w',pady=6)
            widget=ttk.Combobox(form,textvariable=var,values=values,state='readonly') if values else ttk.Entry(form,textvariable=var)
            widget.grid(row=i,column=1,sticky='ew',padx=12)
        note=tk.StringVar(value=f'当前 {len(frame):,} 行。抽样可载入为当前子集（可撤销）或独立导出；不改变原文件。')
        ttk.Label(p,textvariable=note,wraplength=self.px(630),style='Muted.TLabel').grid(row=2,column=0,sticky='w',pady=12)
        def sample(load):
            params=dict(seed=int(seed.get()),stratify=group.get() if mode.get()=='分层抽样' else None)
            params.update({'fraction':float(amount.get())/100} if unit.get()=='比例 (%)' else {'count':int(amount.get())})
            target=None if load else filedialog.asksaveasfilename(parent=win,defaultextension='.csv',filetypes=[('CSV','*.csv'),('Excel','*.xlsx')])
            if not load and not target:return
            from src.ui.data_preview import prepare_summary
            from src.core.file_converter import export_data
            def work():
                result=sample_data(frame,**params)
                if load:self.session.commit(result,'抽样',operation_type='抽样',parameters=params);return result,prepare_summary(self.session.current)
                export_data(result,target)
                from src.core.workflow_templates import atomic_json
                atomic_json(Path(target).with_suffix(Path(target).suffix+'.sampling.json'),dict(result.attrs['sampling'],file=str(target)))
                return result,None
            def finish(pair):
                result,summary=pair
                if load:self._prepared_summary=summary;self.refresh()
                else:self.session.history.append(f'导出抽样：{target} · {len(result)}/{len(frame)} 行 · 种子 {params["seed"]}')
                note.set(f'抽样完成：{len(frame):,} → {len(result):,} 行；种子 {params["seed"]}'+('，已载入，可撤销。' if load else f'；已导出 {target}'))
                return note.get()
            self.run_job('抽样',work,finish)
        actions=ttk.Frame(p);actions.grid(row=3,column=0,sticky='w')
        self.sample_load_button=ttk.Button(actions,text='抽样并载入（可撤销）',command=lambda:self.guard(lambda:sample(True)));inline(self.sample_load_button)
        self.sample_export_button=ttk.Button(actions,text='独立导出抽样',command=lambda:self.guard(lambda:sample(False)));inline(self.sample_export_button,padx=8)
        self.split_export_button=ttk.Button(p,text='导出已训练模型的训练集 / 测试集',command=lambda:self.guard(lambda:self.export_model_split(win)))
        self.split_export_button.grid(row=4,column=0,sticky='w',pady=12)
        ttk.Label(p,text='训练/测试集使用真实训练时的切分；包含原始字段、目标值及缺失值。\n随训练集写出 .split.json，记录文件名、比例、随机种子和原始行位置。',style='Muted.TLabel',wraplength=self.px(620)).grid(row=5,column=0,sticky='w')
        self._apply_native_theme(win)

    def export_model_split(self,parent=None):
        result=self.model_panel.result
        if result is None or result.train_data is None:raise ValueError('请先完成单模型回归或分类训练，再导出训练/测试集。')
        paths=[]
        for role in ('train','test'):
            path=filedialog.asksaveasfilename(parent=parent or self.root,title='导出'+('训练集' if role=='train' else '测试集'),initialfile=f'DataOmni_{role}.csv',defaultextension='.csv',filetypes=[('CSV','*.csv'),('Excel','*.xlsx')])
            if not path:return
            paths.append(path)
        def finish(pair):
            _,metadata=pair;self.session.history.append(f'导出训练/测试集：{paths} · 测试比例 {metadata["test_size"]:.0%} · 种子 {metadata["random_seed"]}')
            return '训练集与测试集已导出，切分记录已保存到 '+paths[0]+'.split.json'
        self.run_job('导出训练/测试集',lambda:export_split(result,*paths),finish)

    def open_chart_toolbox(self):
        win,panel=self._new_engineering_window('图表工具箱',680,480);self.chart_toolbox=win
        ttk.Label(panel,text='当前视图 · 图表工具箱',style='Section.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,14))
        for col in (0,1):panel.columnconfigure(col,weight=1)
        entries=[0]
        active=self.figure is not None
        def command(label,action,enabled=True):
            index=entries[0];entries[0]+=1
            ttk.Button(panel,text=label,command=lambda:self.guard(action),state='normal' if enabled else 'disabled').grid(row=1+index//2,column=index%2,sticky='ew',padx=4,pady=7)
        command('高清导出 PNG / JPG / SVG',self.save_figure,active)
        command('复制当前图到剪贴板',self.copy_chart,active)
        command('生成报告（含当前图）',self.export_report,self.session.current is not None)
        command('固定当前缓存图到报告',lambda:(self.multi_views.include.set(True),self.multi_views.pin_report(),self.status_var.set('当前缓存视图已固定加入报告')),self.multi_views.active is not None)
        command('保存 / 管理样式模板',self.open_styles)
        command('应用左侧样式到当前图',self.apply_style_to_active,active)
        command('删除当前缓存视图',self.multi_views.delete,self.multi_views.active is not None)
        command('清空全部缓存视图',self.multi_views.clear,bool(self.multi_views.views))
        command('网页交互看板（HTML）',self.generate_dashboard,self.session.current is not None)
        command('报告章节与模板预览',self.open_report_config,self.session.current is not None)
        command('工具箱说明',lambda:messagebox.showinfo('图表工具箱','普通图、组合图、多视图、综合拼图、PCA 与词云共用以上操作。\n智能建模解释图可在模型图表下拉中选择并保存/加入报告。\n网页看板为独立 HTML，使用浏览器中的 Plotly 工具栏下载图片。',parent=self.root))
        ttk.Label(panel,text='覆盖普通图、组合图、多视图、拼图、PCA 与词云。\nHTML 看板由浏览器展示，使用 Plotly 工具栏导出。',style='Muted.TLabel',wraplength=self.px(610)).grid(row=8,column=0,columnspan=2,sticky='w',pady=14)
        self._apply_native_theme(win)

    def open_report_config(self, export_after=False):
        """在导出前预览章节结构并保存本次报告配置。"""
        if self.session.current is None:
            messagebox.showinfo('生成分析报告','请先导入数据，再选择报告章节和模板。',parent=self.root)
            return
        win, panel = self._new_engineering_window('报告配置与排版预览', 760, 700)
        self.report_config_window = win
        panel.columnconfigure(0, weight=1); panel.rowconfigure(4, weight=1)
        ttk.Label(panel, text='报告章节与模板', style='Section.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(panel, text='勾选内容会写入 Word / Markdown。模板只影响排版层级，不改变分析数据。', style='Muted.TLabel', wraplength=self.px(660)).grid(row=1, column=0, sticky='w', pady=8)
        template = tk.StringVar(value=getattr(self, 'report_template', '标准版'))
        row = ttk.Frame(panel); row.grid(row=2, column=0, sticky='ew', pady=6); row.columnconfigure(1, weight=1)
        ttk.Label(row, text='报告模板').grid(row=0, column=0, sticky='w')
        ttk.Combobox(row, textvariable=template, values=['标准版', '精简版', '详细版'], state='readonly', width=18).grid(row=0, column=1, sticky='w', padx=8)
        flags = [('overview','数据概览'), ('cleaning','清洗记录'), ('charts','可视化图表'), ('model','智能建模评估'), ('advanced','高级算法结果'), ('business','业务分析结果'), ('sentiment','情感分析')]
        vars_ = {key: tk.BooleanVar(value=key in getattr(self, 'report_sections', set(flags_key for flags_key,_ in flags))) for key,_ in flags}
        checks = ttk.Frame(panel); checks.grid(row=3, column=0, sticky='new'); checks.columnconfigure(1, weight=1)
        for i, (key, label) in enumerate(flags):
            ttk.Checkbutton(checks, text=label, variable=vars_[key]).grid(row=i//2, column=i%2, sticky='w', padx=8, pady=5)
        # 逐项勾选报告内容。使用 exporter 识别的稳定 ID，让图、日志、模型指标可独立取舍。
        content_frame = ttk.LabelFrame(panel, text='内容选择', padding=6)
        content_frame.grid(row=4, column=0, sticky='nsew', pady=(6, 2)); content_frame.columnconfigure(0, weight=1); content_frame.rowconfigure(0, weight=1)
        list_canvas = tk.Canvas(content_frame, height=self.px(190), highlightthickness=0)
        list_scroll = ttk.Scrollbar(content_frame, orient='vertical', command=list_canvas.yview)
        list_canvas.configure(yscrollcommand=list_scroll.set)
        list_canvas.grid(row=0, column=0, sticky='nsew'); list_scroll.grid(row=0, column=1, sticky='ns')
        content_inner = ttk.Frame(list_canvas); content_window = list_canvas.create_window((0, 0), window=content_inner, anchor='nw')
        content_inner.bind('<Configure>', lambda _e: list_canvas.configure(scrollregion=list_canvas.bbox('all')))
        list_canvas.bind('<Configure>', lambda e: list_canvas.itemconfigure(content_window, width=e.width))
        content_vars = {}
        previous = self.report_content_selection
        content_items = []
        logs = list(self.session.operation_records)
        content_items.extend((f'cleaning:{i}', f'清洗记录：{record.get("操作类型", "清洗操作") if isinstance(record, dict) else record}') for i, record in enumerate(logs))
        business_items, advanced_items, report_figures = self._report_snapshot(copy_figures=False)
        for i, item in enumerate(business_items):
            title = item.get('title', '业务分析')
            parts=[('summary','摘要'),('table','汇总表')]
            if item.get('detail') is not None:parts.append(('detail','明细'))
            content_items.extend((f'business:{i}:{part}', f'{title}：{label}') for part, label in parts)
        for i, item in enumerate(advanced_items):
            title = item.get('title', '高级算法结果')
            content_items.extend((f'advanced:{i}:{part}', f'{title}：{label}') for part, label in [('summary','摘要'),('table','结果表')])
        if self.model_panel.result is not None:
            content_items.extend((f'model:{key}', label) for key,label in [('details','模型信息'),('metrics','评估指标'),('confusion','混淆矩阵'),('notes','模型说明')])
        content_items.extend((key, f'图表：{name}') for name, _fig, key, _section in report_figures)
        if 'Sentiment_Label' in self.session.current.columns:
            content_items.extend([('sentiment:summary','情感分析摘要'),('sentiment:table','情感分析统计表')])
        for i, (key, label) in enumerate(content_items):
            var = tk.BooleanVar(value=(key in previous) if previous is not None else True); content_vars[key] = var
            ttk.Checkbutton(content_inner, text=label, variable=var).grid(row=i//2, column=i%2, sticky='w', padx=6, pady=2)
        if not content_items:
            ttk.Label(content_inner, text='当前没有可单独勾选的分析内容。').grid(row=0, column=0, sticky='w')
        preview = tk.Text(panel, height=7, wrap='word', state='disabled', relief='flat')
        preview.grid(row=5, column=0, sticky='nsew', pady=8); panel.rowconfigure(5, weight=1)
        def redraw(*_):
            chosen = [label for (key,label) in flags if vars_[key].get()]
            text = f'模板：{template.get()}\n\n章节顺序\n' + '\n'.join(f'{i+1}. {label}' for i,label in enumerate(chosen))
            text += '\n\n已选内容\n' + '\n'.join(label for key,label in content_items if content_vars[key].get())
            text += '\n\n表格展示上限：' + str({'精简版':20,'标准版':100,'详细版':1000}[template.get()]) + ' 行；完整数据可单独导出。'
            preview.configure(state='normal'); preview.delete('1.0','end'); preview.insert('1.0', text); preview.configure(state='disabled')
        for value in vars_.values(): value.trace_add('write', redraw)
        for value in content_vars.values(): value.trace_add('write', redraw)
        template.trace_add('write', redraw); redraw()
        self.report_section_vars=vars_;self.report_content_vars=content_vars
        self.report_template_var=template;self.report_preview=preview
        def save():
            self.report_template = template.get(); self.report_sections = {key for key,var in vars_.items() if var.get()}
            self.report_content_selection = {key for key,var in content_vars.items() if var.get()}
            win.destroy()
            self.status_var.set(f'报告配置已保存：{self.report_template}，包含 {len(self.report_sections)} 个章节。')
            if export_after:
                self.start_report_export()
        actions=ttk.Frame(panel); actions.grid(row=6,column=0,sticky='e')
        ttk.Button(actions,text='取消',command=win.destroy).pack(side='left',padx=8)
        self.report_apply_button=ttk.Button(actions,text='应用并导出' if export_after else '应用配置',style='Primary.TButton',command=lambda:self.guard(save))
        self.report_apply_button.pack(side='left')
        self._apply_native_theme(win)

    def apply_style_to_active(self):
        if self.figure is None:raise ValueError('请先生成图表，再套用样式。')
        apply_figure_style(self.figure,self.current_style());self._theme_figure(self.figure);self.canvas.draw_idle()
        self.status_var.set('已更新当前图的标题、坐标轴、尺寸与导出 DPI；配色变化请重新生成。')

    def open_recent(self):
        win,p=self._new_engineering_window('最近打开文件',820,420);self.recent_window=win;p.rowconfigure(1,weight=1)
        ttk.Label(p,text='最近打开的本地文件',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        records=self.workspace.recent();tree=ttk.Treeview(p,columns=('path','time'),show='headings',selectmode='browse');tree.grid(row=1,column=0,sticky='nsew',pady=10)
        tree.heading('path',text='文件路径');tree.heading('time',text='上次打开');tree.column('path',width=self.px(510));tree.column('time',width=self.px(200))
        for i,item in enumerate(records):tree.insert('','end',iid=str(i),values=(item['path'],item['time']),tags=('even' if i%2==0 else 'odd',))
        def reopen():
            if not tree.selection():raise ValueError('请先选择一个文件。')
            item=records[int(tree.selection()[0])]
            if not Path(item['path']).is_file():raise FileNotFoundError(item['path'])
            win.destroy();self.load_path(item['path'],item.get('sheet',0))
        tree.bind('<Double-1>',lambda _:self.guard(reopen));row=ttk.Frame(p);row.grid(row=2,column=0,sticky='e')
        ttk.Button(row,text='重新打开',command=lambda:self.guard(reopen)).pack(side='left',padx=8)
        def clear():self.workspace.clear_recent();tree.delete(*tree.get_children())
        ttk.Button(row,text='清理列表',command=lambda:self.guard(clear)).pack(side='left');self._apply_native_theme(win)

    def recovery_config(self):
        values={name:getattr(self,name).get() for name in ('kind_var','x_var','y_var','size_var','hue_var','text_var','max_words_var','word_background_var','preview_range_var','preview_custom_var','alignment_var','facet_layout_var','facet_bins_var','facet_alpha_var','facet_share_x_var','facet_share_y_var','multi_mode_var','metric_kind_var','k_max_var')}
        try:style=self.current_style()
        except ValueError:
            from src.core.workflow_templates import STYLE_DEFAULTS
            style=deepcopy(STYLE_DEFAULTS)
        return dict(values=values,style=style,report_template=self.report_template,report_sections=sorted(self.report_sections),
                    report_content_selection=sorted(self.report_content_selection) if self.report_content_selection is not None else None,multi_configs=deepcopy(self.multi_views.configs),
                    model=dict(task=self.model_panel.task_var.get(),algorithm=self.model_panel.algorithm_var.get(),target=self.model_panel.target_var.get(),features=self.model_panel.features.selected()))

    def start_recovery(self):
        if not self.preferences.get('auto_restore',True):return
        if not self.workspace.recovery_path.exists():return
        self._recovery_pending=True
        win,p=self._new_engineering_window('恢复上次工作',600,300);self.recovery_window=win
        ttk.Label(p,text='发现上次分析会话',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(p,text='可恢复数据、原始表头、清洗日志、撤销状态和当前配置。\n图表及模型需重新生成，不会自动重放计算。',wraplength=self.px(540),style='Muted.TLabel').grid(row=1,column=0,sticky='w',pady=18)
        def discard():self.workspace.discard();self._recovery_pending=False;win.destroy();self.status_var.set('已丢弃上次临时会话。')
        def restore():
            from src.ui.data_preview import prepare_summary
            def work():
                snapshot=self.workspace.load();return snapshot,prepare_summary(snapshot['session'].current)
            def finish(pair):
                snapshot,summary=pair;self.session=snapshot['session'];self._prepared_summary=summary;self._recovery_pending=False;win.destroy();self.refresh()
                config=snapshot['config'];self.set_style(config['style'])
                from src.core.chart_generator import CHART_TYPES
                for name,value in config.get('values',{}).items():
                    if name=='kind_var' and value not in CHART_TYPES:continue
                    if hasattr(self,name):getattr(self,name).set(value)
                self.multi_views.configs=config.get('multi_configs',[]);self.multi_views.source=self.session.current;self.multi_views.serial=len(self.multi_views.configs);self.multi_views._refresh_configs()
                self.report_template=config.get('report_template','标准版');self.report_sections=set(config.get('report_sections',self.report_sections))
                selection=config.get('report_content_selection')
                self.report_content_selection=set(selection) if selection is not None else None
                model=config.get('model',{});self.model_panel.task_var.set(model.get('task','分类'));self.model_panel.algorithm_var.set(model.get('algorithm','逻辑回归'));self.model_panel.target_var.set(model.get('target',''))
                self.model_panel.features.clear()
                for i,c in enumerate(self.model_panel.features.names):
                    if c in model.get('features',[]):self.model_panel.features.selection_set(i)
                return '上次会话已恢复；数据、清洗日志和配置已还原。'
            self.run_job('恢复上次会话',work,finish)
        row=ttk.Frame(p);row.grid(row=2,column=0,sticky='e')
        self.recovery_discard_button=ttk.Button(row,text='丢弃',command=lambda:self.guard(discard));self.recovery_discard_button.pack(side='left',padx=8)
        self.recovery_restore_button=ttk.Button(row,text='恢复会话',command=lambda:self.guard(restore),style='Primary.TButton');self.recovery_restore_button.pack(side='left')
        win.protocol('WM_DELETE_WINDOW',lambda:(setattr(self,'_recovery_pending',False),win.destroy()))
        self._apply_native_theme(win)

    def schedule_checkpoint(self):
        if not self.persistent or not self.preferences.get('auto_restore',True) or self._recovery_pending or self.closed:return
        self.workspace.enabled=True
        if self._recovery_timer is not None:self.root.after_cancel(self._recovery_timer)
        self._recovery_timer=self.root.after(800,self.checkpoint)

    def checkpoint(self):
        self._recovery_timer=None
        if self.session.current is None or self.closed or self._recovery_pending or not self.preferences.get('auto_restore',True):return
        if self._checkpoint_retiring:
            if self._checkpoint_thread is not None and self._checkpoint_thread.is_alive():
                self._recovery_timer=self.root.after(100,self.checkpoint);return
            self._checkpoint_retiring=False;self._checkpoint_thread=None;self._checkpoint_queue=None
        try:snapshot=self.workspace.snapshot(self._session,self.recovery_config())
        except Exception as exc:
            from src.ui.friendly_errors import log_exception
            log_exception(exc,self.user_directory);return
        import queue
        if self._checkpoint_queue is None:
            self._checkpoint_queue=queue.Queue(maxsize=1)
            pending=self._checkpoint_queue
            def worker():
                while True:
                    item=pending.get()
                    if item is None:return
                    try:self.workspace.save(item)
                    except Exception as exc:
                        from src.ui.friendly_errors import log_exception
                        log_exception(exc,self.user_directory)
            self._checkpoint_thread=threading.Thread(target=worker,daemon=True,name='DataOmni-checkpoint');self._checkpoint_thread.start()
        try:self._checkpoint_queue.get_nowait()
        except queue.Empty:pass
        self._checkpoint_queue.put(snapshot)

    def close_with_recovery(self):
        if not self.persistent or not self.preferences.get('auto_restore',True) or self.session.current is None or self._closing_after_save or self._recovery_pending:return False
        self._closing_after_save=True
        if self._recovery_timer is not None:self.root.after_cancel(self._recovery_timer);self._recovery_timer=None
        if self._checkpoint_thread is not None:
            # A final save is queued behind pending checkpoints, so old snapshots
            # cannot overwrite the final state after the close callback.
            self._stop_checkpoint_worker()
        snapshot=self.workspace.snapshot(self._session,self.recovery_config())
        def work():
            if self._checkpoint_thread is not None:self._checkpoint_thread.join()
            return self.workspace.save(snapshot)
        def finish(_):self.close(force=True)
        def fail(exc):
            self._closing_after_save=False
        self.run_job('保存临时会话后退出',work,finish,on_error=fail);return True

    def disable_recovery(self):
        self.preferences['auto_restore']=False
        self.workspace.enabled=False
        thread=self._checkpoint_thread
        self._checkpoint_retiring=True
        if thread is not None and thread.is_alive():self._stop_checkpoint_worker()
        def remove():
            if thread is not None:thread.join()
            if not self.preferences.get('auto_restore',True):self.workspace.discard()
        threading.Thread(target=remove,daemon=True,name='DataOmni-clear-recovery').start()

    def _stop_checkpoint_worker(self):
        if self._checkpoint_queue is None:return
        import queue
        try:self._checkpoint_queue.get_nowait()
        except queue.Empty:pass
        self._checkpoint_queue.put(None)

    def dispose_engineering(self):
        if self._recovery_timer is not None:self.root.after_cancel(self._recovery_timer);self._recovery_timer=None
        if self._checkpoint_thread is not None and self._checkpoint_thread.is_alive() and not self._closing_after_save:self._stop_checkpoint_worker()
        for win in list(self._engineering_windows):
            if win.winfo_exists():win.destroy()
        if getattr(self,'chart_toolbox',None) is not None and self.chart_toolbox.winfo_exists():self.chart_toolbox.destroy()
