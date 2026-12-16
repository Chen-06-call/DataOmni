"""Multifeature statistics on explicit Figures; no pyplot state or input mutation."""
import math
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

MULTIFEATURE_KINDS = {"multi_box", "multi_hist", "multi_y", "kmeans_eval"}


def _data(frame, features, category=None):
    if not isinstance(frame, pd.DataFrame) or frame.empty or not frame.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    selected = list(dict.fromkeys(features or []))
    if not 2 <= len(selected) <= 16:
        raise ValueError("请勾选 2–16 个数值特征。")
    if any(c not in frame for c in selected):
        raise ValueError("所选数值特征已不存在，请重新选择。")
    from src.core.chart_generator import _numeric
    _numeric(frame, selected)
    if category is not None:
        if category not in frame:
            raise ValueError("请选择一个分类分组字段。")
        if is_numeric_dtype(frame[category]) and not is_bool_dtype(frame[category]):
            raise ValueError("分组 / X 字段需要分类或文本类型；请先分箱或转换为类别。")
    # Independent columns avoid collisions with original names such as 特征/数值/分组.
    data = frame[selected].reset_index(drop=True).copy()
    for c in selected:
        data[c] = data[c].astype(float).replace([np.inf, -np.inf], np.nan)
        if not data[c].notna().any():
            raise ValueError(f"「{c}」没有有限数值，请更换字段或先处理缺失值。")
    codes = labels = None
    if category is not None:
        raw = frame[category].reset_index(drop=True)
        keys = [(type(v).__name__, str(v)) if pd.notna(v) else None for v in raw]
        unique = list(dict.fromkeys(k for k in keys if k is not None))
        if not unique:
            raise ValueError("分类字段全部缺失，请更换字段。")
        if len(unique) > 30:
            raise ValueError("分类超过 30 类，请先筛选或合并类别。")
        lookup = {key: i for i, key in enumerate(unique)}
        codes = np.array([lookup.get(key, -1) for key in keys])
        labels = [key[1] for key in unique]
        # Distinguish categories whose str() representations happen to match.
        if len(set(labels)) != len(labels):
            labels = [f"{key[1]} ({key[0]})" for key in unique]
    return data, selected, codes, labels


def _grid(n, layout):
    if layout == "自动":
        cols = min(3, math.ceil(math.sqrt(n)))
    elif layout == "1xN":
        cols = n
    elif layout == "2x2":
        if n > 4:
            raise ValueError("2×2 最多容纳 4 个特征，请选自动或 1×N。")
        cols = 2
    else:
        raise ValueError("请选择自动、1xN 或 2x2 分面网格。")
    rows = math.ceil(n / cols)
    return rows, cols


def _check_cancel(cancelled):
    if cancelled():
        raise ValueError("图表生成已取消，当前数据与旧视图保留。")


