"""Batch specifications, cached figure navigation and explicit report inclusion."""
from copy import deepcopy
import tkinter as tk
from tkinter import ttk
from src.core.multi_views import MAX_BATCH_VIEWS, LAYOUTS, generate_views
from src.core.chart_generator import CHART_TYPES
from src.ui.field_selectors import CheckFieldList
from src.ui.ui_widgets import stack, inline


class MultiViewController:
    def __init__(self, app, parent):
        self.app=app;self.configs=[];self.views=[];self.source=None;self.serial=0
        self.active=None;self.bar=None;self.invalidated=False
        self.frame=ttk.LabelFrame(parent,text='多视图配置',padding=8);stack(self.frame,pady=(12,6))
        self.frame.columnconfigure(0,weight=1)
        ttk.Label(self.frame,text='配置好上方参数后逐个添加、勾选生成。最多 8 个；组合图和 PCA 可在各自配置页添加。',style='Muted.TLabel',wraplength=app.px(260)).grid(row=0,column=0,sticky='w')
        self.add_button=ttk.Button(self.frame,text='＋ 添加当前图表配置',command=lambda:app.guard(self.add_current))
        self.add_button.grid(row=1,column=0,sticky='ew',pady=4)
        self.checks=CheckFieldList(self.frame,app,height=100);self.checks.grid(row=2,column=0,sticky='ew')
        actions=ttk.Frame(self.frame);actions.grid(row=3,column=0,sticky='ew',pady=4)
        self.all_button=ttk.Button(actions,text='全选',command=self.checks.select_all);inline(self.all_button)
        self.remove_button=ttk.Button(actions,text='移除勾选',command=self.remove_configs);inline(self.remove_button,padx=4)
        self.compose=tk.BooleanVar(value=False);self.layout=tk.StringVar(value='自动')
        self.compose_button=ttk.Checkbutton(self.frame,text='生成多子图拼图（保留独立视图）',variable=self.compose);self.compose_button.grid(row=4,column=0,sticky='w',pady=4)
        self.layout_combo=ttk.Combobox(self.frame,textvariable=self.layout,values=LAYOUTS,state='readonly',width=12);self.layout_combo.grid(row=5,column=0,sticky='ew')
        self.generate_button=ttk.Button(self.frame,text='批量生成视图',command=lambda:app.guard(self.generate),style='Primary.TButton');self.generate_button.grid(row=6,column=0,sticky='ew',pady=6)
        self.note=tk.StringVar(value='切换展示缓存视图；数据变化后自动清理过期视图。')
        ttk.Label(self.frame,textvariable=self.note,style='Muted.TLabel',wraplength=app.px(260)).grid(row=7,column=0,sticky='w')
        self.sync()

    def attach_chart_bar(self,parent):
        app=self.app
        self.bar=ttk.Frame(parent);self.bar.grid(row=0,column=0,sticky='ew',pady=(0,app.px(5)))
        self.bar.columnconfigure(2,weight=1)
        self.previous=ttk.Button(self.bar,text='‹',width=3,command=lambda:self.step(-1));self.previous.grid(row=0,column=0)
        self.page=tk.StringVar(value='单图');ttk.Label(self.bar,textvariable=self.page).grid(row=0,column=1,padx=5)
        self.selected=tk.StringVar();self.selector=ttk.Combobox(self.bar,textvariable=self.selected,state='readonly',width=28);self.selector.grid(row=0,column=2,sticky='ew')
        self.selector.bind('<<ComboboxSelected>>',lambda e:self.show(self.selector.current()))
        self.next=ttk.Button(self.bar,text='›',width=3,command=lambda:self.step(1));self.next.grid(row=0,column=3,padx=4)
        app.add_tooltip(self.previous,'上一缓存视图，无需重新计算图表')
        app.add_tooltip(self.next,'下一缓存视图，无需重新计算图表')
        self.include=tk.BooleanVar()
        self.report_check=ttk.Checkbutton(self.bar,text='固定加入报告',variable=self.include,command=self.pin_report);self.report_check.grid(row=1,column=0,columnspan=3,sticky='w',pady=3)
        app.add_tooltip(self.report_check,'当前图表默认纳入报告；勾选后即使切换到其他视图，该视图仍会加入报告')
        self.delete_button=ttk.Button(self.bar,text='删除视图',command=lambda:app.guard(self.delete));self.delete_button.grid(row=1,column=3)
        self.clear_button=ttk.Button(self.bar,text='清空缓存',command=lambda:app.guard(self.clear));self.clear_button.grid(row=1,column=4,padx=4)
        self.refresh_bar()

    def _refresh_configs(self):
        self.checks.set_fields([c['name'] for c in self.configs],selected=[c['name'] for c in self.configs])
        self.sync()

    def add_spec(self,kind,params,name=None):
        if self.app.session.current is None:raise ValueError('请先导入数据。')
        if len(self.configs)>=MAX_BATCH_VIEWS:raise ValueError('每批最多添加 8 个视图，请先移除不需要的配置。')
        self.source=self.app.session.current;self.serial+=1
        title=name or next((label for label,value in CHART_TYPES.items() if value==kind),kind)
        self.configs.append({'name':f'{self.serial:02d} · {title}','kind':kind,'params':deepcopy(params)})
        self._refresh_configs();self.note.set(f'已添加 {len(self.configs)} 个配置；勾选后批量生成。')
        return self.configs[-1]

    def add_current(self):
        kind=CHART_TYPES[self.app.kind_var.get()]
        if kind=='combo':self.app.open_composite();return
        self.add_spec(kind,self.app.chart_config_snapshot(),self.app.chart_title_var.get().strip() or self.app.kind_var.get())

    def remove_configs(self):
        selected=set(self.checks.selected());self.configs=[c for c in self.configs if c['name'] not in selected];self._refresh_configs()

    def generate(self):
        if self.app.busy:return
        selected=set(self.checks.selected());configs=deepcopy([c for c in self.configs if c['name'] in selected])
        if not configs:raise ValueError('请先添加并勾选至少一个图表配置。')
        frame=self.app.session.current;compose=self.compose.get();layout=self.layout.get()
        # Theme values are plain snapshots; the worker never reads Tk variables.
        colors=dict(self.app.colors);scale=self.app.ui_scale
        def prepare(figure):
            figure.set_dpi(100*scale);figure.patch.set_facecolor(colors['canvas'])
            for text in figure.texts:text.set_color(colors['ink'])
            for axis in figure.axes:
                axis.set_facecolor(colors['surface']);axis.tick_params(colors=colors['ink'])
                for text in (axis.title,axis.xaxis.label,axis.yaxis.label):text.set_color(colors['ink'])
                for spine in axis.spines.values():spine.set_color(colors['border'])
        self.note.set('依次生成视图…可在状态栏取消，不提交未完成的一批。')
        def work():return generate_views(frame,configs,compose=compose,layout=layout,cancelled=self.app.job_cancelled,progress=self.app.job_progress,prepare_figure=prepare)
        def finish(views):
            self.clear(update_status=False);self.source=self.app.session.current;self.views=views
            for view in views:view.figure.dataomni_cached_view=True
            self.show(0);self.note.set(f'已缓存 {len(views)} 个视图（独立图 {len(configs)}'+('＋综合拼图）' if compose else '）'))
            return f'批量生成完成：{len(views)} 个视图；切换使用缓存，可导出、复制或加入报告'
        def failed(exc):self.note.set(str(exc)+'；上一批缓存保留。')
        self.app.run_job('批量生成视图',work,finish,on_error=failed)

    def owns(self,figure):return any(view.figure is figure for view in self.views)

    def show(self,index):
        if self.app.busy or not 0<=index<len(self.views):return
        self.active=index
        self.app._present_chart(self.views[index].figure,select_tab=True)
        self.refresh_bar()

    def step(self,delta):
        if self.views:self.show(((self.active if self.active is not None else 0)+delta)%len(self.views))

    def refresh_bar(self):
        if self.bar is None:return
        self.active=next((i for i,v in enumerate(self.views) if v.figure is self.app.figure),None)
        labels=[v.name for v in self.views];self.selector.configure(values=labels)
        self.selected.set(labels[self.active] if self.active is not None else '单图（未选择缓存视图）')
        self.page.set(f'{self.active+1} / {len(self.views)}' if self.active is not None else f'单图 · 缓存 {len(self.views)}')
        self.include.set(self.views[self.active].report if self.active is not None else False)
        self.sync()

    def pin_report(self):
        if self.active is not None:self.views[self.active].report=self.include.get()

    def delete(self):
        if self.active is None:return
        index=self.active;view=self.views[index]
        self.app._discard_chart();self.views.pop(index);view.figure.clear()
        if self.views:self.show(min(index,len(self.views)-1))
        else:self.refresh_bar()
        self.app.status_var.set('已删除当前视图；其他缓存保留。')

    def clear(self,update_status=True):
        if self.owns(self.app.figure):self.app._discard_chart()
        for view in self.views:view.figure.clear()
        self.views=[];self.active=None
        self.refresh_bar()
        if update_status:self.app.status_var.set('多视图缓存已清空。')

    def invalidate(self):
        if self.source is not None and self.source is not self.app.session.current:
            had_views=bool(self.views);self.clear(update_status=False);self.configs=[];self.source=None;self._refresh_configs()
            if had_views:
                self.note.set('数据已变化，旧视图缓存和配置已清理，请重新生成。')
                self.app.status_var.set('数据已变化，已清理旧视图缓存。')

    def sync(self):
        enabled=self.app.session.current is not None and not self.app.busy
        for widget in (self.add_button,self.all_button,self.remove_button,self.compose_button):widget.configure(state='normal' if enabled else 'disabled')
        self.checks.configure(state='normal' if enabled else 'disabled')
        self.layout_combo.configure(state='readonly' if enabled else 'disabled')
        self.generate_button.configure(state='normal' if enabled and self.configs else 'disabled')
        if self.bar is not None:
            for w in (self.previous,self.next,self.clear_button):w.configure(state='normal' if enabled and self.views else 'disabled')
            self.selector.configure(state='readonly' if enabled and self.views else 'disabled')
            for w in (self.report_check,self.delete_button):w.configure(state='normal' if enabled and self.active is not None else 'disabled')
