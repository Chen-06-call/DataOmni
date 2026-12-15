"""Modern workspace chrome. UI controllers and analysis objects survive layout changes."""
import tkinter as tk
from tkinter import ttk
from src.ui.ui_theme import LAYOUTS, DEFAULT_DARK_THEME, DEFAULT_THEME
from src.ui.ui_widgets import icon_image

MODULES = ('文件', '数据', '清洗', '分析', '可视化', '建模', '报告', '设置', '帮助')
ICONS = dict(zip(MODULES, ('open','table','clean','analysis','chart','model','report','settings','help')))


class WorkbenchShell:
    def _build_workspace(self):
        px=self.px
        header=self.header=ttk.Frame(self.workbench_frame,style='Toolbar.TFrame',padding=(px(24),px(8)))
        header.grid(row=0,column=0,sticky='ew');header.columnconfigure(1,weight=1)
        self.brand_image=icon_image(self.root,'chart',self.colors['brand'],px(26))
        self.brand_label=ttk.Label(header,image=self.brand_image,style='Toolbar.TLabel')
        self.brand_label.grid(row=0,column=0,padx=(0,px(12)))
        brand=ttk.Frame(header,style='Toolbar.TFrame');brand.grid(row=0,column=1,sticky='w')
        ttk.Label(brand,text='智数全析',style='ToolbarTitle.TLabel').grid(row=0,column=0,sticky='w')
        self.brand_subtitle=ttk.Label(brand,text='DATAOMNI  /  本地分析工作空间',style='Toolbar.TLabel');self.brand_subtitle.grid(row=0,column=1,padx=px(16))
        tools=ttk.Frame(header,style='Toolbar.TFrame');tools.grid(row=0,column=2,sticky='e')
        for col,(key,label,command) in enumerate((('open','导入',self.import_file),('settings','设置',self.open_settings),('help','帮助',self.open_help))):
            btn=self._tool_button(tools,key,label,command)
            btn.configure(text=label,compound='left');btn.grid(row=0,column=col,padx=px(4))
        self.report_button=self._tool_button(tools,'report','报告',lambda:self.guard(self.export_report))
        self.report_button.configure(text='生成报告',compound='left');self.report_button.grid(row=0,column=3,padx=(px(12),0))
        self.shortcut_store=ttk.Frame(header)
        for key,label,command in (('convert','TXT 转换',self.open_txt),('table','体验示例',self.load_sample)):
            self._tool_button(self.shortcut_store,key,label,command)
        self.shell_ribbon=ttk.Frame(self.workbench_frame,padding=(px(24),px(4)),style='Toolbar.TFrame')
        self.shell_ribbon.grid(row=1,column=0,sticky='ew');self.shell_ribbon.columnconfigure(0,weight=1)
        self.module_strip=ttk.Frame(self.shell_ribbon,style='Toolbar.TFrame');self.module_strip.grid(row=0,column=0,sticky='ew')
        self.module_buttons={}
        for i,name in enumerate(MODULES):
            btn=ttk.Button(self.module_strip,text=name,width=8,style='Nav.TButton',command=lambda name=name:self.select_module(name))
            btn.grid(row=0,column=i,padx=(0,px(4)));self.module_buttons[name]=btn
        self.shell_actions=ttk.Frame(self.shell_ribbon,style='Toolbar.TFrame')
        self.shell_actions.grid(row=1,column=0,sticky='ew',pady=(px(4),0))
        info=self.info=ttk.Frame(self.workbench_frame,padding=(px(24),px(6)))
        info.grid(row=2,column=0,sticky='ew');info.columnconfigure(1,weight=1)
        self.summary_var=tk.StringVar(value='未命名分析  ·  从一份本地数据开始')
        self.quality_var=tk.StringVar(value='CSV / Excel · 拖入窗口或点击导入')
        self.quality_bar=ttk.Progressbar(info,maximum=100,style='Quality.Horizontal.TProgressbar')
        self.summary_label=ttk.Label(info,textvariable=self.summary_var,style='Section.TLabel');self.summary_label.grid(row=0,column=1,sticky='w')
        self.undo_button=self._tool_button(info,'undo','撤销上一步',self.undo,rule='undo');self.undo_button.grid(row=0,column=2,padx=px(2))
        self._tool_button(info,'reset','恢复导入数据',self.reset,rule='data',danger=True).grid(row=0,column=3,padx=px(2))
        self._tool_button(info,'export','导出完整数据',self.export_current,rule='data').grid(row=0,column=4,padx=px(2))
        for key,label in (('undo','撤销'),('reset','恢复导入'),('export','导出')):
            self.toolbar_buttons[key][0].configure(text=label,compound='left')
        self.body=ttk.Frame(self.workbench_frame,style='Workspace.TFrame')
        self.body.grid(row=3,column=0,sticky='nsew',padx=px(24),pady=(0,px(12)))
        self.body.rowconfigure(0,weight=1);self.body.columnconfigure(1,weight=1)
        self.left_outer=ttk.Frame(self.body,width=px(320),style='Panel.TFrame')
        self.left_outer.columnconfigure(0,weight=1);self.left_outer.rowconfigure(1,weight=1);self.left_outer.grid_propagate(False)
        self.property_head=ttk.Frame(self.left_outer,padding=(px(16),px(12)),style='Surface.TFrame')
        self.property_head.grid(row=0,column=0,sticky='ew');self.property_head.columnconfigure(0,weight=1)
        self.property_name=tk.StringVar(value='导入参数')
        ttk.Label(self.property_head,textvariable=self.property_name,style='PanelTitle.TLabel').grid(row=0,column=0,sticky='w')
        self.parameter_toggle=ttk.Button(self.property_head,text='收起',style='Compact.TButton',command=self.toggle_parameters)
        self.parameter_toggle.grid(row=0,column=1)
        self.left_notebook=ttk.Notebook(self.left_outer,style='Parameters.TNotebook');self.left_notebook.grid(row=1,column=0,sticky='nsew')
        self.import_tab=ttk.Frame(self.left_notebook);self.txt_tab=ttk.Frame(self.left_notebook)
        self.clean_tab=ttk.Frame(self.left_notebook);self.viz_tab=ttk.Frame(self.left_notebook)
        for page,name in ((self.import_tab,'文件'),(self.txt_tab,'TXT'),(self.clean_tab,'清洗'),(self.viz_tab,'可视化')):self.left_notebook.add(page,text=name)
        self.parameter_restore=ttk.Button(info,text='参数窗格',style='Compact.TButton',command=self.toggle_parameters)
        self.parameter_restore.grid(row=0,column=5,padx=(px(8),0))
        self.navigation_restore=ttk.Button(info,text='目录',style='Compact.TButton',command=self.toggle_navigation)
        self.navigation_restore.grid(row=0,column=0,padx=(0,px(12)))

    def _build_shell(self):
        self.layout_key=self.preferences.get('layout','A');self.active_module='文件'
        self._navigation_collapsed=False;self._parameters_visible=True;self._parameters_forced=False;self._shell_resize_pending=None
        self.shell_breadcrumb=tk.StringVar(value='文件 / 本地数据')
        self.shell_navigation=ttk.Frame(self.body,style='Panel.TFrame',padding=self.px(8))
        self.shell_navigation.grid_propagate(False);self.shell_navigation.columnconfigure(0,weight=1)
        self.shell_navigation.rowconfigure(2,weight=1)
        self.nav_caption=ttk.Label(self.shell_navigation,text='工作空间',style='PanelTitle.TLabel',padding=(self.px(8),self.px(8)))
        self.nav_caption.grid(row=0,column=0,sticky='ew')
        self.navigation_toggle=ttk.Button(self.shell_navigation,text='收起目录',style='Compact.TButton',command=self.toggle_navigation)
        self.navigation_toggle.grid(row=3,column=0,sticky='ew',pady=(self.px(8),0))
        self.rail=ttk.Frame(self.shell_navigation,style='Surface.TFrame');self.rail.columnconfigure(0,weight=1)
        self.rail_buttons={}
        for i,name in enumerate(MODULES):
            btn=ttk.Button(self.rail,text=name,style='Rail.TButton',command=lambda name=name:self.select_module(name))
            btn.grid(row=i,column=0,sticky='ew',pady=self.px(2));self.rail_buttons[name]=btn
            self.add_tooltip(btn,name+' · 打开对应工作区')
        self.project_tree=ttk.Treeview(self.shell_navigation,show='tree',selectmode='browse',height=5,style='Project.Treeview')
        self.project_scroll=ttk.Scrollbar(self.shell_navigation,command=self.project_tree.yview)
        self.project_tree.configure(yscrollcommand=self.project_scroll.set)
        self.project_tree.bind('<<TreeviewSelect>>',self._select_object);self.project_tree.bind('<Button-3>',self._object_menu)
        groups={
            '文件':('导入数据','TXT 转换','批量合并','数据库','最近文件'),
            '数据':('当前数据表','字段与缺失','操作记录'),
            '清洗':('清洗与特征工程','缺失诊断','清洗模板','抽样与导出'),
            '分析':('透视表','RFM','时间序列','高级算法'),
            '可视化':('图表与多视图','组合图','多子图拼图','交互看板','PCA','词云'),
            '建模':('训练与模型对比','离线预测'), '报告':('章节与模板',),'设置':(),'帮助':()}
        for group,children in groups.items():
            self.project_tree.insert('','end',iid=group,text='  '+group,open=group in ('数据','可视化'))
            for child in children:self.project_tree.insert(group,'end',iid=child,text=child)
        self.data_parameter_tab=ttk.Frame(self.left_notebook)
        self.left_notebook.add(self.data_parameter_tab,text='数据属性')
        data_page=self._scroll_page(self.data_parameter_tab)
        ttk.Label(data_page,text='数据属性',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(data_page,textvariable=self.summary_var,wraplength=self.px(260)).grid(row=1,column=0,sticky='w',pady=self.px(12))
        ttk.Label(data_page,textvariable=self.quality_var,wraplength=self.px(260),style='Muted.TLabel').grid(row=2,column=0,sticky='w')
        ttk.Separator(data_page).grid(row=3,column=0,sticky='ew',pady=self.px(16))
        for i,(label,action) in enumerate((('查找当前数据 · Ctrl+F',self._focus_search),('显示 / 隐藏列',self.preview_navigation.open_columns),('条件过滤与子集',self.open_filter),('导出完整数据',self.export_current))):
            button=self._button(data_page,label,lambda fn=action:self.guard(fn),rule='data')
            button.grid(row=4+i,column=0,sticky='ew',pady=self.px(4))
        ttk.Label(data_page,text='预览每页最多 1000 行，可翻页浏览全部数据。筛选后的当前子集用于后续分析；显隐、排序只改变预览。',wraplength=self.px(260),style='Muted.TLabel').grid(row=8,column=0,sticky='w',pady=self.px(16))
        self.tabs.configure(style='Workspace.TNotebook');self.preview_tabs.configure(style='Document.TNotebook')
        self.task_loading=ttk.Frame(self.right,padding=self.px(24))
        self.task_loading.columnconfigure(0,weight=1);self.task_loading.rowconfigure(0,weight=1);self.task_loading.rowconfigure(5,weight=1)
        self.task_loading_title=tk.StringVar()
        ttk.Label(self.task_loading,textvariable=self.task_loading_title,style='Title.TLabel',anchor='center').grid(row=1,column=0,sticky='ew')
        ttk.Label(self.task_loading,textvariable=self.task_progress_var,style='Muted.TLabel',anchor='center').grid(row=2,column=0,sticky='ew',pady=self.px(12))
        ttk.Label(self.task_loading,text='后台完成后自动返回当前工作页；数据和配置会保留。',style='Muted.TLabel',anchor='center',wraplength=self.px(420)).grid(row=3,column=0,sticky='ew')
        ttk.Button(self.task_loading,text='取消当前任务',command=self.cancel_task).grid(row=4,column=0,pady=self.px(16))
        self.task_panel=ttk.Frame(self.workbench_frame,padding=(self.px(24),self.px(12)),style='Surface.TFrame')
        self.task_panel.columnconfigure(0,weight=1)
        ttk.Label(self.task_panel,text='任务中心  /  阶段与执行记录',style='PanelTitle.TLabel').grid(row=0,column=0,sticky='w')
        self.task_state=tk.StringVar(value='当前没有运行中的任务')
        ttk.Label(self.task_panel,textvariable=self.task_state,style='Muted.TLabel').grid(row=1,column=0,sticky='w',pady=self.px(4))
        self.task_cancel=ttk.Button(self.task_panel,text='取消当前任务',command=self.cancel_task)
        self.task_cancel.grid(row=0,column=1)
        self.task_history=tk.Text(self.task_panel,height=4,wrap='word',relief='flat',state='disabled')
        self.task_history.grid(row=2,column=0,columnspan=2,sticky='ew',pady=self.px(8))
        ttk.Button(self.task_panel,text='复制任务详情',command=self.copy_task_details,style='Compact.TButton').grid(row=3,column=0,sticky='w')
        self._task_panel_open=False
        footer=self.cancel_task_button.master
        footer.grid_configure(row=6)
        ttk.Button(footer,text='任务中心',style='Compact.TButton',command=self.toggle_task_panel).grid(row=0,column=4,padx=self.px(8))
        ttk.Button(footer,text='帮助',style='Compact.TButton',command=self.open_context_help).grid(row=0,column=5)
        self._task_trace=self.status_var.trace_add('write',self._record_task_status)
        self.task_progress_var.trace_add('write',self._task_status_changed)
        self.compact_table_var=tk.BooleanVar(value=False)
        ttk.Checkbutton(self.preview_heading,text='紧凑行高',variable=self.compact_table_var,command=self._table_density).grid(row=3,column=1,sticky='e')
        self.data_tree.bind('<<TreeviewSelect>>',self._mark_table_selection,add=True)
        self._disabled_tips={};self._setup_disabled_reasons()
        self.body.bind('<Configure>',self._schedule_shell_fit,add=True)
        self.tabs.bind('<<NotebookTabChanged>>',self._workspace_selected,add=True)
        self.apply_shell_styles();self.select_module('文件');self.set_layout(self.layout_key)

    def apply_shell_styles(self):
        s=ttk.Style(self.root);c=self.colors;px=self.px
        s.configure('ToolbarTitle.TLabel',font=(self.font,-px(18),'bold'))
        s.configure('Toolbar.TLabel',font=(self.font,-px(12)))
        s.configure('Panel.TFrame',background=c['surface'],borderwidth=1,relief='solid',bordercolor=c['border'])
        s.configure('PanelTitle.TLabel',background=c['surface'],foreground=c['ink'],font=(self.font,-px(15),'bold'))
        for name in ('Nav.TButton','Rail.TButton','Compact.TButton'):
            s.configure(name,padding=(px(10),px(6)),background=c['surface'],foreground=c['muted'],anchor='w' if name=='Rail.TButton' else 'center')
            s.map(name,background=[('active',c['surface_alt'])],foreground=[('disabled',c['muted']),('!disabled',c['ink'])])
        s.configure('NavSelected.TButton',background=c['surface_alt'],foreground=c['brand'],padding=(px(10),px(6)))
        s.configure('Compact.TButton',width=0)
        s.configure('RailSelected.TButton',background=c['surface_alt'],foreground=c['brand'],padding=(px(10),px(6)),anchor='w')
        s.configure('Workspace.TNotebook',tabposition='sw',tabmargins=(0,px(8),0,0),borderwidth=0)
        s.configure('Workspace.TNotebook.Tab',padding=(px(12),px(8)))
        s.configure('Document.TNotebook',borderwidth=0)
        s.configure('Document.TNotebook.Tab',padding=(px(10),px(6)))
        s.layout('Parameters.TNotebook.Tab',[]);s.configure('Parameters.TNotebook',borderwidth=0)
        s.configure('Project.Treeview',background=c['surface'],fieldbackground=c['surface'],rowheight=px(32),borderwidth=0,font=(self.font,-px(13)))
        self.project_tree.tag_configure('active_object',font=(self.font,-px(13),'bold'))
        self.nav_images={name:icon_image(self.root,ICONS[name],c['ink'],px(18)) for name in MODULES}
        for name,button in self.rail_buttons.items():button.configure(image=self.nav_images[name],compound='left')
        self.brand_image=icon_image(self.root,'chart',c['brand'],px(26));self.brand_label.configure(image=self.brand_image)
        from src.ui.ui_theme import style_modern_components
        style_modern_components(s,c,px,self.root)
        self._update_module_markers()
        self._apply_native_theme(self.task_panel)
        if hasattr(self,'compact_table_var'): self._table_density()

    def set_layout(self,key):
        if key not in LAYOUTS:raise ValueError('请选择 A、B 或 C 布局。')
        self.layout_key=key
        self.module_strip.grid() if key=='A' else self.module_strip.grid_remove()
        self.rail.grid_remove();self.project_tree.grid_remove()
        self.rail.grid(row=2,column=0,sticky='new') if key=='B' else self.project_tree.grid(row=2,column=0,sticky='nsew')
        self.nav_caption.configure(text={'A':'数据与结果','B':'功能模块','C':'分析项目'}[key])
        self.shell_breadcrumb.set(f'{key} · {LAYOUTS[key]} / {self.active_module}')
        self._fit_shell()

    def _schedule_shell_fit(self,_event=None):
        if self._shell_resize_pending is None:
            self._shell_resize_pending=self.body.after_idle(self._fit_shell)

    def _fit_shell(self):
        self._shell_resize_pending=None
        if self.closed:return
        width=self.body.winfo_width()/self.ui_scale
        if width<1060:self.brand_subtitle.grid_remove()
        else:self.brand_subtitle.grid()
        narrow=width<1180
        compact=self._navigation_collapsed or narrow
        self._effective_parameters=self._parameters_visible and (width>=900 or self._parameters_forced or self.active_module in ('可视化','清洗','建模','分析'))
        nav=64 if compact else (168 if self.layout_key!='C' else 196)
        self.body.columnconfigure(0,weight=0,minsize=self.px(nav))
        self.body.columnconfigure(2,weight=0,minsize=self.px(320) if self._effective_parameters else 0)
        self.shell_navigation.grid(row=0,column=0,sticky='nsew')
        self.right.grid(row=0,column=1,sticky='nsew',padx=(self.px(12),self.px(12) if self._effective_parameters else 0))
        self.right.configure(padding=0)
        if self._effective_parameters:self.left_outer.grid(row=0,column=2,sticky='nsew')
        else:self.left_outer.grid_remove()
        self.left_outer.configure(width=self.px(320))
        self.parameter_restore.configure(text='收起参数' if self._effective_parameters else '展开参数')
        self.nav_caption.grid_remove() if compact else self.nav_caption.grid()
        self.project_scroll.grid_remove()
        if self.layout_key=='B':
            self.rail.grid(row=2,column=0,sticky='new')
            self.project_tree.grid_remove()
        elif compact:
            self.project_tree.grid_remove();self.rail.grid(row=2,column=0,sticky='new')
        else:
            self.project_tree.grid(row=2,column=0,sticky='nsew');self.rail.grid_remove();self.project_scroll.grid(row=2,column=1,sticky='ns')
        self.navigation_toggle.configure(text='›' if compact else '收起目录')
        self._compact_navigation=compact;self._update_module_markers()

    def _update_module_markers(self):
        for name,button in self.module_buttons.items():
            button.configure(text=('▸ ' if name==self.active_module else '')+name,style='NavSelected.TButton' if name==self.active_module else 'Nav.TButton')
        for name,button in self.rail_buttons.items():
            compact=getattr(self,'_compact_navigation',False)
            button.configure(text=('▸' if name==self.active_module else '') if compact else ('▸ ' if name==self.active_module else '  ')+name,
                             style='RailSelected.TButton' if name==self.active_module else 'Rail.TButton',
                             width=0 if compact else 8,padding=(self.px(2 if compact else 6),0))

    def toggle_navigation(self):
        self._navigation_collapsed=not self._navigation_collapsed;self._fit_shell()

    def toggle_parameters(self):
        self._parameters_visible=not getattr(self,'_effective_parameters',self._parameters_visible);self._parameters_forced=self._parameters_visible;self._fit_shell()

    def _commands(self):
        return {
            '文件':[('导入数据',self.import_file),('TXT 转换',self.open_txt),('批量合并',self.import_batch),('数据库',self.open_database),('最近文件',self.open_recent)],
            '数据':[('当前数据表',lambda:self._show_result(self.preview_tab,self.preview_data_tab)),('筛选',self.open_filter),('列显隐',self.preview_navigation.open_columns),('导出数据',self.export_current)],
            '清洗':[('清洗与特征工程',lambda:self.left_notebook.select(self.clean_tab)),('缺失诊断',self.missing_panel.diagnose),('多值拆分',self.open_multivalue_dialog),('分箱',self.open_binning_dialog),('交叉特征',self.open_cross_dialog),('情感分析',self.open_sentiment_dialog),('清洗模板',self.open_clean_templates),('抽样与导出',self.open_sampling)],
            '分析':[('透视表',self.open_pivot),('RFM',lambda:self._show_advanced('rfm')),('时间序列',lambda:self._show_advanced('timeseries')),('高级算法',lambda:self.tabs.select(self.advanced_tab)),('质量对比',lambda:self.tabs.select(self.optimization_tab))],
            '可视化':[('图表与多视图',lambda:self._show_result(self.preview_tab,self.chart_tab)),('组合图',self.open_composite),('多子图拼图',self._show_composition),('交互看板',self.generate_dashboard),('PCA',self.open_pca),('词云',self._show_wordcloud)],
            '建模':[('训练与模型对比',lambda:self.tabs.select(self.model_tab)),('离线预测',self.model_panel.load_and_predict)],
            '报告':[('章节与模板',self.open_report_config),('导出报告',self.export_report)],
            '设置':[('打开设置',self.open_settings),('最近文件',self.open_recent)],
            '帮助':[('帮助教程',self.open_help),('体验示例',self.load_sample)]}

    def select_module(self,name):
        if name=='设置':self.open_settings();return
        if name=='帮助':self.open_help();return
        self.active_module=name;self._update_module_markers()
        for child in self.shell_actions.winfo_children():child.destroy()
        self.shell_command_buttons=[]
        for col,(label,action) in enumerate(self._commands()[name]):
            button=ttk.Button(self.shell_actions,text=label,style='Compact.TButton',command=lambda cmd=action:self.guard(cmd))
            button.grid(row=0,column=col,padx=(0,self.px(4)))
            tip=self.add_tooltip(button,label)
            self.shell_command_buttons.append((button,label,tip))
            button.bind('<Enter>',lambda e,w=button:self._command_reason(w),add=True)
        self.property_name.set(name+' · 参数与操作')
        if name in ('文件','数据','清洗','可视化'):
            self.left_notebook.select({'文件':self.import_tab,'数据':self.data_parameter_tab,'清洗':self.clean_tab,'可视化':self.viz_tab}[name])
            self.tabs.select(self.preview_tab)
            if name=='可视化':self.preview_tabs.select(self.chart_tab)
        elif name=='建模':self.tabs.select(self.model_tab)
        elif name=='分析':self.tabs.select(self.advanced_tab)
        self.sync_shell_commands();self._fit_shell()

    def sync_shell_commands(self):
        no_data=self.session.current is None
        free={'导入数据','TXT 转换','批量合并','数据库','最近文件','离线预测','打开设置','帮助教程','体验示例','当前数据表','图表与多视图','训练与模型对比','高级算法','清洗与特征工程'}
        for button,label,tip in getattr(self,'shell_command_buttons',[]):
            disabled=self.busy or (no_data and label not in free)
            button.configure(state='disabled' if disabled else 'normal')
            tip.text=('请等待当前任务结束，或在任务中心取消' if self.busy else '请先导入数据') if disabled else label
        self.task_cancel.configure(state='normal' if self._active_job is not None else 'disabled')
        self._refresh_project_objects()

    def _refresh_project_objects(self):
        if not hasattr(self,'project_tree'):return
        frame=self.session.current
        self.project_tree.item('数据',text='  数据'+(f' · {len(frame):,} 行' if frame is not None else ' · 待导入'))
        wanted={f'view:{i}':view.name for i,view in enumerate(self.multi_views.views)}
        for ident in self.project_tree.get_children('可视化'):
            if ident.startswith('view:') and ident not in wanted:self.project_tree.delete(ident)
        for ident,name in wanted.items():
            if not self.project_tree.exists(ident):self.project_tree.insert('可视化','end',iid=ident,text='图表 · '+name)
            else:self.project_tree.item(ident,text='图表 · '+name)

    def _table_density(self):
        ttk.Style(self.root).configure('Treeview',rowheight=self.px(24 if self.compact_table_var.get() else 32))

    def show_task_loading(self,active,label=''):
        # Keep the workspace objects cached, but suppress their expensive repaints
        # while the worker runs. No widget, Figure, selection or variable is rebuilt.
        if not hasattr(self,'task_loading'):return
        if active:
            self.task_loading_title.set('正在处理 · '+label)
            self.tabs.grid_remove();self.task_loading.grid(row=0,column=0,sticky='nsew')
        else:
            self.task_loading.grid_remove();self.tabs.grid()
    def _mark_table_selection(self,_event=None):
        selected=set(self.data_tree.selection())
        self.data_tree.tag_configure('chosen',font=(self.font,-self.px(14),'bold'))
        for item in self.data_tree.get_children():
            tags=tuple(t for t in self.data_tree.item(item,'tags') if t!='chosen')
            self.data_tree.item(item,tags=tags+(('chosen',) if item in selected else ()))

    def disabled_rule_reason(self,rule):
        if self.busy:return '请等待当前任务完成，或在任务中心取消。'
        if self.session.current is None:return '请先导入数据，或体验示例。'
        if rule in ('wordcloud','chart_draw') and self.kind_var.get()=='词云图 (Word Cloud)' and not self.text_combo.values:
            return '词云需要文本字段；当前数据没有可用的文本列。'
        return {'undo':'当前没有可撤销的步骤。','figure':'请先生成图表。','custom':'请先选择自定义填充。',
                'text_result':'请先完成词频分析。','log':'请先执行一次清洗操作。','model_result':'请先完成模型训练。',
                'chart_y':'当前图表不需要 Y 轴字段。','hue':'当前图表不使用颜色分组。',
                'aggregate':'当前图表不使用分类聚合。','bubble':'大小字段仅用于气泡图。'}.get(rule,'请先选择适用的字段和图表类型。')

    def disabled_reason(self,widget):
        registered=getattr(self,'_disabled_tips',{}).get(widget)
        if registered:return self.disabled_rule_reason(registered[0])
        if self.busy:return '请等待当前任务结束，或打开任务中心取消。'
        database=getattr(self,'database_dialog',None)
        if database is not None and str(widget).startswith(str(database.win)+'.'):
            return '请先连接数据库，获取并选择数据表。' if widget in (database.read_button,database.table_combo) else '请先选择 SQLite 文件，或填写 MySQL 连接信息。'
        txt=getattr(self,'txt_window',None)
        if txt is not None and str(widget).startswith(str(txt.win)+'.'):
            return '请先选择 TXT 文件并完成预览，随后可确认导入或导出。'
        settings=getattr(self,'_settings_frame',None)
        if settings is not None and widget in (settings.check_button,settings.download_button):return '正在检查或下载更新，请等待完成后继续。'
        text=str(widget.cget('text')) if 'text' in widget.keys() else ''
        if '任务' in text:return '当前没有可以取消的运行任务。'
        if self.session.current is None:return '请先导入 CSV / Excel，或体验示例数据。'
        own_tip=getattr(widget,'_dataomni_tip',None)
        if widget.winfo_class()=='TCheckbutton' and own_tip and not own_tip.text.startswith(('勾选特征','操作：')):return own_tip.text
        toolbar_buttons=getattr(widget.master,'_buttons',{})
        if toolbar_buttons.get('Back') is widget:return '没有可返回的图表视图；可先缩放或平移图表。'
        if toolbar_buttons.get('Forward') is widget:return '没有可前进的图表视图。'
        p=self.model_panel
        if widget is p.profile_button:return '请先完成 K-Means 聚类训练；画像至少需要三个数值特征。'
        if widget in (p.target_combo,getattr(p.target_combo,'button',None)) and p.task_var.get()=='聚类':return '聚类没有目标字段；切换回归或分类后可选择。'
        if widget is p.k_spin:return 'K 值只用于 K-Means 聚类。'
        if widget is p.ratio_spin:return '聚类不使用训练 / 测试集比例。'
        if widget is p.save_model_button:
            return '请切换单模型回归或分类并完成训练，再保存离线模型。'
        if widget is p.analysis_button:return '请先完成单模型回归或分类训练，再查看解释与切分导出。'
        views=self.multi_views
        if widget is views.generate_button:return '请先添加并勾选图表配置，再批量生成。'
        if widget in (getattr(views,'next',None),getattr(views,'previous',None),getattr(views,'selector',None)):
            return '请先批量生成视图，再切换缓存。'
        if widget is self.missing_panel.apply_button:
            return '请先运行缺失值诊断。' if self.missing_panel.plan is None else '当前没有可自动采纳的建议；请查看人工处理项。'
        advanced=self.advanced_panel
        reasons={advanced.mine_button:'关联规则需要分类商品字段；请选择包含分类列的数据。',
                 advanced.export_rules_button:'请先运行关联规则挖掘，再导出结果。',
                 advanced.anomaly_button:'请先选择可参与检测的数值特征。',
                 advanced.rfm_export_button:'请先生成 RFM 客户分层。',advanced.rfm_save_button:'请先生成 RFM 客户分层。',
                 advanced.ts_export_button:'请先生成时间序列结果。',advanced.ts_save_button:'请先生成时间序列结果。'}
        if widget in reasons:return reasons[widget]
        if '上一页' in text:return '已经是第一页。'
        if '下一页' in text:return '已经是最后一页；可修改每页行数。'
        if '模型' in text or '预测' in text or '评估' in text:return '请先完成适用的单模型训练。'
        if '图' in text or '缓存' in text or '视图' in text:return '请先生成图表，或选择一个已缓存视图。'
        if '模板' in widget.winfo_toplevel().title():return '请先选择一个已保存的模板。'
        return '请先选择适用字段或完成前一步操作；可打开上下文帮助。'

    def _command_reason(self,widget):
        for button,label,tip in self.shell_command_buttons:
            if button is widget and 'disabled' in button.state():self.status_var.set(tip.text)

    def _workspace_selected(self,_event=None):
        if not hasattr(self,'active_module'):return
        self.mark_workspace_tabs(self.tabs)
        if self.tabs.select()==str(self.model_tab):
            if hasattr(self.model_panel,'parameter_tab'):self.left_notebook.select(self.model_panel.parameter_tab)
            self.property_name.set('建模 · 训练参数')
        elif self.tabs.select()==str(self.advanced_tab):self.advanced_panel.show_parameters()
        elif hasattr(self,'pivot_tab') and self.tabs.select()==str(self.pivot_tab):
            self.left_notebook.select(self.pivot_panel.parameter_tab);self.property_name.set('透视表 · 参数')
        self._fit_shell()

    def mark_workspace_tabs(self,notebook):
        selected=notebook.select()
        for page in notebook.tabs():
            text=notebook.tab(page,'text').removeprefix('▸ ')
            desired=('▸ ' if page==selected else '')+text
            if notebook.tab(page,'text')!=desired:notebook.tab(page,text=desired)

    def _show_result(self,page,child):self.tabs.select(page);self.preview_tabs.select(child)
    def _show_advanced(self,name):
        self.tabs.select(self.advanced_tab)
        self.advanced_panel.pages.select(self.advanced_panel.rfm_tab if name=='rfm' else self.advanced_panel.timeseries_tab)
    def _show_composition(self):
        self.select_module('可视化');self.multi_views.compose.set(True)
        self._show_result(self.preview_tab,self.chart_tab);self.status_var.set('添加多个配置后点击批量生成；综合拼图与独立视图一起保留。')
    def _show_wordcloud(self):self.select_module('可视化');self.kind_var.set('词云图 (Word Cloud)')
    def _select_object(self,_event=None):
        selected=self.project_tree.selection()
        if not selected:return
        name=selected[0]
        previous=getattr(self,'_last_object',None)
        if previous is not None and self.project_tree.exists(previous):self.project_tree.item(previous,tags=())
        self.project_tree.item(name,tags=('active_object',));self._last_object=name
        if name.startswith('view:'):
            self.select_module('可视化');self.multi_views.show(int(name.split(':')[1]));return
        parent=self.project_tree.parent(name)
        if not parent:self.select_module(name);return
        self.select_module(parent)
        special={'字段与缺失':lambda:self._show_result(self.preview_tab,self.schema_tab),'操作记录':lambda:self._show_result(self.preview_tab,self.log_tab)}
        action=special.get(name) or dict(self._commands()[parent]).get(name)
        if action:self.guard(action)
    def _object_menu(self,event):
        item=self.project_tree.identify_row(event.y)
        if not item:return
        self.project_tree.focus(item)
        parent=self.project_tree.parent(item) or item
        menu=getattr(self,'object_menu',None)
        if menu is None:menu=self.object_menu=tk.Menu(self.root,tearoff=False)
        else:menu.delete(0,'end')
        for label,action in self._commands()[parent]:menu.add_command(label=label,command=lambda cmd=action:self.guard(cmd))
        self._apply_native_theme(menu)
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    def toggle_task_panel(self):
        self._task_panel_open=not self._task_panel_open
        if self._task_panel_open:self.task_panel.grid(row=5,column=0,sticky='ew')
        else:self.task_panel.grid_remove()
    def _record_task_status(self,*_):
        text=self.status_var.get()
        if not text:return
        self.task_history.configure(state='normal');self.task_history.insert('end',text+'\n')
        if int(self.task_history.index('end-1c').split('.')[0])>300:self.task_history.delete('1.0','2.0')
        self.task_history.see('end');self.task_history.configure(state='disabled')
    def _task_status_changed(self,*_):
        if not hasattr(self,'task_state'):return
        text=self.task_progress_var.get()
        self.task_state.set(text or ('取消中 · 当前阶段不可中断，已阻止结果提交' if self._retired_jobs else '当前没有运行中的任务'))
    def copy_task_details(self):self.root.clipboard_clear();self.root.clipboard_append(self.task_history.get('1.0','end-1c')+'\n'+getattr(self,'last_error_details',''))
    def open_context_help(self):
        self.open_help();self.help_frame.message.set('当前功能：'+self.active_module+'。先选择数据和字段，再配置并执行；工作台状态会保留。')
    def _setup_disabled_reasons(self):
        for widget,rule,_ in self.controls:
            if rule=='always':continue
            owner=getattr(widget,'button',widget)
            tip=self.add_tooltip(owner,'')
            if not tip.text:tip.text=str(owner.cget('text')) if 'text' in owner.keys() else '填写或选择参数'
            tip.disabled_reason=lambda kind=rule:self.disabled_rule_reason(kind)
            self._disabled_tips[widget]=(rule,tip);self._disabled_tips[owner]=(rule,tip)
            owner._disabled_help_bound=True
            owner.bind('<Enter>',lambda e,target=owner:self._explain_disabled(target),add=True)
    def _explain_disabled(self,widget):
        if str(widget.cget('state'))!='disabled':return
        rule,_=self._disabled_tips[widget]
        self.status_var.set(self.disabled_rule_reason(rule))
