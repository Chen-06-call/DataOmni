"""扩展统计图；显式 Figure/坐标轴，不创建 pyplot 窗口，不修改输入数据。"""
import numpy as np
import pandas as pd
from src.core.lazy_import import LazyModule
sns=LazyModule('seaborn')
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.colors import LinearSegmentedColormap, to_rgba

EXTENDED_KINDS = {"grouped_bar", "stacked_bar", "barh", "line", "area", "donut", "heatmap",
                  "pairplot", "radar", "treemap", "kde", "ecdf", "strip", "swarm", "hexbin", "step", "stem"}
MULTI_KINDS = {"heatmap", "pairplot", "radar"}


def generate_extended(frame, kind, x, y, *, size, hue, features, aggregation, palette, color, colors,
                      title, xlabel, ylabel, top_n):
    from src.core.chart_generator import _numeric, _colors
    if aggregation not in {"mean", "sum", "median", "count", "max", "min"}:
        raise ValueError("汇总方式支持 mean、sum、median、count、max、min。")
    if color is not None:
        to_rgba(color)
    cs = lambda n: _colors(palette, n, colors)
    cmap = LinearSegmentedColormap.from_list("DataOmni", _colors(palette, max(2, len(colors)), colors) if colors else cs(16))
    selected = list(dict.fromkeys(features or []))
    required = list(selected) if kind in MULTI_KINDS else [x]
    if kind in {"line", "area", "step", "stem", "hexbin", "strip", "swarm", "scatter"}:
        required += [y]
    elif y:
        required += [y]
    if hue:
        required += [hue]
    if not required or any(c not in frame for c in required):
        raise ValueError("请选择有效的图表字段。多变量图需要勾选数值字段。")
    numeric = list(selected) if kind in MULTI_KINDS else [c for c in [y] if c]
    if kind in {"line", "area", "step", "stem", "hexbin", "kde", "ecdf", "hist", "box", "scatter"}:
        numeric += [x]
    _numeric(frame, list(dict.fromkeys(numeric)))
    data = frame[list(dict.fromkeys(required))].copy()
    for c in set(numeric):
        data[c] = data[c].replace([np.inf, -np.inf], np.nan)
    before = len(data)
    data = data.dropna(subset=list(dict.fromkeys(required)))
    if data.empty:
        raise ValueError("所选字段没有完整的有限数据。")
    if hue and data[hue].nunique() > 30:
        raise ValueError("颜色分组最多支持 30 类，请另选字段。")
    fig = Figure(figsize=(8, 5), dpi=100, layout="constrained")
    ax = fig.add_subplot(111, projection="polar" if kind == "radar" else None) if kind != "pairplot" else None
    group_palette = dict(zip(data[hue].astype(str).unique(), cs(data[hue].nunique()))) if hue else None
    if hue:
        data[hue] = data[hue].astype(str)
    note = []
    if before != len(data):
        note.append(f"略过 {before-len(data)} 行缺失或非有限值（完整行口径）")
    if kind in MULTI_KINDS:
        limit = 6 if kind == "pairplot" else 16
        minimum = 3 if kind == "radar" else 2
        if not minimum <= len(selected) <= limit:
            raise ValueError(f"该图需要勾选 {minimum}–{limit} 个数值字段。")
    if kind == "heatmap":
        corr = data[selected].corr()
        if corr.isna().all().all():
            raise ValueError("相关性无定义：至少需要两个有变化且样本充足的数值字段。")
        sns.heatmap(corr, annot=True, fmt=".2f", vmin=-1, vmax=1, cmap=cmap,
                    square=False, linewidths=.7, ax=ax)
        note.append("Pearson 相关系数；常数字段空白表示无定义")
    elif kind == "pairplot":
        # 在显式子图矩阵上绘制，避免 PairGrid 的 pyplot 全局窗口与 Tk 生命周期冲突。
        if len(data) > 1000:
            data = data.sample(1000, random_state=42)
            note.append("为保持交互响应，固定随机种子抽样 1000 行")
        n = len(selected)
        fig.set_size_inches(max(7, n*2), max(6, n*1.8))
        axes = fig.subplots(n, n, squeeze=False)
        legend_handles, legend_labels = [], []
        for i, a in enumerate(selected):
            for j, b in enumerate(selected):
                target = axes[i, j]
                if i == j:
                    sns.histplot(data=data, x=a, hue=hue, palette=group_palette if hue else None,
                                 color=color or cs(1)[0], legend=False, ax=target, bins="auto")
                else:
                    sns.scatterplot(data=data, x=b, y=a, hue=hue, palette=group_palette if hue else None,
                                    color=color or cs(1)[0], legend=bool(hue and i == 0 and j == n-1),
                                    s=12, alpha=.6, ax=target)
                target.set_xlabel(b if i == n-1 else "")
                target.set_ylabel(a if j == 0 else "")
                target.tick_params(labelsize=7)
                legend = target.get_legend()
                if legend is not None:
                    legend_handles, legend_labels = target.get_legend_handles_labels()
                    legend.remove()
        if legend_handles:
            fig.legend(legend_handles, legend_labels, loc="outside upper right", ncol=min(4, len(legend_labels)), title=str(hue))
        fig.suptitle(title or "散点矩阵图")
    elif kind == "radar":
        lo, hi = data[selected].min(), data[selected].max()
        scaled = (data[selected]-lo)/(hi-lo).replace(0, 1)
        scaled = scaled.assign(_group=data[hue].to_numpy() if hue else "整体")
        means = scaled.groupby("_group", sort=False)[selected].mean()
        from src.core.chart_generator import draw_radar_profiles
        draw_radar_profiles(ax, means, palette=palette, colors=colors)
        note.append("逐字段 min–max 后按组取均值；常数字段记为 0")
    elif kind in {"pie", "donut", "treemap", "bar", "barh", "grouped_bar", "stacked_bar"}:
        if top_n < 2:
            raise ValueError("展示类别数至少为 2。")
        groups = [x] + ([hue] if hue and hue != x else [])
        data[x] = data[x].astype(str)
        group = data.groupby(groups, sort=False, observed=True)
        values = group.size() if not y or aggregation == "count" else group[y].agg(aggregation)
        if len(groups) > 1:
            table = values.unstack(fill_value=0).fillna(0)
        else:
            table = values.to_frame("数量" if not y or aggregation == "count" else y)
        totals = table.sum(axis=1)
        order = totals.sort_values(ascending=False, kind="stable").index
        table = table.loc[order]
        frequency_mode = not y and kind in {"bar", "barh", "pie", "donut"}
        category_limit = (20 if len(table) > 50 else len(table)) if frequency_mode else top_n
        if len(table) > category_limit:
            # 均值不能用各类均值相加代替合并后均值，故明确截取 Top N，避免虚假“其他”。
            table = table.iloc[:category_limit]
            if frequency_mode:
                note.append("分类过多，已仅展示 Top 20")
                fig.dataomni_chart_notice = "分类过多，已仅展示 Top 20"
            else:
                note.append(f"按汇总值展示前 {top_n} 类，其余未显示")
        if frequency_mode:
            # 分组图频次按全部可用分组汇总排序；导出图片保留实际展示频次快照。
            fig.dataomni_category_frequencies = table.sum(axis=1).copy()
        note.append("按记录数统计" if not y or aggregation == "count" else f"数值汇总：{aggregation}")
        if kind in {"pie", "donut", "treemap"}:
            totals = table.sum(axis=1)
            if (totals < 0).any() or totals.sum() <= 0:
                raise ValueError("占比与树状图要求非负数值，且总和大于 0。")
            totals = totals[totals > 0]
            if kind != "treemap":
                ax.pie(totals, labels=totals.index, autopct="%1.1f%%", startangle=90,
                       colors=cs(len(totals)), wedgeprops={"edgecolor": "white", **({"width": .4} if kind == "donut" else {})})
                ax.set_aspect("equal")
            else:
                # 二分矩形布局保证每块面积严格正比于数值，无额外 squarify 依赖。
                def partition(items, x0, y0, width, height):
                    if len(items) == 1:
                        label, value, c = items[0]
                        ax.add_patch(Rectangle((x0, y0), width, height, facecolor=c, edgecolor="white", linewidth=2))
                        if width*height > .018:
                            rgba = to_rgba(c)
                            luminance = .2126*rgba[0]+.7152*rgba[1]+.0722*rgba[2]
                            ax.text(x0+width/2, y0+height/2, f"{label}\n{value:.3g}", ha="center", va="center", fontsize=9,
                                    color="#161616" if luminance > .5 else "#ffffff", clip_on=True)
                        return
                    weights = np.array([item[1] for item in items])
                    cut = int(np.argmin(abs(np.cumsum(weights)[:-1]-weights.sum()/2)))+1
                    ratio = weights[:cut].sum()/weights.sum()
                    if width >= height:
                        partition(items[:cut], x0, y0, width*ratio, height)
                        partition(items[cut:], x0+width*ratio, y0, width*(1-ratio), height)
                    else:
                        partition(items[:cut], x0, y0, width, height*ratio)
                        partition(items[cut:], x0, y0+height*ratio, width, height*(1-ratio))
                partition(list(zip(totals.index, totals.to_numpy(), cs(len(totals)))), 0, 0, 1, 1)
                ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        else:
            # 直接绘制到指定 Axes，避免 Pandas 动态绘图后端和 pyplot 全局窗口。
            positions = np.arange(len(table))
            positive, negative = np.zeros(len(table)), np.zeros(len(table))
            count = len(table.columns)
            thickness = .8 if kind == "stacked_bar" else .8/count
            for index, ((label, series), shade) in enumerate(zip(table.items(), cs(count))):
                values = series.to_numpy()
                center = positions if kind == "stacked_bar" else positions-.4+thickness*(index+.5)
                if kind == "barh":
                    ax.barh(center, values, height=thickness, color=color or shade, label=str(label))
                else:
                    bottom = np.where(values >= 0, positive, negative) if kind == "stacked_bar" else None
                    ax.bar(center, values, width=thickness, bottom=bottom,
                           color=color or shade, label=str(label))
                if kind == "stacked_bar":
                    positive += np.maximum(values, 0)
                    negative += np.minimum(values, 0)
            if kind == "barh":
                ax.set_yticks(positions, table.index)
                if frequency_mode:
                    ax.invert_yaxis()
            else: ax.set_xticks(positions, table.index, rotation=30, ha="right")
            if count > 1: ax.legend(title=str(hue))
            ax.set_ylabel("数量" if not y else y)
    elif kind in {"line", "area", "step", "stem"}:
        # 相同 X 先按用户选择的方式汇总，避免连线依赖输入行顺序。
        group = data.groupby([x]+([hue] if hue and hue != x else []), sort=True, observed=True)[y].agg(aggregation)
        wide = group.unstack(fill_value=0) if hue and hue != x else group.to_frame(y)
        for (label, series), c in zip(wide.items(), cs(len(wide.columns))):
            if kind == "stem":
                stem = ax.stem(series.index, series.to_numpy(), label=str(label))
                stem.markerline.set_color(color or c); stem.stemlines.set_color(color or c)
            else:
                ax.plot(series.index, series.to_numpy(), color=color or c, label=str(label),
                        drawstyle="steps-post" if kind == "step" else "default")
                if kind == "area":
                    ax.fill_between(series.index, series.to_numpy(), alpha=.25, color=color or c)
        ax.legend(); note.append(f"按 X 排序；同 X 按 {aggregation} 汇总；面积图为叠加透明面积")
    elif kind in {"kde", "ecdf", "strip", "swarm", "hist", "box", "scatter"}:
        options = dict(data=data, ax=ax, hue=hue, palette=group_palette if hue else None)
        if not hue:
            options["color"] = color or cs(1)[0]
        if kind == "kde":
            if data[x].nunique() < 2:
                raise ValueError("密度估计需要至少两个不同的数值。")
            sns.kdeplot(x=x, fill=True, warn_singular=False, **options)
        elif kind == "ecdf":
            sns.ecdfplot(x=x, **options)
        elif kind in {"strip", "swarm"}:
            if data[x].nunique() > 30:
                raise ValueError("分类分布图最多支持 30 类。")
            if kind == "swarm" and len(data) > 800:
                data = data.sample(800, random_state=42); options["data"] = data
                note.append("蜂群图固定抽样 800 行")
            (sns.stripplot if kind == "strip" else sns.swarmplot)(x=x, y=y, **options)
        elif kind == "hist":
            sns.histplot(x=x, **options)
        elif kind == "box":
            sns.boxplot(y=x, **options)
        else:
            sns.scatterplot(x=x, y=y, **options)
    elif kind == "hexbin":
        artist = ax.hexbin(data[x], data[y], gridsize=25, mincnt=1, cmap=cmap)
        fig.colorbar(artist, ax=ax, label="样本数")
    if ax is not None:
        ax.set_title(title or kind, loc="left", pad=16)
        if kind == "barh":
            ax.set_xlabel(xlabel if xlabel is not None else str(y or "数量"))
            ax.set_ylabel(ylabel if ylabel is not None else str(x))
        elif kind not in {"pie", "donut", "treemap", "radar", "heatmap"}:
            ax.set_xlabel(xlabel if xlabel is not None else str(x))
            if y:
                ax.set_ylabel(ylabel if ylabel is not None else str(y))
        if xlabel: ax.set_xlabel(xlabel)
        if ylabel: ax.set_ylabel(ylabel)
    if note:
        fig.supxlabel("；".join(note), fontsize=8)
    return fig
