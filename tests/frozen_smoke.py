"""源码和冻结 EXE 共用的离线验收入口；输出仅写到调用方指定目录。"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import threading
import traceback


def run(report: Path) -> int:
    report = report.resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    result = {"status": "failed", "frozen": bool(getattr(sys, "frozen", False)), "checks": []}
    root = app = None
    try:
        import tkinter as tk
        import pandas as pd
        from src.ui.main_gui import DataOmniApp, ROOT
        from src.core.file_converter import read_file, read_text, export_data
        from src.core.chart_generator import generate_chart, save_chart
        import src.core.data_cleaner as cleaner
        from src.core.model_trainer import train_regression, train_classification, train_clustering, export_metrics, export_predictions
        from src.core.optimization_support import export_operation_log
        from src.ui.ui_theme import THEMES, save_theme, load_theme
        from src.version import __version__

        result["version"] = __version__
        from src.paths import EXAMPLES_DIR, ASSETS_DIR
        import importlib.util
        assert not (ASSETS_DIR / "stardict.db").exists()
        assert importlib.util.find_spec("src.core.header_translator") is None
        assert importlib.util.find_spec("src.core.stardict_dictionary") is None
        result["checks"].append("no automatic header translator or StarDict database bundled")
        data = read_file(EXAMPLES_DIR / "iris.csv")
        assert len(data) == 150 and len(data.columns) == 5
        out = report.parent
        export_data(data, out / "data.xlsx")
        assert read_file(out / "data.xlsx").shape == data.shape
        export_data(data, out / "data.csv")
        source = out / "data.txt"
        data.to_csv(source, sep=";", index=False, encoding="gbk")
        assert read_text(source).shape == data.shape
        result["checks"].append("bundled sample / CSV / Excel / GBK TXT")

        root = tk.Tk()
        app = DataOmniApp(root)
        root.update()
        assert root.state()=="zoomed"
        app._loaded(data, "frozen smoke")
        app.session.commit(cleaner.remove_duplicates(data), "smoke deduplicate", operation_type="重复值去重")
        app.refresh()
        assert app.quality_compare_tree.get_children()
        export_operation_log(app.session.operation_records, out / "operations.csv")
        app.session.undo()
        app.refresh()
        for key in THEMES:
            app.set_theme(key)
            root.update()
        prefs = out / "theme" / "preferences.json"
        save_theme("ibm_dark", prefs)
        assert load_theme(prefs) == "ibm_dark"
        app.set_theme("ibm_light")
        result["checks"].append("Tk / four themes / preview / clean / undo / quality / log")

        x, y = list(data.columns)[:2]
        for kind in ("饼图", "柱状图", "直方图", "箱线图", "散点图"):
            app.kind_var.set(kind)
            app.x_var.set(x)
            app.y_var.set(y)
            app.draw_chart()
            root.update()
            assert app.figure is not None
            save_chart(app.figure, out / f"{kind}.png")
        result["checks"].append("five charts / TkAgg / PNG")

        # 验证自定义改名、新图与自定义颜色可导出。
        advanced = pd.DataFrame({"age": [20., 25., 32., 39., 45., 51.],
                                 "income": [3., 4., 5., 6., 7., 9.],
                                 "population": [10., 25., 50., 30., 60., 80.],
                                 "category": ["A", "A", "A", "B", "B", "B"]})
        from src.core.data_session import DataSession
        local_session = DataSession()
        local_session.load(advanced, "P3-1")
        mapping = local_session.rename_headers({"age": "年龄", "income": "收入", "population": "人口", "category": "类别"})
        assert mapping["age"] == "年龄" and mapping["income"] == "收入"
        for kind in ("violin", "bubble"):
            figure = generate_chart(local_session.current, kind,
                                    mapping["category"] if kind == "violin" else mapping["age"], mapping["income"],
                                    size=mapping["population"] if kind == "bubble" else None,
                                    hue=mapping["category"] if kind == "bubble" else None,
                                    colors=["#0f62fe", "#ff832b"])
            for suffix in ("png", "jpg", "svg"):
                save_chart(figure, out / f"p3-{kind}.{suffix}")
        result["checks"].append("manual headers / restore originals / violin / bubble / custom colors / PNG-JPG-SVG")

        # 0.3.0：实际冻结环境覆盖每个新增绘图分支及复选/表头交互，不只验证导入。
        from src.core.chart_generator import CHART_TYPES
        from src.ui.field_selectors import CheckFieldList
        from src.ui.chart_fields import CATEGORY_X, Y_KINDS, OPTIONAL_Y, HUE_KINDS
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        extended_data = advanced.assign(score=[1., 3., 2., 5., 4., 6.])
        old_kinds = {"pie", "bar", "hist", "box", "scatter", "violin", "bubble"}
        for label, kind in CHART_TYPES.items():
            if kind in old_kinds | {"wordcloud", "combo"}: continue
            figure = generate_chart(extended_data, kind, "category" if kind in CATEGORY_X else "age",
                                    "income" if kind in Y_KINDS else None,
                                    features=["age", "income", "score"],
                                    colors=["#0f62fe", "#ff832b"], aggregation="sum")
            FigureCanvasAgg(figure).draw()
            save_chart(figure, out / f"v030-{kind}.png", dpi=80)
            figure.clear()
        assert isinstance(app.model_panel.features, CheckFieldList)
        app.kind_var.set("饼图")
        assert x in app.x_combo.reasons
        app.model_panel.target_var.set(data.columns[-1])
        app.model_panel._select_all()
        assert data.columns[-1] not in app.model_panel.features.selected()
        saved_values = local_session.current.copy()
        local_session.rename_headers({mapping["age"]: "自定义年龄"})
        local_session.restore_headers()
        assert "age" in local_session.current and len(local_session.current) == len(saved_values)
        local_session.undo()
        assert "自定义年龄" in local_session.current
        result["checks"].append("24 chart types / multifeature checkboxes / disabled fields / custom-restore-undo headers")
        # 切图类型会安排防抖预览；先完成当前图，后续视图保留断言才有稳定的基线。
        app.draw_chart()
        root.update()

        features = list(data.columns[:-1])
        target = data.columns[-1]
        models = [train_regression(data, y, [x], algorithm) for algorithm in ("线性回归", "随机森林回归")]
        models.extend(train_classification(data, target, features, algorithm) for algorithm in ("逻辑回归", "随机森林分类"))
        models.append(train_clustering(data, features, 3))
        for i, model in enumerate(models):
            export_metrics(model, out / f"metrics-{i}.csv")
            export_predictions(model, out / f"predictions-{i}.xlsx")
            assert model.figures
        result["checks"].append("five algorithms / metrics / predictions / XLSX")
        # 0.6.0：通过真实按钮后台生成画像，复用原图表导出与报告接口。
        import numpy as np
        from src.core.model_trainer import export_figures
        from src.core.report_exporter import ReportExporter
        from docx import Document
        from PIL import ImageGrab
        panel = app.model_panel
        app.tabs.select(app.model_tab)
        root.state("normal")
        root.geometry(f"{app.px(1440)}x{app.px(900)}")
        panel.task_var.set("聚类")
        cluster = models[-1]
        original_predictions = cluster.predictions.copy(deep=True)
        original_metrics = cluster.metrics.copy(deep=True)
        panel._show_result(cluster)
        panel.profile_button.invoke()
        deadline = time.monotonic()+30
        while app.busy and time.monotonic()<deadline:
            root.update(); time.sleep(.01)
        assert not app.busy and panel.figure_var.get() == "群体画像雷达图"
        profile = cluster.cluster_profile
        assert profile.means.shape == (3, 4) and int(profile.counts.sum()) == 150
        assert np.isfinite(profile.normalized.to_numpy()).all()
        assert profile.normalized.ge(0).all().all() and profile.normalized.le(1).all().all()
        assert len(panel.figure.axes[0].lines) == 3 and len(cluster.figures) == 3
        assert cluster.predictions.equals(original_predictions) and cluster.metrics.equals(original_metrics)
        for line in panel.figure.axes[0].lines:
            assert line.get_ydata()[0] == line.get_ydata()[-1]
        for ext in ("png", "jpg", "svg"):
            paths = export_figures(cluster, out / ("cluster-profile-"+ext), ext)
            assert len(paths) == 3 and all(path.stat().st_size > 1000 for path in paths)
        profile.means.to_csv(out / "cluster-means.csv", encoding="utf-8-sig")
        profile.normalized.to_csv(out / "cluster-normalized.csv", encoding="utf-8-sig")
        radar_path = out / "cluster-profile-png" / "群体画像雷达图.png"
        radar_report = ReportExporter(app.session, chart_paths=[radar_path], model_result=cluster)
        assert len(Document(radar_report.export(out / "cluster-profile.docx")).inline_shapes) == 1
        assert "K-Means" in radar_report.export(out / "cluster-profile.md").read_text(encoding="utf-8")
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(out / "cluster-profile-ui.png")
        result["cluster_profile"] = {"clusters": 3, "numeric_features": list(profile.means),
                                     "counts": profile.counts.tolist(), "image": str(radar_path),
                                     "normalization": "raw cluster means, then per-feature Min-Max"}
        result["checks"].append("cluster profile / async Tk button / means-before-MinMax / three closed radar lines / PNG-JPG-SVG-DOCX-MD")
        panel.task_var.set("分类")
        # 0.4.0 批量对比复用同一划分与原导出接口；更新检查通过本地模拟清单验收。
        from src.core.model_trainer import train_models
        from unittest.mock import patch
        from tests.update_fixtures import release_response
        from src.core import updater
        from src.version import RELEASE_NOTES, DOWNLOAD_URL, RELEASE_DATE
        comparison = train_models(data, target, features, ["逻辑回归", "随机森林分类"], "分类")
        assert len(comparison.metrics) == 2
        assert comparison.models["逻辑回归"].predictions["当前数据行号"].tolist() == comparison.models["随机森林分类"].predictions["当前数据行号"].tolist()
        export_metrics(comparison, out / "comparison.xlsx")
        export_predictions(comparison, out / "comparison-predictions.csv")
        app.model_panel.mode_var.set("多模型对比")
        app.model_panel._show_result(comparison)
        root.update()
        assert len(app.model_panel.metric_tree.get_children()) == 2
        assert app.model_panel.algorithm_checks.winfo_exists()
        for name, fig in comparison.figures.items():
            save_chart(fig, out / f"{name}.svg")
        app.open_settings()
        payload = json.dumps({"version": __version__, "release_notes": RELEASE_NOTES, "download_url": DOWNLOAD_URL, "update_time": RELEASE_DATE}).encode()
        with patch("src.core.updater.requests.Session.get", return_value=release_response(payload)):
            app.settings_frame.check_updates()
            deadline = time.monotonic()+10
            while app.settings_frame.checking and time.monotonic() < deadline:
                root.update(); time.sleep(.01)
        assert app.settings_frame.update_message.get() == f"当前已是最新版本 (v{__version__})"
        with patch("src.core.updater.requests.Session.get", side_effect=TimeoutError("offline smoke")):
            assert updater.check_update_status().status == "error"
        app.settings_frame.back()
        app.model_panel.mode_var.set("单模型训练")
        result["checks"].append("regression-compatible multi-model table / identical split / XLSX-CSV-SVG / precise latest-error statuses")
        # 设置必须是主窗口内的视图；预览与返回不能重建工作台的会话/画布。
        saved_frame, saved_figure, saved_canvas = app.session.current, app.figure, app.canvas
        original_theme = app.theme_key
        app.open_settings()
        root.update()
        assert app.current_view == "settings"
        assert not any(isinstance(child, tk.Toplevel) for child in root.winfo_children())
        assert not hasattr(app.settings_frame, "dictionary_path")
        app.settings_frame.selected.set("ibm_dark")
        app.settings_frame.preview()
        root.update()
        app.settings_frame.back()
        root.update()
        assert app.current_view == "workbench" and app.theme_key == original_theme
        assert app.session.current is saved_frame and app.figure is saved_figure and app.canvas is saved_canvas
        result["checks"].append("stacked settings / dictionary-free / theme preview rollback / workbench state retained")
        app.open_help()
        root.update()
        assert app.current_view == "help" and len(app.help_frame.cards) == 5
        assert not any(isinstance(child, tk.Toplevel) for child in root.winfo_children())
        app.help_frame.back_button.invoke()
        root.update()
        assert app.session.current is saved_frame and app.figure is saved_figure and app.canvas is saved_canvas
        app.open_help()
        app.help_frame.demo_button.invoke()
        root.update()
        assert app.help_frame.confirming and app.session.current is saved_frame
        app.help_frame.confirm_button.invoke()
        deadline = time.monotonic()+20
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(.01)
        assert not app.busy and app.current_view == "workbench"
        assert app.session.current.shape == (150, 5) and "生成图表" in app.guide_var.get()
        app.draw_chart()
        root.update()
        assert app.figure is not None
        assert all(tip.delay == 500 for tip in app.tooltips)
        assert app.toolbar.dataomni_tooltips
        result["checks"].append("stacked help / retained analysis / inline sample confirmation / asynchronous Iris guide / drawable violin / Chinese 500ms tooltips")
        from src.core.report_exporter import ReportExporter, ReportChart
        from docx import Document
        exporter = ReportExporter(app.session, chart_paths=[ReportChart("基础图表", out / "散点图.png")], model_result=models[2])
        report_word = exporter.export(out / "analysis-report.docx")
        report_md = exporter.export(out / "analysis-report.md")
        assert len(Document(report_word).inline_shapes) == 1
        assert "逻辑回归" in report_md.read_text(encoding="utf-8")
        assert list(out.glob("analysis-report_assets_*/chart_01.png"))
        result["checks"].append("report DOCX template / embedded PNG / model metrics / Markdown relative assets")
        # 0.5.0 隔离冻结词云：仅使用包内字体和 jieba 词典，不依赖系统中文字体/Python。
        from src.paths import WORDCLOUD_FONT
        import jieba
        # 使用本次自检的独立缓存，避免本机已有 jieba.cache 掩盖漏打词典资源。
        cache_dir = out / "jieba-cache"
        cache_dir.mkdir(exist_ok=True)
        jieba.dt.tmp_dir = str(cache_dir)
        jieba.dt.cache_file = "frozen-only.cache"
        assert (Path(jieba.__file__).parent / "dict.txt").is_file()
        assert WORDCLOUD_FONT.is_file()
        if getattr(sys, "frozen", False):
            assert Path(sys._MEIPASS) in WORDCLOUD_FONT.parents
        text_data = read_file(EXAMPLES_DIR / "text_reviews.csv")
        app._loaded(text_data, "内置中文教学文本")
        app.kind_var.set("词云图 (Word Cloud)")
        app.text_var.set("评价文本")
        app.max_words_var.set("80")
        app.chart_palette_var.set("viridis")
        app.draw_chart()
        deadline = time.monotonic()+30
        while app.busy and time.monotonic()<deadline:
            root.update(); time.sleep(.01)
        assert not app.busy and app.text_analysis is not None
        assert (cache_dir / "frozen-only.cache").is_file()
        assert any(any("\u4e00" <= c <= "\u9fff" for c in word) for word in app.text_analysis.frequencies)
        assert app.frequency_tree.get_children()
        save_chart(app.figure, out / "frozen-wordcloud.png")
        save_chart(app.figure, out / "frozen-wordcloud.svg")
        export_data(app.text_analysis.table(), out / "frozen-frequencies.csv")
        word_report = ReportExporter(app.session, chart_paths=[out / "frozen-wordcloud.png"]).export(out / "wordcloud-report.docx")
        assert len(Document(word_report).inline_shapes)==1
        result["checks"].append("Chinese wordcloud / bundled Noto glyphs + jieba dictionary / async UI / frequencies / PNG-SVG-DOCX")
        result["wordcloud"] = {"font": str(WORDCLOUD_FONT), "unique_words": len(app.text_analysis.frequencies),
                               "image": str(out / "frozen-wordcloud.png"), "system_fonts_required": False}
        # 0.8.0：实际包内 missingno、全量建议/单步撤销及延迟启动通知，全部离线。
        from src.ui.ui_theme import load_preferences
        from src.core.updater import UpdateInfo
        import missingno
        missing_data = data.copy(deep=True)
        missing_data.iloc[::7, 0] = np.nan
        missing_data.iloc[::10, -1] = None
        missing_data["高缺失演示列"] = np.nan
        missing_data.loc[:9, "高缺失演示列"] = np.arange(10.)
        app._loaded(missing_data, "Iris 教学缺失注入")
        root.state("normal")
        root.geometry(f"{app.px(1440)}x{app.px(900)}")
        app.left_notebook.select(app.clean_tab)
        app.diagnose_button.invoke()
        deadline = time.monotonic()+30
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        panel = app.missing_panel
        assert not app.busy and panel.figure is not None
        assert app.session.current.equals(missing_data)
        assert panel.plan.set_index("字段").loc["高缺失演示列", "策略"] == "drop_column"
        for ext in ("png", "jpg", "svg"):
            save_chart(panel.figure, out / ("frozen-missing."+ext))
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(out / "missing-diagnosis-ui.png")
        missing_report = ReportExporter(app.session, chart_paths=[out / "frozen-missing.png"]).export(out / "missing-report.docx")
        assert len(Document(missing_report).inline_shapes) == 1
        panel.apply_button.invoke()
        deadline = time.monotonic()+30
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        assert not app.busy and "高缺失演示列" not in app.session.current
        assert app.session.current.isna().sum().sum() == 0
        assert len(app.session.operation_records) == 1
        app.undo()
        assert app.session.current.equals(missing_data) and panel.figure is None
        result["checks"].append("missingno bundled matrix / PNG-JPG-SVG-DOCX / recommendations / atomic adopt / single undo")
        result["missing_diagnosis"] = {"missingno": missingno.__version__, "rows": len(missing_data),
                                       "source_missing": int(missing_data.isna().sum().sum()), "after_adopt_missing": 0}
        update_info = UpdateInfo("1.1.0", "离线启动通知测试", DOWNLOAD_URL, RELEASE_DATE)
        app.preferences.update(auto_check_updates=True, notify_updates=True)
        with patch("src.core.updater.check_for_update", return_value=update_info) as check:
            started = time.monotonic()
            app.start_update_check();app.start_update_check()
            deadline = time.monotonic()+10
            while app.update_notice is None and time.monotonic()<deadline:
                root.update();time.sleep(.01)
            assert app.update_notice is not None and check.call_count == 1
            assert time.monotonic()-started >= 1.95
            ImageGrab.grab(window=app.update_notice.winfo_id()).save(out / "startup-update-notification.png")
        prefs = out / "update-prefs" / "preferences.json"
        with patch("src.ui.ui_theme.preference_path", return_value=prefs):
            app.open_settings()
            app.settings_frame.notify_updates.set(False)
            app.settings_frame.save()
            assert not load_preferences(prefs)["notify_updates"]
            app.close()
            root = tk.Tk()
            app = DataOmniApp(root)
            with patch("src.core.updater.check_for_update", return_value=update_info) as check:
                app.start_update_check()
                deadline = time.monotonic()+10
                while app.available_update is None and time.monotonic()<deadline:
                    root.update();time.sleep(.01)
                assert app.available_update == update_info and check.call_count == 1
                assert app.update_notice is None and app.update_badge.winfo_ismapped()
                app.open_settings()
                assert not app.settings_frame.notify_updates.get()
                root.update()
                ImageGrab.grab(window=root.winfo_id()).save(out / "startup-notification-off.png")
        result["checks"].append("2-second single startup check / offline new-version popup / saved notification off / fresh-app badge only")
        result["startup_notifications"] = {"delay_ms": 2000, "one_check_each_start": True,
                                            "popup_when_enabled": True, "popup_when_disabled": False,
                                            "fixture_version": "1.1.0", "network_used": False}
        app.settings_frame.back()
        # 0.9.0：从真实 CSV/XLSX 通过批量按钮/配置窗口走完三种合并。
        from src.core.file_converter import batch_import_and_merge
        batch_a = out / "batch-a.csv"
        batch_b = out / "batch-b.xlsx"
        a_data = pd.DataFrame({"编号": range(1, 9), "名称": [f"记录{i}" for i in range(1, 9)], "数量": range(10, 18)})
        b_data = pd.DataFrame({"编号": range(9, 17), "名称": [f"记录{i}" for i in range(9, 17)], "金额": range(20, 28)})
        export_data(a_data, batch_a); export_data(b_data, batch_b)
        def batch_dialog():
            with patch("src.ui.main_gui.filedialog.askopenfilenames", return_value=(str(batch_a), str(batch_b))):
                app.batch_import_button.invoke()
                deadline = time.monotonic()+20
                while app.busy and time.monotonic()<deadline:
                    root.update();time.sleep(.01)
            assert not app.busy and app.batch_dialog is not None
            dialog = app.batch_dialog
            dialog.replace_confirm.set(True);dialog.sync()
            return dialog
        root.state("normal")
        root.geometry(f"{app.px(1440)}x{app.px(900)}")
        app.left_notebook.select(app.import_tab)
        dialog = batch_dialog()
        root.update()
        ImageGrab.grab(window=dialog.win.winfo_id()).save(out / "batch-config.png")
        dialog.confirm_button.invoke()
        deadline = time.monotonic()+20
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        assert app.session.current.shape == (16, 4) and app.batch_dialog is None
        assert app.session.current["编号"].tolist() == list(range(1, 17))
        assert len(app.data_tree.get_children()) == 10
        assert "16 行 × 4 列" in app.status_var.get() and "表头不一致" in app.status_var.get()
        export_data(app.session.current, out / "batch-concat.xlsx")
        export_operation_log(app.session.operation_records, out / "batch-operations.csv")
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(out / "batch-concat-ui.png")
        # 唯一键有匹配及两侧未匹配，outer 必须保留 1..12 的键及全部原数值。
        export_data(b_data.assign(编号=range(5, 13)), batch_b)
        batch_bytes = [path.read_bytes() for path in (batch_a, batch_b)]
        dialog = batch_dialog();dialog.mode.set("横向连接（左右拼）")
        dialog.key.set("编号");dialog.confirm_button.invoke()
        deadline = time.monotonic()+20
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        merged = app.session.current
        assert merged.shape == (12, 5) and merged["编号"].tolist() == list(range(1, 13))
        assert merged.loc[4, "数量"] == 14 and merged.loc[4, "金额"] == 20
        assert merged.loc[0, "名称__文件1"] == "记录1" and merged.loc[11, "名称__文件2"] == "记录16"
        export_data(merged, out / "batch-key.csv")
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(out / "batch-key-ui.png")
        indexed = batch_import_and_merge([batch_a, batch_b], "merge", use_index=True)
        assert indexed.shape == (8, 6)
        assert indexed["编号__文件1"].tolist() == list(range(1, 9))
        assert indexed["编号__文件2"].tolist() == list(range(5, 13))
        assert [path.read_bytes() for path in (batch_a, batch_b)] == batch_bytes
        batch_report = ReportExporter(app.session, model_result=None).export(out / "batch-report.md")
        assert "批量导入与合并" in batch_report.read_text(encoding="utf-8")
        result["checks"].append("batch CSV-XLSX / real config + async button / 16x4 concat + missing alignment / 12x5 key outer / positional join / operation log + report")
        result["batch_import"] = {"concat_shape": [16,4], "key_shape": [12,5], "index_shape": [8,6],
                                  "full_key_range_preserved": True, "files_unmodified": True}
        # 1.0.0：实际冻结 SQLAlchemy/SQLite 数据读取；MySQL 只验证包内驱动/认证与引擎配置。
        import sqlite3
        from contextlib import closing
        import hashlib
        import importlib.metadata
        from src.core.db_connector import DatabaseConnector, DatabaseConnectionError
        from cryptography.hazmat.primitives.asymmetric import rsa
        import pymysql._auth
        assert pymysql._auth._have_cryptography
        private_key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        assert private_key.key_size == 2048
        mysql_connector = DatabaseConnector("mysql",user="offline_test",password="offline_fixture_only",database="offline_fixture")
        mysql_engine = mysql_connector._make_engine()
        assert mysql_engine.dialect.name == "mysql" and mysql_engine.dialect.driver == "pymysql"
        mysql_engine.dispose();mysql_connector.clear_credentials()
        db_path = out / "frozen-import.sqlite"
        db_data = pd.DataFrame({"编号":range(1,17),"名称":[f"教学记录{i}" for i in range(1,17)],"数值":[i*2.5 for i in range(1,17)]})
        with closing(sqlite3.connect(db_path)) as con, con:
            db_data.to_sql("销售数据",con,index=False,if_exists="replace")
            pd.DataFrame(columns=["id","value"]).to_sql("empty_table",con,index=False,if_exists="replace")
        db_hash = hashlib.sha256(db_path.read_bytes()).hexdigest()
        core_connector = DatabaseConnector(path=db_path)
        try:core_connector.read_table("empty_table")
        except DatabaseConnectionError as exc:assert "为空" in str(exc)
        else:raise AssertionError("empty table was accepted")
        app.database_button.invoke();root.update();dialog=app.database_dialog
        dialog.kind.set("MySQL");root.update()
        # 1.13.1: actual Tk callbacks + real SQLAlchemy statement, offline server boundary.
        from unittest.mock import MagicMock
        dialog.variables['User'].set('offline_reader')
        assert dialog.database_combo.winfo_class() == 'TCombobox'
        try:dialog.connect()
        except DatabaseConnectionError as exc:assert '请先连接数据库并选择 Database' in str(exc)
        else:raise AssertionError('empty Database accepted')
        engine=MagicMock()
        connection=engine.connect.return_value.__enter__.return_value
        connection.execute.return_value=[('analytics',),('sales',)]
        with patch.object(DatabaseConnector,'_make_engine',return_value=engine):
            dialog.server_button.invoke()
            deadline=time.monotonic()+20
            while app.busy:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
        assert str(connection.execute.call_args.args[0]) == 'SHOW DATABASES'
        assert tuple(dialog.database_combo['values']) == ('analytics','sales')
        assert dialog.variables['Database'].get() == 'analytics'
        dialog.variables['Database'].set('sales')
        with patch.object(DatabaseConnector,'list_tables',return_value=['offline_orders']):
            dialog.connect_button.invoke()
            deadline=time.monotonic()+20
            while app.busy:
                root.update();time.sleep(.01);assert time.monotonic()<deadline
        assert dialog.connector.database == 'sales' and dialog.table.get() == 'offline_orders'
        result['database_steps_v1131']={'editable_combobox':True,'show_databases':True,
                                      'selected_schema_tables':True,'empty_database_guidance':True,
                                      'live_mysql_server':False}
        ImageGrab.grab(window=dialog.win.winfo_id()).save(out / "database-mysql-config.png")
        dialog.kind.set("SQLite");dialog.path.set(str(db_path));dialog.connect_button.invoke()
        deadline=time.monotonic()+20
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        assert not app.busy and "销售数据" in dialog.table_combo['values']
        dialog.table.set("销售数据");dialog.replace_confirm.set(True);dialog.sync();root.update()
        ImageGrab.grab(window=dialog.win.winfo_id()).save(out / "database-sqlite-config.png")
        dialog.read_button.invoke()
        deadline=time.monotonic()+20
        while app.busy and time.monotonic()<deadline:
            root.update();time.sleep(.01)
        assert not app.busy and app.database_dialog is None and app.session.current.equals(db_data)
        assert len(app.data_tree.get_children())==10 and "16 行 × 3 列" in app.status_var.get()
        assert hashlib.sha256(db_path.read_bytes()).hexdigest()==db_hash
        root.update();ImageGrab.grab(window=root.winfo_id()).save(out / "database-preview-ui.png")
        export_data(app.session.current,out / "database-export.xlsx")
        export_operation_log(app.session.operation_records,out / "database-operations.csv")
        db_report=ReportExporter(app.session).export(out / "database-report.md")
        assert "数据库导入" in db_report.read_text(encoding="utf-8")
        result["checks"].append("SQLAlchemy + SQLite readonly / real dialog + 16x3 read / empty-table rejection / file hash / XLSX + log + report / bundled MySQL dialect + RSA (no live server)")
        result["database_import"]={"sqlite_rows":16,"sqlite_columns":3,"file_unchanged":True,
                                    "sqlalchemy":importlib.metadata.version("sqlalchemy"),"pymysql":importlib.metadata.version("pymysql"),
                                    "mysql_driver_loaded":True,"rsa_key_generated":True,"mysql_live_server":False}
        # 1.1.0 冻结环境：默认最大化、后台拆分/表头、1000 行保护和全表搜索。
        def wait_v110():
            deadline = time.monotonic()+45
            while app.busy:
                root.update()
                assert time.monotonic()<deadline, "1.1.0 worker timeout"
                time.sleep(.01)
            root.update()
        split_data = pd.DataFrame({"id":[1,2], "tags":["['阅读', '旅行']", "运动"]})
        app._loaded(split_data, "frozen multivalue")
        app.open_multivalue_dialog()
        app.split_column_var.set("tags")
        app.split_confirm_button.invoke()
        wait_v110()
        assert app.session.current.tags.tolist()==["阅读", "旅行", "运动"]
        assert app.session.operation_records[-1]["操作类型"]=="多值字段拆分"
        app.undo()
        assert app.session.current.equals(split_data)
        large = pd.DataFrame({"age": list(range(60000)),
                              "note": ["教学记录"]*59999+["冻结末行定位"]})
        large_path = out / "v110-large.csv"
        large.to_csv(large_path,index=False,encoding="utf-8-sig")
        root.state("zoomed")
        root.update()
        assert root.state()=="zoomed"
        app.load_path(large_path)
        assert app.busy
        wait_v110()
        assert len(app.session.current)==60000
        app._change_headers(lambda: app.session.rename_headers({"age": "年龄"}))
        wait_v110()
        assert "年龄" in app.session.current
        app.restore_headers()
        wait_v110()
        assert "age" in app.session.current
        app.preview_range_var.set("全部")
        assert len(app.data_tree.get_children())==1000
        app.preview_range_var.set("自定义")
        app.preview_custom_var.set("67")
        assert len(app.data_tree.get_children())==67
        app._focus_search()
        app.search_var.set("冻结末行定位")
        app.search_button.invoke()
        wait_v110()
        assert app._search_positions.tolist()==[59999]
        assert len(app.data_tree.get_children())<=1000
        selected = app.data_tree.selection()
        assert selected and "match" in app.data_tree.item(selected[0],"tags")
        root.state("normal")
        root.geometry("1440x900")
        root.update()
        ImageGrab.grab(window=root.winfo_id()).save(out / "v110-search-highlight.png")
        result["performance_v110"]={"rows":60000,"preview_cap":1000,"custom_rows":67,
                                   "last_row_search":60000,"default_maximized":True,"split_undo":True,
                                   "background_headers":True}
        result["checks"].append("1.1.0 / maximized / split+undo / 60000 CSV / background headers / capped custom preview / Ctrl+F row 60000")
        # 1.2.0 冻结自检：真实拖拽事件、右键上下文、原始单元格与搜索窗口子集导出。
        from unittest.mock import patch
        ui = app.preview_interactions
        tree = app.data_tree
        item = tree.selection()[0]
        # 上一阶段曾改变窗口尺寸；末行在新的短视口中需要重新滚动到可见位置。
        tree.see(item)
        root.update()
        x, y, width, height = tree.bbox(item, "c0")
        point = next(( (xx, yy) for yy in range(y) for xx in range(x+width-2,x+width+3)
                      if ui.boundary_at(xx, yy) == "c0"), None)
        assert point is not None
        old_width = tree.column("c0","width")
        xx, yy = point
        tree.event_generate("<Motion>",x=xx,y=yy)
        assert str(tree.cget("cursor"))=="sb_h_double_arrow"
        tree.event_generate("<ButtonPress-1>",x=xx,y=yy)
        tree.event_generate("<B1-Motion>",x=xx+90,y=yy)
        tree.event_generate("<ButtonRelease-1>",x=xx+90,y=yy)
        root.update()
        assert tree.column("c0","width")==old_width+90
        x,y,width,height=tree.bbox(item,"c0")
        with patch.object(ui.menu,"tk_popup") as popup:
            tree.event_generate("<Button-3>",x=x+15,y=y+height//2)
            popup.assert_called_once()
        ui.menu.invoke(0)
        assert root.clipboard_get()=="59999"
        assert "已复制到剪贴板" in app.status_var.get()
        export_path=out/"v120-search-selected.xlsx"
        with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=str(export_path)):
            ui.menu.invoke(2)
            assert app.busy
            wait_v110()
        assert pd.read_excel(export_path)["age"].tolist()==[59999]
        assert len(tree.get_children())<=1000
        result["preview_interactions_v120"]={"drag_pixels":90,"raw_cell":"59999",
                                           "selected_export_rows":1,"search_source_position":59999,
                                           "selectmode":str(tree.cget("selectmode"))}
        result["checks"].append("1.2.0 / header drag / context menu / clipboard / selected XLSX from search window")
        # 1.3.0：全局对齐仅影响显示，四类无 Y 频次与高基数保护在冻结环境可用。
        for mode, anchor in (("全局居中","center"),("全局靠右","e"),("全局靠左","w")):
            app.alignment_var.set(mode)
            app.alignment_combo.event_generate("<<ComboboxSelected>>")
            root.update()
            assert all(str(tree.column(c,"anchor"))==anchor for c in tree["columns"])
        app.alignment_var.set("按列类型")
        app.alignment_combo.event_generate("<<ComboboxSelected>>")
        movies=pd.DataFrame({"电影类型":["剧情"]*4+["喜剧"]*3+["科幻"]*2,"票价":range(9)})
        app._loaded(movies,"frequency smoke")
        for label in ("柱状图","条形图","饼图","环形图"):
            app.kind_var.set(label)
            app.x_var.set("电影类型")
            app.y_var.set("")
            assert app.y_combo.display_var.get()=="（不选：自动统计频次）"
            app.draw_chart();root.update()
            assert app.figure.dataomni_category_frequencies.tolist()==[4,3,2]
            save_chart(app.figure,out / f"v130-{label}.png")
        many=pd.DataFrame({"类别":[f"类型{i}" for i in range(60)]})
        app._loaded(many,"top20 smoke")
        app.kind_var.set("柱状图");app.x_var.set("类别");app.y_var.set("")
        app.draw_chart();root.update()
        assert len(app.figure.dataomni_category_frequencies)==20
        assert "Top 20" in app.status_var.get()
        result["frequency_alignment_v130"]={"alignment_modes":3,"four_frequency_charts":True,
                                            "top20_categories":20,"total_categories":60}
        result["checks"].append("1.3.0 / three global alignments / four no-Y frequency charts / Top20 status + saved figures")
        # 1.4.0：四种监督模型在冻结程序中保存/加载，独立新文件不需要目标列。
        from src.core.model_trainer import save_model, load_model, predict_new_data, MODEL_FILE_ERROR
        from unittest.mock import patch
        offline_counts = []
        for number, trained in enumerate(models[:4]):
            path = out / f"v140-model-{number}.pkl"
            save_model(trained, path)
            bundle = load_model(path)
            fresh = data.loc[:, list(reversed(trained.feature_names))].iloc[:9].copy()
            output = predict_new_data(bundle, fresh)
            assert "Prediction" in output and len(output) == 9
            assert "Prediction" not in fresh
            offline_counts.append(len(output))
        # 使用真正的面板按钮走后台任务与确认载入；同时覆盖缺失列和损坏模型。
        path = out / "v140-model-2.pkl"
        fresh_path = out / "v140-fresh.xlsx"
        fresh = data[models[2].feature_names].iloc[:8]
        export_data(fresh, fresh_path)
        with patch("src.ui.model_gui.filedialog.askopenfilename", side_effect=[str(path), str(fresh_path)]), patch("src.ui.model_gui.messagebox.askyesno", return_value=True):
            app.model_panel.load_model_button.invoke()
            assert app.busy
            wait_v110()
        assert "Prediction" in app.session.current and len(app.session.current) == 8
        missing_path = out / "v140-missing.csv"
        pd.DataFrame({"wrong": [1]}).to_csv(missing_path, index=False)
        with patch("src.ui.model_gui.filedialog.askopenfilename", side_effect=[str(path), str(missing_path)]), patch("src.ui.model_gui.messagebox.askyesno", return_value=True), patch("src.ui.main_gui.messagebox.showerror") as error:
            app.model_panel.load_model_button.invoke(); wait_v110()
            assert "缺少模型所需特征列" in str(error.call_args)
        broken = out / "v140-broken.pkl"
        broken.write_bytes(b"invalid")
        try:
            load_model(broken)
            raise AssertionError("corrupt model accepted")
        except ValueError as exc:
            assert MODEL_FILE_ERROR in str(exc)
        assert "Prediction" in app.session.current
        result["offline_prediction_v140"] = {"four_algorithms_rows": offline_counts, "ui_loaded_rows": 8,
                                             "missing_feature_error": True, "corrupt_file_error": True}
        result["checks"].append("1.4.0 / four joblib pipelines / feature reorder / decoded labels / async fresh XLSX prediction + workbench / missing and corrupt errors")
        # 1.5.0：真实 PCA 配置按钮后台生成 2D/3D，复用图像与报告接口。
        from src.core.chart_generator import perform_pca_and_plot
        app._loaded(data, "PCA frozen Iris")
        app.open_pca()
        dialog = app.pca_dialog
        dialog.color_var.set(data.columns[-1])
        pca_variances = {}
        for dimensions in (2, 3):
            dialog.dimension_var.set(f"{dimensions}D")
            dialog.generate_button.invoke()
            assert app.busy
            wait_v110()
            fig = app.figure
            assert fig.dataomni_pca["n_components"] == dimensions
            ratio = fig.dataomni_pca["explained_variance_ratio"]
            assert len(ratio) == dimensions and all(value >= 0 for value in ratio)
            assert "累计方差解释率" in app.status_var.get()
            if dimensions == 3:
                assert fig.axes[0].name == "3d" and "主成分3" in fig.axes[0].get_zlabel()
            for extension in ("png", "jpg", "svg"):
                save_chart(fig, out / f"v150-pca-{dimensions}d.{extension}", dpi=100)
            report_exporter = ReportExporter(app.session, chart_paths=[(fig.dataomni_report_name, out / f"v150-pca-{dimensions}d.png")])
            docx = report_exporter.export(out / f"v150-pca-{dimensions}d.docx")
            md = report_exporter.export(out / f"v150-pca-{dimensions}d.md")
            assert len(Document(docx).inline_shapes) == 1
            assert "方差解释率" in md.read_text(encoding="utf-8")
            pca_variances[str(dimensions)] = float(ratio.sum())
        dialog.close()
        try:
            perform_pca_and_plot(data, [data.columns[0]])
            raise AssertionError("one PCA feature accepted")
        except ValueError as exc:
            assert "至少需要 2 个数值特征" in str(exc)
        result["pca_v150"] = {"cumulative_variance": pca_variances, "colored_groups": 3,
                              "exports": "PNG/JPG/SVG/DOCX/MD", "async_ui": True}
        result["checks"].append("1.5.0 / StandardScaler PCA / real async 2D-3D controls / colored Iris / explained variance / PNG-JPG-SVG-DOCX-MD")
        # 1.6.0：组合双轴/Colorbar/均值与真实 1×2 标签图，后台生成后走同一导出链。
        columns = list(data.columns)
        app.chart_title_var.set("")
        app.kind_var.set("组合叠加图")
        app.open_composite()
        dialog = app.composite_dialog
        dialog.left.x.set(columns[0]); dialog.left.y.set(columns[2]); dialog.left.color.set(columns[3])
        dialog.right.x.set(columns[0]); dialog.right.y.set(columns[1]); dialog.mean_line.set(True)
        dialog.generate_button.invoke(); assert app.busy; wait_v110()
        assert len(app.figure.axes) == 3
        assert len(app.figure.dataomni_composite["means"]) == 2
        assert len(app.figure.legends[0].get_texts()) == 4
        for ext in ("png", "jpg", "svg"):
            save_chart(app.figure, out / f"v160-combo.{ext}", dpi=100)
        dialog.close()
        result["composite_v160"] = {"combo_axes": 3, "colorbar": True, "mean_lines": 2, "async_ui": True}
        result["checks"].append("1.6.0 / grouped aggregation / async combo scatter-line + twinY + means + Colorbar")
        # 1.6.1：七种配置与原始 150 点抖动在冻结 EXE 中实际运行。
        from src.core.composite_charts import PANEL_TYPES
        assert len(PANEL_TYPES) == 7
        app.kind_var.set("组合叠加图"); app.open_composite(); dialog = app.composite_dialog
        dialog.left.kind.set("箱线图"); dialog.left.x.set(columns[-1]); dialog.left.y.set(columns[2])
        dialog.right.kind.set("散点图"); dialog.right.x.set(columns[-1]); dialog.right.y.set(columns[2])
        dialog.dual_y.set(False); dialog.generate_button.invoke(); wait_v110()
        fig = app.figure
        dots = next(c for c in fig.axes[0].collections if c.get_zorder() == 3)
        assert len(dots.get_offsets()) == 150 and fig.dataomni_composite["jitter"]
        assert len(fig.dataomni_composite["secondary"]) == 150
        for ext in ("png", "jpg", "svg"): save_chart(fig, out / f"v161-box-jitter.{ext}")
        dialog.left.kind.set("小提琴图"); dialog.dual_y.set(True); dialog.generate_button.invoke(); wait_v110()
        assert len(app.figure.axes) == 2 and app.figure.dataomni_composite["jitter"]
        save_chart(app.figure, out / "v161-violin.png")
        dialog.left.kind.set("面积图"); dialog.generate_button.invoke(); wait_v110()
        save_chart(app.figure, out / "v161-area.png")
        dialog.close()
        result["mixed_v161"] = {"types": 7, "jitter_points": 150, "box_violin_area": True, "same_and_dual_axes": True}
        result["checks"].append("1.6.1 / seven types / box and violin + 150 jitter observations / area / same and dual axes / PNG-JPG-SVG")
        # 1.7.0：离线 Plotly HTML、本地 SnowNLP 模型及工作台两列提交。
        from src.core.chart_generator import generate_interactive_dashboard
        from src.core.data_cleaner import analyze_sentiment
        from unittest.mock import patch
        dashboard = out / "v170-dashboard.html"
        with patch("webbrowser.open") as browser:
            generated = generate_interactive_dashboard(data, {"output": dashboard, "template": "plotly_white"})
            assert generated == dashboard and dashboard.is_file() and dashboard.stat().st_size > 1_000_000
            html = dashboard.read_text(encoding="utf-8")
            assert "\\u5206\\u7c7b\\u9891\\u6b21" in html and "\\u591a\\u7ef4\\u6563\\u70b9" in html and "plotly.js" in html.lower()
            browser.assert_called_once()
        sentiment_input = pd.DataFrame({"评论": ["这个产品很好，非常喜欢", "物流太慢了，质量很差", "一般"], "分组": ["A", "B", "C"]})
        sentiment_output, sentiment_counts = analyze_sentiment(sentiment_input, "评论")
        assert {"Sentiment_Score", "Sentiment_Label"}.issubset(sentiment_output)
        assert sentiment_output.Sentiment_Score.dropna().between(0, 1).all()
        app._loaded(sentiment_input, "sentiment smoke")
        app.open_sentiment_dialog()
        sentiment_window = app.sentiment_window
        panel = sentiment_window.winfo_children()[0]
        next(w for w in panel.winfo_children() if w.winfo_class() == "TCombobox").set("评论")
        next(w for w in panel.winfo_children() if w.winfo_class() == "TButton" and w.cget("text") == "开始分析").invoke()
        assert app.busy
        wait_v110()
        assert "Sentiment_Label" in app.session.current
        assert int(app.figure.dataomni_sentiment_counts.sum()) == 3
        save_chart(app.figure, out / "v170-sentiment.png")
        app.session.undo(); app.refresh()
        assert "Sentiment_Label" not in app.session.current
        # 真实冻结 UI 入口调用默认浏览器；保留生成文件供浏览器渲染验收。
        app._loaded(data, "dashboard frozen Iris")
        app.dashboard_button.invoke(); assert app.busy; wait_v110()
        import shutil
        shutil.copy2(app.dashboard_path, out / "v170-dashboard-from-ui.html")
        assert "交互看板已生成并打开" in app.status_var.get()
        result["dashboard_sentiment_v170"] = {"html_bytes": dashboard.stat().st_size, "html_embeds_plotly": True,
                                               "sentiment_rows": len(sentiment_output), "sentiment_counts": sentiment_counts.to_dict(),
                                               "undo_restores_source": True, "snownlp_model_bundled": True,
                                               "real_dashboard_button_browser_open": True, "real_sentiment_button": True}
        result["checks"].append("1.7.0 / four-panel offline Plotly HTML with embedded JS / real SnowNLP scores and labels / two appended columns / session undo")
        # 1.8.0：冻结程序下载流、NSIS 更新助手及真实进度控件（不退出自检进程）。
        from src.core import updater as update_core
        from unittest.mock import Mock
        update_payload = b"MZ" + b"x" * 4096
        update_response = Mock(status_code=200, url=DOWNLOAD_URL)
        update_response.headers = {"Content-Length": str(len(update_payload))}
        update_response.__enter__ = Mock(return_value=update_response)
        update_response.__exit__ = Mock(return_value=False)
        update_response.iter_content.return_value = [update_payload]
        with patch("src.core.updater.requests.Session.get", return_value=update_response):
            downloaded = update_core.download_update(DOWNLOAD_URL, out / "v180-setup-fixture.exe")
        script = update_core.create_update_script(downloaded.path, restart_executable=out / "installed/DataOmni.exe", elevate=False)
        assert script.is_file() and b"EncodedCommand" in script.read_bytes()
        app.open_settings()
        page = app.settings_frame
        page.active_update = update_core.UpdateInfo("9.0.0", "offline smoke", DOWNLOAD_URL, "2026-12-14")
        def download_fixture(*args, **kwargs):
            kwargs["progress_callback"](1048576, 4194304, 1)
            kwargs["cancel_event"].wait(10)
            raise update_core.UpdateCancelled()
        with patch("src.ui.settings_frame.messagebox.askyesno", return_value=True), patch.object(update_core, "download_update", side_effect=download_fixture):
            page.download_update()
            deadline = time.monotonic() + 5
            while "25.0%" not in page.download_detail.get():
                root.update();time.sleep(.01);assert time.monotonic() < deadline
            page.cancel_download()
            while page.download_window is not None:
                root.update();time.sleep(.01);assert time.monotonic() < deadline
        page.cancel()
        result["silent_update_v180"] = {"download_stream": True, "nsis_script": True, "progress_and_cancel": True, "external_install_executed": False}
        # 1.10.0: paging, sorted positional export, filter/pivot and cancel isolation.
        from src.core.table_analysis import create_pivot, pivot_heatmap
        large = pd.DataFrame({'id': range(2505), 'value': [float(i%100) for i in range(2505)],
                              'group': ['A' if i%2 else 'B' for i in range(2505)],
                              'region': ['东' if i%3 else '西' for i in range(2505)]})
        app._loaded(large, '1.10.0 fixture'); wait_v110()
        assert app.file_drop.registered
        # Exercise the frozen native IDataObject/CF_HDROP path, not registration alone.
        from tests.native_drop_fixture import FileDataObject
        dropped_path = out / '冻结拖放验证.csv'
        large.to_csv(dropped_path, index=False, encoding='utf-8-sig')
        native_drop = FileDataObject(app.file_drop, [dropped_path])
        assert native_drop.enter() == 1 and '释放以导入' in app.status_var.get()
        assert native_drop.drop() == 1
        root.update(); wait_v110()
        pd.testing.assert_frame_equal(app.session.current, large)
        result['native_drag_v1130'] = {'CF_HDROP': True, 'hover_hint': True,
                                       'async_loaded_rows': len(large), 'physical_explorer_drag': False}
        app.preview_range_var.set('全部'); app.preview_navigation.turn(2)
        assert len(app.data_tree.get_children()) == 505
        app.preview_navigation.sort('value'); wait_v110()
        app.preview_navigation.hidden = {'region'}; app.preview_navigation.decorate()
        assert 'c3' not in app.data_tree['displaycolumns']
        from src.ui.data_preview import prepare_summary
        def filter_work():
            app.session.apply_filter([{'column':'value','operator':'>=','value':50}])
            return prepare_summary(app.session.current)
        def filter_ready(summary):
            app._prepared_summary=summary;app.refresh()
        app.run_job('冻结筛选', filter_work, filter_ready)
        wait_v110()
        assert len(app.session.current) < len(large)
        app.open_pivot(); pivot = app.pivot_panel
        for variable, name in zip(pivot.variables, ['group', 'region', 'value']): variable.set(name)
        pivot.generate(); wait_v110(); assert not pivot.table.empty
        pivot.heatmap(); wait_v110(); assert app.figure.dataomni_pivot
        save_chart(app.figure, out / 'v1100-pivot.png')
        gate = threading.Event(); baseline = app.session.current
        def cancel_work():
            gate.wait(5)
            app.session.commit(app.session.current.head(1), 'must not commit')
        app.run_job('冻结取消任务', cancel_work, lambda _: None)
        app.cancel_task(); gate.set()
        deadline = time.monotonic()+10
        while app._retired_jobs:
            root.update();time.sleep(.01);assert time.monotonic()<deadline
        assert app.session.current is baseline
        result['checks'].append('1.10.0 / native OLE registered / page >1000 / sort-hide / pivot-heatmap / isolated cancel')
        # 1.10.1: real batch job, unchanged Figures, grid, export/report and invalidation.
        from src.core.chart_generator import CHART_TYPES
        assert not any('双图对比' in label for label in CHART_TYPES)
        mv = app.multi_views
        mv.add_spec('bar', {'x':'group'}, '分类频次')
        mv.add_spec('scatter', {'x':'id', 'y':'value'}, '数值关系')
        mv.add_spec('line', {'x':'id', 'y':'value'}, '趋势')
        mv.compose.set(True);mv.layout.set('2x2');mv.generate();wait_v110()
        assert len(mv.views)==4
        figures=[v.figure for v in mv.views]
        for index in (3,1,2,0,3):
            mv.show(index);root.update()
            assert app.figure is figures[index] and app.figure.axes
        assert app.figure.dataomni_multi_grid['rows']==2
        import ctypes
        app.copy_chart();wait_v110()
        assert ctypes.windll.user32.IsClipboardFormatAvailable(8),app.status_var.get()
        for ext in ('png','jpg','svg'): save_chart(app.figure,out/f'v1101-grid.{ext}',dpi=120)
        mv.show(0);mv.include.set(True);mv.pin_report();mv.show(3)
        exporter=ReportExporter(app.session,chart_paths=[('综合拼图',out/'v1101-grid.png')])
        doc=exporter.export(out/'v1101-grid.docx');exporter.export(out/'v1101-grid.md')
        assert len(Document(doc).inline_shapes)==1
        mv.delete();assert len(mv.views)==3
        app._loaded(app.session.current.copy(),'new import');wait_v110()
        assert not mv.views and not mv.configs
        result['multi_views_v1101']={'independent':3,'grid':'2x2','same_figure_switch':True,'exports':'PNG/JPG/SVG/DOCX/MD','invalidation':True,'real_clipboard':True}
        result['checks'].append('1.10.1 / 3-view async batch / cached switch / optional 2x2 grid / exports and reports / delete and data invalidation')
        # 1.11.0: persistent templates, authenticated session, held-out explanation and export.
        from src.core.workflow_templates import TemplateStore,recipe,replay_pipeline
        from src.core.user_workspace import UserWorkspace
        from src.core.sampling import sample_data,export_split
        from src.core.model_trainer import train_regression,explain_model
        from src.core.data_session import DataSession
        local=DataSession();local.load(large,'engineering fixture')
        steps=[recipe('重复值去重',[],{}),recipe('缺失值处理',['value'],{'策略':'mean'})]
        templates=TemplateStore(out/'engineering-user');templates.save('cleaning','常用清洗',steps)
        replay_pipeline(local,templates.get('cleaning','常用清洗'),'常用清洗');local.undo();assert local.current.equals(large)
        styled={'title':'冻结样式测试','width':9,'height':5,'dpi':160,'palette':'viridis'}
        templates.save('styles','简报',styled)
        styled_fig=generate_chart(large,'scatter','id','value',style=templates.get('styles','简报'))
        assert styled_fig.get_size_inches()[0]==9;save_chart(styled_fig,out/'v1110-style.png');styled_fig.clear()
        sample=sample_data(large,count=120,seed=8,stratify='group');assert len(sample)==120
        fit=train_regression(large,'value',['id'],random_state=8)
        assert '线性模型系数' in fit.figures
        explanation=explain_model(fit,['id']);assert set(explanation)=={'置换重要性','部分依赖 PDP'}
        for name,fig in explanation.items():save_chart(fig,out/f'v1110-{name}.png');fig.clear()
        export_split(fit,out/'v1110-train.csv',out/'v1110-test.xlsx')
        assert len(pd.read_csv(out/'v1110-train.csv'))+len(pd.read_excel(out/'v1110-test.xlsx'))==len(large)
        workspace=UserWorkspace(out/'engineering-user');workspace.save(workspace.snapshot(local,{'style':styled}));assert workspace.load()['session'].current.equals(large)
        workspace.discard()
        app._loaded(sample,'engineering sample');wait_v110()
        app.open_clean_templates();app.pipeline_window.destroy();app.open_styles();app.style_window.destroy();app.open_sampling();app.sampling_window.destroy()
        app.open_chart_toolbox();app.chart_toolbox.destroy()
        from src.ui.themed_files import ColorPicker
        from src.ui.file_dialogs import FileDialogHistory,native_file_dialog
        from src.ui.themed_dialogs import _original as native_dialogs, install as install_dialogs
        install_dialogs()
        from tkinter import filedialog
        native_calls=[]
        def selected_file(**options):
            native_calls.append(options);return str(out/'v1110-train.csv')
        with patch.dict(native_dialogs,{'file_askopenfilename':selected_file}):
            chosen=filedialog.askopenfilename(parent=root,filetypes=[('CSV','*.csv')])
            assert Path(chosen).is_file() and native_calls[0]['parent'] is root
        history=FileDialogHistory(out/'native-dialog-history.json')
        history.remember('askopenfilename',chosen)
        assert FileDialogHistory(history.path).initial_directory('askopenfilename')==str(out.resolve())
        color=ColorPicker(app,'#0f62fe');color.value.set('#24a148');color.accept();assert color.result[1]=='#24a148'
        result['engineering_v1110']={'cleaning_template':True,'style_template':True,'sampling':True,'real_split_export':True,'coefficients':True,'permutation':True,'pdp':True,'authenticated_recovery':True,'toolbox':True}
        result['checks'].append('1.11.0 / clean-style templates / replay undo / sampling / coefficients-permutation-PDP / real split CSV-XLSX / recovery / themed toolbox')
        # 1.12.0: execute the new business UI in the isolated frozen runtime.
        from src.core.business_analysis import calculate_rfm, resample_time_series
        transactions = pd.DataFrame({'客户':['甲','甲','乙','乙','丙','丁'],
                                     '日期':['2026-01-01','2026-01-20','2026-01-03','2026-02-01','bad','2026-03-01'],
                                     '金额':[100.,250.,200.,300.,500.,90.]})
        app._loaded(transactions,'business transactions');wait_v110()
        business=app.advanced_panel
        business.rfm_customer_var.set('客户');business.rfm_date_var.set('日期');business.rfm_amount_var.set('金额')
        business.rfm_button.invoke();wait_v110()
        assert len(business.rfm_result.detail)==3 and business.rfm_result.invalid_dates==1
        assert business.rfm_result.detail['F'].sum()==5
        rf=calculate_rfm(transactions,'客户','日期')
        assert not rf.used_amount and 'M' not in rf.detail;rf.figure.clear()
        business.ts_date_var.set('日期');business.ts_value_var.set('金额');business.ts_ma_var.set('2')
        business.ts_button.invoke();wait_v110()
        assert business.ts_result.table['数值'].sum()==940.
        app.tabs.select(app.advanced_tab);business.pages.select(business.rfm_tab);root.update()
        app.open_report_config()
        assert 'RFM' in app.report_preview.get('1.0','end')
        app.report_template_var.set('精简版');app.report_apply_button.invoke()
        items=business.report_items();charts=[]
        for index,item in enumerate(items):
            png=out/f'v1120-business-{index}.png';save_chart(item['figure'],png)
            charts.append(ReportChart(item['title'],png,f'business:{index}:figure','business'))
        exporter=ReportExporter(app.session,sections={'overview','business'},template='精简版',business_results=items,chart_paths=charts)
        word=exporter.export(out/'v1120-business.docx');md=exporter.export(out/'v1120-business.md')
        assert len(Document(word).inline_shapes)==2
        assert 'RFM' in md.read_text(encoding='utf-8') and '时间序列' in md.read_text(encoding='utf-8')
        export_data(business.rfm_result.detail,out/'v1120-customers.xlsx')
        export_data(business.ts_result.table,out/'v1120-trend.csv')
        for theme in THEMES:
            app.set_theme(theme);root.update()
        app.set_theme('ibm_light')
        result['business_v1120']={'rfm_customers':3,'invalid_dates':1,'no_amount_rf':True,'trend_total':940.,
                                'report_embedded_images':2,'report_templates':True,'four_themes':True}
        result['checks'].append('1.12.0 / async RFM + RF / time-series resampling / invalid-date skip / CSV-XLSX / configurable DOCX-MD with business images / four themes')
        # 1.13: UI-only layout/theme transitions keep the existing analysis objects.
        from src.ui.ui_theme import LAYOUTS
        current = app.session.current
        model = app.model_panel.result
        field_widgets = tuple(app.model_panel.features.buttons)
        app._sync_controls()
        assert tuple(app.model_panel.features.buttons) == field_widgets
        app.chart_title_var.set('未提交配置保留')
        app.preview_range_var.set('全部')
        root.update()
        for layout in LAYOUTS:
            app.set_layout(layout)
            for theme in THEMES:
                app.set_theme(theme)
                root.update()
                assert app.session.current is current
                assert app.model_panel.result is model
                assert app.chart_title_var.get() == '未提交配置保留'
                assert len(app.data_tree.get_children()) <= 1000
        app.set_theme('ibm_light'); app.set_layout('A')
        app.open_settings()
        settings = app.settings_frame
        settings.selected.set('warm_dark'); settings.selected_layout.set('C'); settings.preview()
        settings.cancel()
        assert app.theme_key == 'ibm_light' and app.layout_key == 'A'
        app.select_module('建模'); root.update()
        assert app.model_panel.start_button.winfo_ismapped()
        app.select_module('数据'); root.update()
        assert app.preview_navigation.bar.master is app.preview_data_tab
        app.toggle_task_panel(); root.update()
        assert app.task_panel.winfo_ismapped()
        app.toggle_task_panel()
        result['workspace_v1130'] = {'layouts': list(LAYOUTS), 'themes': list(THEMES),
                                    'state_preserved': True, 'preview_transaction': True,
                                    'model_parameters': True, 'task_center': True,
                                    'bottom_pager': True, 'field_widgets_reused': True}
        result['checks'].append('1.13.0 / three layouts x six themes / preserved data-model-config / cancel preview / model parameters / task center / bottom pager')
        app.open_txt()
        app.txt_window.win.destroy()
        app.txt_window = None
        for geometry in ("1440x900", "1120x760", "1040x700"):
            root.state("normal")
            root.geometry(geometry)
            root.update()
            for button in app.module_buttons.values():
                if button.winfo_ismapped():
                    assert button.winfo_rootx()+button.winfo_width() <= root.winfo_rootx()+root.winfo_width()
        # 留出一次真实事件循环，确认窗口能够正常启动和关闭。
        root.after(100, root.quit)
        root.mainloop()
        result["status"] = "ok"
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        if app is not None:
            app.close()
        elif root is not None:
            root.destroy()
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if result["status"] == "ok" else 1