def generate_multifeature(frame, kind, features, category, *, aggregation="mean",
                          palette="tab10", colors=None, color=None, title=None,
                          xlabel=None, ylabel=None, facet_layout="自动", share_x=False,
                          share_y=False, bins="auto", alpha=.45, multi_mode="facet",
                          metric_kind="bar", cancelled=lambda: False, progress=lambda *a: None):
    from src.core.chart_generator import _colors
    from src.core.lazy_import import LazyModule
    sns = LazyModule("seaborn")
    data, selected, codes, labels = _data(frame, features, category)
    if not isinstance(alpha, (int, float)) or not np.isfinite(alpha) or not .05 <= alpha <= 1:
        raise ValueError("直方图透明度应为 0.05–1。")
    if bins != "auto" and (isinstance(bins, bool) or not isinstance(bins, (int, np.integer)) or not 2 <= bins <= 200):
        raise ValueError("bins 请选择 auto 或 2–200 的整数。")
    if multi_mode not in {"facet", "combined"} or metric_kind not in {"bar", "line", "box", "hist"}:
        raise ValueError("请选择有效的分面 / 同图方式和统计图类型。")
    if category is None:
        raise ValueError("请选择分类 X / 分组字段。")
    valid_category = codes >= 0
    if any(not data.loc[valid_category, c].notna().any() for c in selected):
        raise ValueError("部分特征在有效分类中没有有限数值，请检查分类与缺失数据。")
    shades = _colors(palette, len(labels) if kind != "multi_y" or metric_kind == "hist" else len(selected),
                     [color] if color else colors)
    fig = None
    try:
        _check_cancel(cancelled)
        if kind == "multi_box":
            # Melt a remapped copy to preserve arbitrary user column names.
            local = data.copy(); local.columns = [f"v{i}" for i in range(len(selected))]
            local["group"] = codes
            long = local.melt(id_vars="group", var_name="feature", value_name="value")
            long = long[(long.group >= 0) & long.value.notna()]
            long["feature"] = long.feature.map({f"v{i}": str(c) for i, c in enumerate(selected)})
            fig = Figure(figsize=(max(8, min(16, len(selected)*1.5)), 5.5), layout="constrained")
            ax = fig.add_subplot(111)
            sns.boxplot(data=long, x="feature", y="value", hue="group", hue_order=list(range(len(labels))),
                        palette=dict(enumerate(shades)), ax=ax, showfliers=True,
                        medianprops={"linewidth": 1.8}, flierprops={"markersize": 3, "alpha": .55})
            handles, _ = ax.get_legend_handles_labels()
            ax.legend(handles, labels, title=str(category))
            ax.set(xlabel=xlabel or "特征", ylabel=ylabel or "数值", title=title or "各数值特征按类别分组箱线图")
            ax.tick_params(axis="x", labelrotation=45); ax.grid(axis="y", alpha=.18)
            fig.dataomni_long_count = len(long)
            notice = "原始观测箱线分布；各特征独立剔除缺失/非有限值，不先聚合"
        else:
            is_hist = kind == "multi_hist" or metric_kind == "hist"
            combined = kind == "multi_y" and multi_mode == "combined"
            if is_hist and combined:
                raise ValueError("多个指标的直方图请使用分面；同图请改用柱状、折线或箱线。")
            rows, cols = (1, 1) if combined else _grid(len(selected), facet_layout)
            fig = Figure(figsize=(min(22, max(8, cols*4.1)), max(4.8, rows*3.3)), layout="constrained")
            axes = fig.subplots(rows, cols, squeeze=False,
                                sharex=(True if kind == "multi_y" and not is_hist else share_x), sharey=share_y)
            pos = np.arange(len(labels)); aggregation = aggregation or "mean"
            table = None
            if kind == "multi_y" and metric_kind in {"bar", "line"}:
                if aggregation not in {"mean", "sum", "median", "count", "max", "min"}:
                    raise ValueError("聚合方式支持均值、求和、中位数、计数、最大、最小。")
                table = data.loc[valid_category].groupby(codes[valid_category], sort=False).agg(aggregation).reindex(range(len(labels)))
                if aggregation == "sum":
                    # All-missing categories are undefined, not zero.
                    table = data.loc[valid_category].groupby(codes[valid_category], sort=False).sum(min_count=1).reindex(range(len(labels)))
                fig.dataomni_summary = table.set_axis(labels)
            for i, feature in enumerate(selected):
                _check_cancel(cancelled); progress(i, len(selected), str(feature))
                ax = axes.flat[0] if combined else axes.flat[i]
                if is_hist:
                    values = data.loc[valid_category, feature].dropna().to_numpy()
                    edges = np.histogram_bin_edges(values, bins=bins)
                    if len(edges) > 201: edges = np.linspace(values.min(), values.max(), 201)
                    for group in range(len(labels)):
                        v = data.loc[codes == group, feature].dropna()
                        ax.hist(v, bins=edges, color=shades[group], alpha=alpha, label=labels[group], edgecolor="none")
                    ax.set(xlabel=xlabel or str(feature), ylabel=ylabel or "频数")
                elif metric_kind == "box":
                    width = .75 / len(selected) if combined else .6
                    offset = (i-(len(selected)-1)/2)*width if combined else 0
                    arrays = [data.loc[codes == g, feature].dropna().to_numpy() for g in range(len(labels))]
                    boxes = ax.boxplot(arrays, positions=pos+offset, widths=width*.9, patch_artist=True,
                                       manage_ticks=False, medianprops={"color": "#182923", "linewidth": 1.6})
                    for patch in boxes["boxes"]: patch.set_facecolor(shades[i]); patch.set_alpha(.7)
                else:
                    values = table[feature].to_numpy(dtype=float)
                    if metric_kind == "line":
                        ax.plot(pos, values, marker="o", label=str(feature), color=shades[i])
                    else:
                        width = .8/len(selected) if combined else .65
                        offset = (i-(len(selected)-1)/2)*width if combined else 0
                        bars = ax.bar(pos+offset, values, width=width, color=shades[i], label=str(feature))
                        if len(labels) <= 15: ax.bar_label(bars, fmt="%.3g", padding=3, fontsize=8)
                if not is_hist:
                    ax.set_xticks(pos, labels, rotation=45, ha="right")
                    ax.tick_params(axis="x", labelbottom=True)
                    ax.set_xlabel(xlabel or str(category)); ax.set_ylabel(ylabel or ("原始值" if metric_kind == "box" else aggregation))
                if not combined: ax.set_title(str(feature))
                ax.grid(axis="y", alpha=.18)
            for ax in axes.flat[(1 if combined else len(selected)):]: ax.set_visible(False)
            if is_hist:
                legend = [Patch(color=shades[g], alpha=alpha, label=label) for g, label in enumerate(labels)]
            else:
                legend = [Patch(color=shades[i], label=str(c)) for i, c in enumerate(selected)]
            fig.legend(handles=legend, title=str(category) if is_hist else "指标", loc="outside right center")
            fig.suptitle(title or ("多特征按类别着色分面直方图" if kind == "multi_hist" else "共享分类 X · 多指标统计"), x=.02, ha="left")
            notice = "各特征独立剔除缺失/非有限值；分类缺失不绘制"
            if is_hist: notice += "；每个特征的各类别共用相同 bins；频数按原始观测统计"
            elif metric_kind == "box": notice += "；箱线图使用原始观测，不先聚合"
            else: notice += f"；按 {category} 聚合：{aggregation}（count 统计各指标非缺失数）"
            scales = np.array([np.nanmax(np.abs(data[c])) for c in selected])
            positive = scales[scales > 0]
            if combined and len(positive)>1 and positive.max()/positive.min()>20:
                notice += "；指标量纲差异较大，建议切换分面或组合图双 Y 轴"
        fig.supxlabel(notice, fontsize=8)
        fig.dataomni_chart_notice = notice
        fig.dataomni_multifeature = {"kind": kind, "features": selected, "category": category,
                                    "mode": multi_mode, "metric_kind": metric_kind, "labels": labels}
        progress(len(selected), len(selected), "完成"); _check_cancel(cancelled)
        return fig
    except BaseException:
        if fig is not None: fig.clear()
        raise


