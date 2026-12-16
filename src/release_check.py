"""Explicit offline release check, invoked only with --self-test <report.json>."""
from pathlib import Path
import json, sys, tempfile, time, traceback


def run(report):
    report=Path(report).resolve();report.parent.mkdir(parents=True,exist_ok=True)
    out=report.parent;result={'status':'failed','frozen':bool(getattr(sys,'frozen',False)),'checks':[]}
    root=app=None
    try:
        import numpy as np
        import pandas as pd
        from src.version import __version__
        from src.paths import EXAMPLES_DIR,WORDCLOUD_FONT
        from src.core.chart_generator import CHART_TYPES,generate_chart,save_chart
        from src.ui.chart_fields import CATEGORY_X,Y_KINDS
        from src.core.extended_charts import MULTI_KINDS
        from src.core.multifeature_charts import MULTIFEATURE_KINDS
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        result['version']=__version__
        frame=pd.read_csv(EXAMPLES_DIR/'iris.csv');features=list(frame.columns[:4]);category=frame.columns[-1]
        figures=[];chart_paths=[]
        for label,kind in CHART_TYPES.items():
            if kind in MULTIFEATURE_KINDS or kind=='combo':continue
            x=category if kind in CATEGORY_X or kind=='wordcloud' else features[0]
            y=features[1] if kind in Y_KINDS else None
            fig=generate_chart(frame,kind,x,y,features=features,hue=category if kind in {'pairplot','radar'} else None,
                               size=features[2] if kind=='bubble' else None,palette='tab10')
            FigureCanvasAgg(fig).draw();save_chart(fig,out/f'legacy-{kind}.png',dpi=90);fig.clear()
        combo=generate_chart(frame,'combo','',primary=dict(kind='bar',x=category,y=features[0],aggregation='mean'),
                              secondary=dict(kind='line',x=category,y=features[1],aggregation='mean'))
        save_chart(combo,out/'legacy-combo.png',dpi=90);combo.clear()
        result['checks'].append('All legacy chart branches, combo, offline wordcloud font and PNG export')
        for kind in ('multi_box','multi_hist','multi_y','kmeans_eval'):
            fig=generate_chart(frame,kind,category,features=features,hue=category,k_max=5,palette='tab10')
            figures.append(fig)
            for ext in ('png','jpg','svg'):save_chart(fig,out/f'{kind}.{ext}',dpi=130)
            chart_paths.append((kind,out/f'{kind}.png'))
        result['checks'].append('Four new multifeature/evaluation chart branches, PNG/JPG/SVG')
        from src.core.model_trainer import train_clustering,train_regression,train_classification,save_model,load_model,predict_new_data
        cluster=train_clustering(frame,features,k=3,max_k=5)
        assert len(cluster.figures['肘部法则 + 轮廓系数'].axes)==2
        for algorithm in ('线性回归','随机森林回归'):
            regression=train_regression(frame,features[0],features[1:],algorithm)
            p=save_model(regression,out/f'{algorithm}.pkl')
            predicted=predict_new_data(load_model(p),frame.head(4));assert len(predicted)==4 and 'Prediction' in predicted
            for fig in regression.figures.values():fig.clear()
        for algorithm in ('逻辑回归','随机森林分类'):
            classifier=train_classification(frame,category,features,algorithm)
            assert not classifier.metrics.empty
            for fig in classifier.figures.values():fig.clear()
        result['checks'].append('Five model algorithms, offline save/load/predict, retained elbow and dual axes')
        from src.core.data_session import DataSession
        from src.core.report_exporter import ReportExporter
        session=DataSession();session.load(frame,'Iris')
        exporter=ReportExporter(session,chart_paths=chart_paths,model_result=cluster)
        for ext in ('docx','md'):assert exporter.export(out/f'analysis-report.{ext}').is_file()
        from src.core.file_converter import export_data,read_file
        for ext in ('csv','xlsx'):
            path=out/f'data.{ext}';export_data(frame,path);assert read_file(path).shape==frame.shape
        import sqlite3
        from src.core.db_connector import DatabaseConnector
        with sqlite3.connect(out/'example.sqlite') as con:frame.to_sql('Iris',con,index=False,if_exists='replace')
        connector=DatabaseConnector(path=out/'example.sqlite');assert connector.read_table('Iris').shape==frame.shape
        result['checks'].append('Word/Markdown with four charts, CSV/Excel, actual readonly SQLite import')
        from src.core.chart_generator import generate_interactive_dashboard
        dashboard=generate_interactive_dashboard(frame,dict(features=features,category=category,open_browser=False,output=str(out/'dashboard.html')))
        assert '多特征分类分面直方图' in dashboard.read_text(encoding='utf-8')
        result['checks'].append('Offline Plotly.js and multifeature HTML dashboard')
        import tkinter as tk
        from unittest.mock import patch
        from src.ui.main_gui import DataOmniApp
        from src.ui.ui_theme import THEMES,LAYOUTS
        from src.core.multi_views import ViewResult
        with patch('src.ui.ui_theme.preference_path',return_value=out/'isolated-preferences.json'):
            root=tk.Tk();app=DataOmniApp(root,ui_scale=1);errors=[]
            root.report_callback_exception=lambda *a:errors.append(str(a))
            root.update();assert root.state()=='zoomed'
            app._loaded(frame,'Iris');root.update();source=app.session.current
            def wait():
                deadline=time.monotonic()+90
                while app.busy or app._retired_jobs:
                    root.update();time.sleep(.01);assert time.monotonic()<deadline
                root.update()
            for kind in ('multi_box','multi_hist','multi_y','kmeans_eval'):
                app.multi_views.add_spec(kind,dict(x=category,features=features,hue=category,k_max=5))
            app.multi_views.compose.set(True);app.multi_views.layout.set('自动');app.multi_views.generate();wait()
            assert len(app.multi_views.views)==5
            identity=[id(v.figure) for v in app.multi_views.views]
            for layout in LAYOUTS:
                for theme in THEMES:
                    app.set_layout(layout);app.set_theme(theme);app.multi_views.show(3);root.update()
                    assert app.session.current is source
                    assert [id(v.figure) for v in app.multi_views.views]==identity
            app.multi_views.include.set(True);app.multi_views.pin_report()
            app.model_panel._show_result(cluster);app.model_panel.figure_var.set('肘部法则 + 轮廓系数');app.model_panel._show_figure()
            app.model_panel.cache_current_figure();root.update();assert len(app.multi_views.views)==6
            assert app.multi_views.views[-1].figure is not app.model_panel.figure
            import threading
            gate=threading.Event();old=app.session.current
            app.run_job('取消自检',lambda:gate.wait(3),lambda _:(_ for _ in ()).throw(AssertionError('cancelled callback')))
            app.cancel_task();gate.set();wait();assert app.session.current is old
            app._loaded(pd.concat([frame]*15,ignore_index=True),'large');wait()
            app.preview_range_var.set('全部');root.update();app.preview_navigation.turn(1);root.update()
            assert len(app.data_tree.get_children())<=1000 and not app.multi_views.views
            assert app.file_drop.registered
            app._focus_search();root.update();assert app.root.bind('<Control-f>')
            app.open_database();assert app.database_dialog.database_combo.winfo_class()=='TCombobox';app.database_dialog.close()
            assert not errors,errors
            app.close(force=True);app=root=None
        result['checks'].append('Frozen UI: maximized, 3x6 matrix, 4-view batch+grid, Figure identity, model cache copy/report, cancel, pagination >1000, Ctrl+F, OLE registration, database dialog')
        for fig in figures:fig.clear()
        result['historical_456_suite']='Unavailable: explicitly deleted by user during prior cleanup; not rerun or counted'
        result['status']='ok';return 0
    except Exception:
        result['error']=traceback.format_exc();return 1
    finally:
        if app is not None:app.close(force=True)
        elif root is not None:root.destroy()
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
