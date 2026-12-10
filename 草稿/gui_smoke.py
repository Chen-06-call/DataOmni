"""真实 Tk 控件与回调自动化。包含渲染截图，不声称替代人工鼠标验收。"""
import json
import faulthandler
import sys
import time
import warnings
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tkinter as tk
from tkinter import ttk
import pandas as pd
from pandas.testing import assert_frame_equal
from PIL import ImageGrab

from main_gui import DataOmniApp, enable_windows_dpi
from chart_generator import generate_chart, save_chart
from file_converter import read_file, export_data

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "release" / "validation"
SHOTS = ROOT / "草稿" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
SHOTS.mkdir(parents=True, exist_ok=True)
events = []
errors = []
enable_windows_dpi()
root = tk.Tk()
root.report_callback_exception = lambda *args: errors.append(repr(args))
app = DataOmniApp(root)


def pump():
    faulthandler.dump_traceback_later(8, repeat=False)
    deadline = time.monotonic() + 30
    root.update()
    while app.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.01)
    root.update()
    faulthandler.cancel_dump_traceback_later()
    assert not app.busy, "工作线程超时"
    assert not errors, errors


def record(label):
    events.append(label)
    print("PASS:", label)


def shot(name):
    root.update_idletasks()
    root.update()
    target = app.txt_window.win if name == "txt_preview" else root
    target.lift()
    target.update()
    # 按应用 HWND 捕获，避免别的前台窗口遮挡污染证据。
    hwnd = int(target.wm_frame(), 16)
    im = ImageGrab.grab(window=hwnd)
    im.save(SHOTS / f"{name}.png")
    assert any(lo != hi for lo, hi in im.convert("RGB").getextrema()), "截图为空白"


def all_widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from all_widgets(child)


def invoke(text, parent=None):
    matches = [w for w in all_widgets(parent or root) if isinstance(w, ttk.Button) and w.cget("text") == text]
    assert len(matches) == 1, (text, matches)
    assert "disabled" not in matches[0].state(), text
    matches[0].invoke()
    pump()
    assert not app.status_var.get().startswith("操作失败"), app.status_var.get()


def select(*names):
    app.fields.selection_clear(0, "end")
    for i, c in enumerate(app.session.current.columns):
        if c in names:
            app.fields.selection_set(i)