def plot_kmeans_evaluation(table, *, current_k=None, palette="tab10", colors=None, title=None):
    from src.core.chart_generator import _colors
    shades = _colors(palette, 2, colors)
    fig = Figure(figsize=(8.5, 5.4), layout="constrained")
    left = fig.add_subplot(111); right = left.twinx()
    left.plot(table.k, table.inertia, color=shades[0], marker="o", label="SSE / 惯性")
    right.plot(table.k, table.silhouette, color=shades[1], marker="s", linestyle="--", label="轮廓系数")
    if current_k is not None: left.axvline(current_k, color="#888888", linestyle=":", label=f"当前 k={current_k}")
    left.set(xlabel="聚类数 k", ylabel="SSE / 簇内平方和", title=title or "K-Means 肘部法 + 轮廓系数")
    right.set_ylabel("轮廓系数"); left.set_xticks(table.k)
    for ax, shade in ((left, shades[0]), (right, shades[1])):
        ax.yaxis.label.set_color(shade); ax.tick_params(axis="y", colors=shade)
        ax.dataomni_y_color = shade
    handles, labels = left.get_legend_handles_labels(); rh, rl = right.get_legend_handles_labels()
    left.legend(handles+rh, labels+rl, loc="best"); left.grid(alpha=.18)
    fig.supxlabel("标准化特征；SSE 使用全部有效样本，轮廓系数固定种子抽样最多 2000 行；k=1 无定义", fontsize=8)
    fig.dataomni_kmeans_evaluation = table.copy(deep=True)
    fig.dataomni_chart_notice = "实线圆点：SSE；虚线方块：轮廓系数；不自动选择最佳 k"
    fig.dataomni_report_name = title or "K-Means 肘部法 + 轮廓系数"
    return fig
