"""Paging and stable positional sorting; the analysis DataFrame is never sorted in place."""
import math
import tkinter as tk
from tkinter import ttk
import numpy as np
from src.ui.field_selectors import CheckFieldList
from src.ui.data_preview import preview_limit


class PreviewNavigation:
    def __init__(self,app,parent):
        self.app=app;self.source=None;self.order=None;self.sort_column=None;self.ascending=True
        self.page=0;self.hidden=set();self.dataset=None
        self.pending_sort=None
        self.fit_pending=None;self.base_widths={}
        app.data_tree.bind('<Configure>',lambda e:self.schedule_fit(),add=True)
        self.page_var=tk.StringVar(value='1');self.message=tk.StringVar(value='第 1 / 1 页')
        self.bar=ttk.Frame(parent); self.bar.grid(row=4,column=0,columnspan=2,sticky='ew',pady=(app.px(5),0))
        self.previous=ttk.Button(self.bar,text='上一页',command=lambda:self.turn(-1)); self.previous.grid(row=0,column=0)
        ttk.Label(self.bar,textvariable=self.message).grid(row=0,column=1,padx=app.px(6))
        self.next=ttk.Button(self.bar,text='下一页',command=lambda:self.turn(1)); self.next.grid(row=0,column=2)
        self.entry=ttk.Entry(self.bar,textvariable=self.page_var,width=5);self.entry.grid(row=0,column=3,padx=app.px(5))
        self.entry.bind('<Return>',lambda e:app.guard(self.jump))
        ttk.Button(self.bar,text='跳转',command=lambda:app.guard(self.jump)).grid(row=0,column=4)
        self.columns_button=ttk.Button(self.bar,text='列显隐',command=self.open_columns);self.columns_button.grid(row=0,column=5,padx=app.px(5))

    def ensure(self):
        frame=self.app.session.current
        if self.source is not frame:
            self.source=frame;self.order=np.arange(len(frame));self.sort_column=None;self.page=0
        if self.dataset is not self.app.session.original:
            self.dataset=self.app.session.original;self.hidden.clear()
        self.hidden.intersection_update(frame.columns)

    def render(self):
        self.ensure();app=self.app
        limit=preview_limit(app.preview_range_var.get(),app.preview_custom_var.get())
        pages=max(1,math.ceil(len(self.order)/limit));self.page=max(0,min(self.page,pages-1))
        start=self.page*limit;positions=self.order[start:start+limit]
        app._fill_tree(app.data_tree,self.source.iloc[positions],source_start=start,source_positions=positions)
        self.base_widths={c:int(app.data_tree.column(c,'width')) for c in app.data_tree['columns']}
        self.decorate()
        app._preview_window=(start,start+len(positions))
        self.message.set(f'第 {self.page+1} / {pages} 页 · 每页 {limit} 行');self.page_var.set(str(self.page+1))
        if hasattr(app,'mark_workspace_tabs'):app.mark_workspace_tabs(app.preview_tabs)
        self.previous.configure(state='normal' if self.page>0 and not app.busy else 'disabled')
        self.next.configure(state='normal' if self.page+1<pages and not app.busy else 'disabled')
        app.preview_tabs.tab(app.preview_data_tab,text='数据表 · '+app.preview_range_var.get())
        self.mark_search()
        if hasattr(app,'status_var'):
            app.status_var.set(f'预览 {start+1:,}–{start+len(positions):,} / {len(self.source):,} 行；每页最多 1000 行，分析/导出使用当前完整数据')

    def decorate(self):
        app=self.app;frame=app.session.current
        for i,c in enumerate(frame):
            suffix=(' ▲' if self.ascending else ' ▼') if c==self.sort_column else ''
            app.data_tree.heading(f'c{i}',text=str(c)+suffix,command=lambda col=c:self.request_sort(col))
        visible=[f'c{i}' for i,c in enumerate(frame) if c not in self.hidden]
        app.data_tree.configure(displaycolumns=visible)
        app.data_tree.refresh_guides()
        self.schedule_fit()

    def schedule_fit(self):
        if self.fit_pending is None:self.fit_pending=self.app.root.after_idle(self.fit_columns)

    def fit_columns(self):
        self.fit_pending=None
        tree=self.app.data_tree
        if not tree.winfo_exists() or self.app.session.current is None:return
        visible=list(tree['displaycolumns'])
        if visible==['#all']:visible=list(tree['columns'])
        names={f'c{i}':c for i,c in enumerate(self.app.session.current)}
        manual=self.app.preview_interactions.widths
        autos=[c for c in visible if names.get(c) not in manual]
        fixed=sum(int(manual[names[c]]) for c in visible if names.get(c) in manual)
        natural=sum(self.base_widths.get(c,self.app.px(130)) for c in autos)
        extra=max(0,tree.winfo_width()-4-fixed-natural)
        for i,c in enumerate(autos):
            width=self.base_widths.get(c,self.app.px(130))+extra//len(autos)+(1 if i<extra%len(autos) else 0)
            tree.column(c,width=width,stretch=True)
        tree.refresh_guides()

    def request_sort(self,column):
        # Leave the native double-click interval available to manual header rename.
        self.cancel_pending_sort()
        source=self.app.session.current
        def invoke():
            self.pending_sort=None
            if self.app.session.current is source:self.app.guard(lambda:self.sort(column))
        self.pending_sort=self.app.root.after(450,invoke)

    def cancel_pending_sort(self):
        if self.pending_sort is not None:
            self.app.root.after_cancel(self.pending_sort);self.pending_sort=None

    def dispose(self):
        self.cancel_pending_sort()
        if self.fit_pending is not None:
            self.app.root.after_cancel(self.fit_pending);self.fit_pending=None

    def sort(self,column):
        self.ensure();ascending=not self.ascending if self.sort_column==column else True
        frame=self.source;positions=np.arange(len(frame))
        def work():
            from pandas import Series
            values=frame[column].reset_index(drop=True)
            try:return values.sort_values(ascending=ascending,kind='stable',na_position='last').index.to_numpy()
            except TypeError:return values.astype('string').sort_values(ascending=ascending,kind='stable',na_position='last').index.to_numpy()
        def success(order):
            self.order=order;self.sort_column=column;self.ascending=ascending;self.render()
            return f'预览已按 {column} '+('升序' if ascending else '降序')+'排列；分析数据顺序保留'
        self.app.run_job('表头排序',work,success)

    def turn(self,delta):
        if self.app.busy:return
        self.page+=delta;self.app.guard(self.render)

    def jump(self):
        if self.app.busy:return
        try: page=int(self.page_var.get())
        except ValueError as exc:raise ValueError('页码必须是正整数。') from exc
        if page<1:raise ValueError('页码必须是正整数。')
        self.page=page-1;self.render()

    def mark_search(self):
        hits=set(self.app._search_positions)
        tree=self.app.data_tree
        tree.tag_configure('match',background=self.app.colors['brand'],foreground=self.app.colors['selection_fg'])
        for item,position in self.app.preview_interactions.row_positions.items():
            if position in hits:tree.item(item,tags=('match',))

    def show_match(self,position):
        self.ensure();limit=preview_limit(self.app.preview_range_var.get(),self.app.preview_custom_var.get())
        offset=int(np.flatnonzero(self.order==position)[0]);self.page=offset//limit;self.render()
        tree=self.app.data_tree
        item=next(item for item,p in self.app.preview_interactions.row_positions.items() if p==position)
        tree.selection_set(item);tree.focus(item);tree.see(item)

    def open_columns(self):
        app=self.app
        if app.session.current is None or app.busy:return
        win=tk.Toplevel(app.root);win.title('列显隐 · 仅影响预览');win.transient(app.root)
        panel=ttk.Frame(win,padding=16);panel.grid(sticky='nsew')
        ttk.Label(panel,text='勾选要显示的列；隐藏列仍参与分析、搜索和完整数据导出。',wraplength=400).grid(row=0,column=0,columnspan=2)
        fields=CheckFieldList(panel,app,height=260);fields.grid(row=1,column=0,columnspan=2,sticky='ew')
        fields.set_fields(list(app.session.current),selected=[c for c in app.session.current if c not in self.hidden])
        ttk.Button(panel,text='全选',command=fields.select_all).grid(row=2,column=0,sticky='w')
        def apply():
            selected=fields.selected()
            if not selected:app.error(ValueError('请至少显示一列。'));return
            self.hidden=set(app.session.current)-set(selected);self.decorate();win.destroy()
        ttk.Button(panel,text='应用',command=apply,style='Primary.TButton').grid(row=2,column=1,sticky='e')
        app._apply_native_theme(win);self.column_window=win