try:
    pump()
    assert all("disabled" in w.state() for w, rule, _ in app.controls if rule == "data" and isinstance(w, ttk.Button))
    record("空数据禁用清洗、绘图和导出")
    root.geometry("1280x840+24+24")
    invoke("体验鸢尾花示例")
    assert app.session.current.shape == (150, 5)
    assert len(app.data_tree.get_children()) == 10
    assert len(app.schema_tree.get_children()) == 5
    record("公开 UCI Iris 导入，150×5，前10行及字段概览")
    iris = app.session.current.copy()

    dirty = iris.copy()
    dirty.loc[0, "萼片长度"] = float("nan")
    dirty.loc[2, "花瓣长度"] = 100
    dirty = pd.concat([dirty, dirty.iloc[[1]]], ignore_index=True)
    dirty_path = OUT / "iris_dirty_derived.csv"
    export_data(dirty, dirty_path)
    with patch("main_gui.filedialog.askopenfilename", return_value=str(dirty_path)):
        invoke("打开 CSV / Excel")
    assert app.session.current.shape == (151, 5)
    assert "缺失 1 项" in app.summary_var.get()
    shot("main_overview")
    record("派生公开数据缺失概览使用完整151行，数据预览限制10行")

    select("萼片长度")
    assert app._selected() == ["萼片长度"]
    app.missing_var.set("均值填充")
    invoke("处理缺失值")
    assert app.session.current["萼片长度"].isna().sum() == 0
    invoke("撤销上一步")
    assert app.session.current["萼片长度"].isna().sum() == 1
    invoke("处理缺失值")
    invoke("整行重复值一键去重")
    assert len(app.session.current) == len(app.session.current.drop_duplicates())
    record("按钮回调完成缺失填充、一步撤销和整行去重")

    select("花瓣长度")
    with patch("main_gui.messagebox.showinfo") as info:
        invoke("识别异常值")
        assert info.called
    app.outlier_action_var.set("中位数替换")
    invoke("处理异常值")
    assert app.session.current["花瓣长度"].max() < 100
    select("萼片长度", "花瓣长度")
    invoke("应用标准化 / 编码")
    assert app.session.current["萼片长度"].min() == 0
    assert app.session.current["萼片长度"].max() == 1
    record("异常值识别与中位数处理、归一化回调")

    select("品种")
    saved = app.session.current.copy(deep=True)
    previous = app.session.previous.copy(deep=True)
    with patch("main_gui.messagebox.showerror") as err:
        # 此处为故意触发的类型错误；其余调用不允许出现错误状态。
        app.clean_missing()
        pump()
        assert err.called
    assert_frame_equal(saved, app.session.current)
    assert_frame_equal(previous, app.session.previous)
    record("错误输入弹出说明，当前数据与撤销快照均不变")
    app.encode_var.set("标签编码")
    invoke("应用标准化 / 编码")
    assert app.session.current["品种"].nunique() == 3
    invoke("撤销上一步")
    app.encode_var.set("独热编码")
    select("品种")
    invoke("应用标准化 / 编码")
    assert any(c.startswith("品种_") for c in app.session.current)
    record("标签映射记录及独热编码回调")

    for kind in ("饼图", "柱状图", "直方图", "箱线图", "散点图"):
        app.kind_var.set(kind)
        app.x_var.set("品种_Iris-setosa" if kind in ("饼图", "柱状图") else "萼片长度")
        app.y_var.set("花瓣长度")
        invoke("生成图表")
        assert app.figure is not None
        target = OUT / f"gui_{kind}.png"
        with patch("main_gui.filedialog.asksaveasfilename", return_value=str(target)):
            invoke("保存图表图片")
        assert target.stat().st_size > 1000
    shot("main_chart")
    # 验证侧栏滚动后，绘图主操作可见，而非仅能程序调用。
    sidebar = app.fields.master.master.master
    sidebar.yview_moveto(1)
    root.update()
    chart_button = next(w for w, _, _ in app.controls if isinstance(w, ttk.Button) and w.cget("text") == "生成图表")
    assert chart_button.winfo_rooty() + chart_button.winfo_height() <= sidebar.winfo_rooty() + sidebar.winfo_height()
    shot("main_chart")
    record("五种 Tk 图表预览及图片保存回调")

    for suffix in ("csv", "xlsx"):
        p = OUT / f"gui_cleaned.{suffix}"
        with patch("main_gui.filedialog.asksaveasfilename", return_value=str(p)):
            invoke("导出当前数据")
        assert read_file(p).shape == app.session.current.shape
    p = OUT / "gui_cleaned.xlsx"
    with patch("main_gui.filedialog.askopenfilename", return_value=str(p)):
        invoke("打开 CSV / Excel")
    invoke("导入工作表")
    assert app.session.current.shape == read_file(p).shape
    record("CSV/XLSX 完整导出及 Excel 工作表选择导入")

    text = "公开 Iris 数据派生 TXT\n品种;萼片长度\n单位：厘米\n"
    text += "\n".join(f"{r['品种']};{r['萼片长度']}" for _, r in iris.head(15).iterrows())
    txt = OUT / "iris_gbk_derived.txt"
    txt.write_text(text, encoding="gbk")
    invoke("TXT 转换")
    dlg = app.txt_window
    dlg.path.set(str(txt))
    dlg.header.set("2")
    dlg.start.set("4")
    invoke("预览前 10 行", dlg.win)
    assert len(dlg.tree.get_children()) == 10
    assert "disabled" not in dlg.accept_button.state()
    assert dlg.accept_button.winfo_rooty() + dlg.accept_button.winfo_height() <= dlg.win.winfo_rooty() + dlg.win.winfo_height()
    shot("txt_preview")
    dlg.sep.set("分号")
    assert "disabled" in dlg.accept_button.state()
    invoke("预览前 10 行", dlg.win)
    txt.write_text(text + "\nIris-setosa;5.5", encoding="gbk")
    with patch("main_gui.messagebox.showerror") as err:
        dlg.accept_button.invoke()
        pump()
        assert err.called
    assert dlg.preview_signature is None
    invoke("预览前 10 行", dlg.win)
    p = OUT / "txt_converted.xlsx"
    with patch("main_gui.filedialog.asksaveasfilename", return_value=str(p)):
        invoke("转换并导出 CSV / XLSX", dlg.win)
    assert read_file(p).shape == (16, 2)
    invoke("确认并导入完整数据", dlg.win)
    assert app.session.current.shape == (16, 2)
    record("GBK TXT：表头行/数据起始行、10行预览、参数及文件变更失效、完整转换和导入")

    root.geometry("1040x700+24+24")
    root.update()
    sidebar.yview_moveto(1)
    root.update()
    shot("narrow")
    assert app.tabs.winfo_width() > 600
    assert chart_button.winfo_rooty() + chart_button.winfo_height() <= sidebar.winfo_rooty() + sidebar.winfo_height()
    status = app.spinner.master
    assert status.winfo_rooty() + status.winfo_height() <= root.winfo_rooty() + root.winfo_height()
    app.x_combo.focus_set()
    root.update()
    assert app.x_combo.cget("takefocus") != "0"
    record("1040×700 最小窗口渲染及可聚焦字段选择")

    # 建模页通过真实 Tk 控件及后台队列运行全部算法，并验证导出回调。
    app.tabs.select(app.model_tab)
    model_frame = pd.concat([iris, iris], ignore_index=True)
    model_frame["目标值"] = model_frame["萼片长度"] * 2 + model_frame["花瓣宽度"]
    app.session.load(model_frame, "自动验收数据")
    app.refresh()
    model = app.model_panel
    model.task_var.set("回归")
    model.algorithm_var.set("线性回归")
    model.target_var.set("目标值")
    model.refresh()
    model._select_all()
    assert "目标值" not in model._selected_features()
    model.features.selection_clear(0, "end")
    for i, name in enumerate(model_frame.columns):
        if name in ("萼片长度", "花瓣宽度"):
            model.features.selection_set(i)
    model.start()
    pump()
    assert model.result.task == "回归" and model.metric_tree.get_children()
    shot("model_regression")
    record("智能建模页线性回归后台训练与指标显示")

    model.task_var.set("回归")
    model.algorithm_var.set("随机森林回归")
    model.start(); pump()
    assert "特征重要性" in model.result.figures
    model.task_var.set("分类")
    model.algorithm_var.set("逻辑回归")
    model.target_var.set("品种")
    model.refresh()
    model.features.selection_clear(0, "end")
    for i, name in enumerate(model_frame.columns):
        if name in ("萼片长度", "萼片宽度", "花瓣长度", "花瓣宽度"):
            model.features.selection_set(i)
    model.start(); pump()
    assert "ROC曲线" in model.result.figures and model.result.confusion is not None
    model.algorithm_var.set("随机森林分类")
    model.start(); pump()
    assert model.result.algorithm == "随机森林分类"
    model.task_var.set("聚类")
    model.algorithm_var.set("K-Means")
    model.refresh()
    model.features.selection_clear(0, "end")
    for i, name in enumerate(model_frame.columns):
        if name in ("萼片长度", "萼片宽度"):
            model.features.selection_set(i)
    model.start(); pump()
    assert "肘部法则" in model.result.figures
    with patch("model_gui.filedialog.asksaveasfilename", return_value=str(OUT / "model_metrics.csv")):
        model.export_metrics(); pump()
    with patch("model_gui.filedialog.asksaveasfilename", return_value=str(OUT / "model_predictions.xlsx")):
        model.export_predictions(); pump()
    with patch("model_gui.filedialog.askdirectory", return_value=str(OUT / "model_figures")), \
         patch("model_gui.filedialog.asksaveasfilename", return_value=str(OUT / "chart.png")):
        model.save_figures(); pump()
    assert (OUT / "model_metrics.csv").exists()
    assert read_file(OUT / "model_predictions.xlsx").shape[0] == len(model.result.predictions)
    assert len(list((OUT / "model_figures").glob("*.png"))) == len(model.result.figures)
    old_result = model.result
    app.session.commit(app.session.current.iloc[:-1].copy(), "测试刷新使模型失效")
    app.refresh()
    assert model.result is None and old_result is not None
    record("回归、分类、聚类五算法与指标/结果/图片导出回调")

    # 同一公开数据直接通过所有核心图表函数，供离线课程演示使用。
    for kind, x in (("pie", "品种"), ("bar", "品种"), ("hist", "萼片长度"), ("box", "花瓣长度"), ("scatter", "萼片长度")):
        fig = generate_chart(iris, kind, x, "花瓣长度")
        save_chart(fig, OUT / f"iris_{kind}.png")
        fig.clear()
    record("原始公开数据生成五种可保存图表")
    assert not errors
    app.close()
    record("图表切换、数据重载与应用退出无 Tk 生命周期异常")
    (OUT / "gui_results.json").write_text(json.dumps({"passed": events, "count": len(events), "callback_errors": errors,
        "limits": "控件回调自动化与真实窗口截图；原生文件对话框返回值被替换，不等同人工鼠标/键盘全流程验收。"}, ensure_ascii=False, indent=2), encoding="utf-8")
finally:
    if not app.closed:
        app.busy = False
        app.close()
