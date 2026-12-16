"""无 pyplot 全局状态的图表接口，可独立测试或嵌入 Tkinter。"""
from pathlib import Path

import numpy as np
import pandas as pd
from src.core.lazy_import import LazyModule
sns=LazyModule('seaborn')
from matplotlib import font_manager, rc_context
from matplotlib.figure import Figure
from matplotlib.colors import to_rgba
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from src.core.composite_charts import (aggregate_chart_data, generate_combo_chart,
                                       normalize_aggregation)

CHART_TYPES = {"饼图": "pie", "柱状图": "bar", "直方图": "hist", "箱线图": "box", "散点图": "scatter",
               "小提琴图": "violin", "气泡图": "bubble",
               "分组柱状图": "grouped_bar", "堆叠柱状图": "stacked_bar", "条形图": "barh",
               "折线图": "line", "面积图": "area", "环形图": "donut",
               "相关性热力图": "heatmap", "散点矩阵图": "pairplot", "雷达图": "radar", "树状图": "treemap",
               "密度图": "kde", "累积分布图": "ecdf", "抖动散点图": "strip", "蜂群图": "swarm",
               "六边形密度图": "hexbin", "阶梯图": "step", "茎状图": "stem", "词云图 (Word Cloud)": "wordcloud",
               "组合叠加图": "combo"}
CHART_TYPES.update({"多特征分组箱线图": "multi_box", "多特征分面直方图": "multi_hist", "多 Y 指标分面图": "multi_y"})
CHART_TYPES["K-Means 双轴评估图"] = "kmeans_eval"


def _category_frequency(frame, column):
    """返回分类频次和用户可读提示；高基数字段固定收敛到 Top 20。"""
    counts = frame[column].dropna().astype(str).value_counts()
    if counts.empty:
        raise ValueError("所选字段全部缺失，无法统计分类频次。")
    note = None
    if len(counts) > 50:
        counts = counts.head(20)
        note = "分类过多，已仅展示 Top 20"
    return counts, note


def generate_interactive_dashboard(df, config=None):
    """生成离线可交互 HTML；实现分离以避免启动时导入 Plotly。"""
    from src.core.interactive_dashboard import generate_dashboard
    return generate_dashboard(df, config)


def _frequency_chart(frame, kind, x, *, title, xlabel, ylabel, palette, color, colors):
    """四种无 Y 分类图共享完整频数，避免不同图表各自截取造成统计不一致。"""
    if x not in frame:
        raise ValueError("请选择有效的分类字段。")
    counts, warning = _category_frequency(frame, x)
    figure = Figure(figsize=(8, 4.8), dpi=100, layout="constrained")
    axis = figure.add_subplot(111)
    shades = [color] * len(counts) if color and kind in {"bar", "barh"} else _colors(palette, len(counts), colors)
    if color is not None:
        to_rgba(color)
    if kind in {"pie", "donut"}:
        axis.pie(counts, labels=counts.index, autopct="%1.1f%%", startangle=90, colors=shades,
                 wedgeprops={"edgecolor": "white", **({"width": .4} if kind == "donut" else {})})
        axis.set_aspect("equal")
    elif kind == "barh":
        axis.barh(range(len(counts)), counts.to_numpy(), color=shades)
        axis.set_yticks(range(len(counts)), counts.index)
        axis.invert_yaxis()
        axis.set_xlabel(xlabel or "频次")
        axis.set_ylabel(ylabel or x)
        axis.grid(axis="x", alpha=.2)
    else:
        axis.bar(range(len(counts)), counts.to_numpy(), color=shades)
        axis.set_xticks(range(len(counts)), counts.index, rotation=35, ha="right")
        axis.set_xlabel(xlabel or x)
        axis.set_ylabel(ylabel or "频次")
        axis.grid(axis="y", alpha=.2)
    axis.set_title(title or f"{x} · 分类频次", loc="left", pad=16)
    notes = ["按非缺失记录统计频次（降序）"]
    missing = int(frame[x].isna().sum())
    if missing:
        notes.append(f"已略过 {missing} 行分类缺失")
    if warning:
        notes.append(warning)
        if kind in {"pie", "donut"}:
            notes.append("占比以所展示 Top 20 的频次合计为分母")
    figure.supxlabel("；".join(notes), fontsize=8)
    figure.dataomni_category_frequencies = counts.copy()
    figure.dataomni_chart_notice = warning or "已按分类频次降序统计"
    return figure


def _colors(palette, count, custom=None):
    try:
        if custom is not None:
            if isinstance(custom, str) or not len(custom):
                raise ValueError("自定义色盘应为非空颜色列表。")
            values = [to_rgba(value) for value in custom]
            return [values[i % len(values)] for i in range(count)]
        return sns.color_palette(palette, n_colors=count)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"无效的颜色或配色方案：{exc}") from exc


def _numeric(frame, columns):
    for column in columns:
        if not is_numeric_dtype(frame[column]) or is_bool_dtype(frame[column]):
            raise ValueError(f"「{column}」需要是数值字段。")


def _advanced_chart(frame, kind, x, y, size, hue, palette, color, colors, ax):
    """新图表独立处理输入，不改变旧五图的统计和缺失值口径。"""
    required = [x, y] + ([size] if kind == "bubble" else []) + ([hue] if hue and kind == "bubble" else [])
    if any(column not in frame for column in required):
        raise ValueError("请选择有效的 X、Y 字段；气泡图还需要大小字段。")
    numeric = [x, y, size] if kind == "bubble" else [y]
    _numeric(frame, numeric)
    mask = frame[list(dict.fromkeys(numeric))].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    if kind == "violin":
        mask &= frame[x].notna()
    valid = frame.loc[mask]
    if valid.empty:
        raise ValueError("所选字段没有可绘制的有效数据。")
    dropped = len(frame)-len(valid)
    if kind == "violin":
        local = pd.DataFrame({"_category": valid[x].astype(str).to_numpy(), "_value": valid[y].to_numpy()})
        groups = list(local["_category"].unique())
        if len(groups) > 30:
            raise ValueError("小提琴图最多展示 30 个分类，请先筛选分类字段。")
        if color is not None:
            sns.violinplot(data=local, x="_category", y="_value", color=color, saturation=1,
                           cut=0, inner="box", density_norm="width", ax=ax)
        else:
            sns.violinplot(data=local, x="_category", y="_value", hue="_category", legend=False,
                           palette=dict(zip(groups, _colors(palette, len(groups), colors))), saturation=1,
                           cut=0, inner="box", density_norm="width", ax=ax)
        # 样本太少或常数分组没有可估计的核密度，用原始点保留这些组的可见性。
        counts = local.groupby("_category")["_value"].nunique()
        sparse = local[local["_category"].isin(counts[counts < 2].index)]
        if not sparse.empty:
            sns.stripplot(data=sparse, x="_category", y="_value", order=groups,
                          color=color or "#0f62fe", jitter=False, ax=ax)
        if len(groups) > 8:
            ax.tick_params(axis="x", labelrotation=30)
    else:
        if (valid[size] < 0).any():
            raise ValueError("气泡大小字段不能包含负数；请先清洗或另选字段。")
        if not (valid[size] > 0).any():
            raise ValueError("气泡大小字段至少需要一个正数。")
        # 图例标题不能以下划线开头，否则 Matplotlib 会自动把它当作隐藏标签。
        local = pd.DataFrame({"坐标X": valid[x].to_numpy(), "坐标Y": valid[y].to_numpy(), "气泡大小": valid[size].to_numpy()})
        options = {"color": color or _colors(palette, 1, colors)[0]}
        if hue:
            local["着色分类"] = valid[hue].astype("string").fillna("（缺失）").to_numpy()
            groups = list(local["着色分类"].unique())
            if len(groups) > 30:
                raise ValueError("分类着色最多支持 30 类，请另选着色字段。")
            options = {"hue": "着色分类", "palette": dict(zip(groups, _colors(palette, len(groups), colors)))}
        sns.scatterplot(data=local, x="坐标X", y="坐标Y", size="气泡大小", sizes=(40, 600),
                        alpha=.75, edgecolor="white", linewidth=.5, ax=ax, **options)
        legend = ax.get_legend()
        if legend is not None:
            for text in legend.get_texts():
                text.set_text({"气泡大小": f"大小：{size}", "着色分类": f"分类：{hue}"}.get(text.get_text(), text.get_text()))
        ax.text(.99, 1.01, "大小按相对面积映射（40–600）", transform=ax.transAxes,
                ha="right", fontsize=9, color="#525252")
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    ax.grid(axis="y", alpha=.2)
    if dropped:
        ax.text(.01, 1.01, f"已略过 {dropped} 行缺失或非有限值", transform=ax.transAxes,
                fontsize=9, color="#525252")


def _font():
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return next((f for f in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans") if f in installed), "DejaVu Sans")


def generate_missing_matrix(frame, *, present_color="#0f62fe", missing_color="#d5dce8"):
    """missingno matrix 的 Figure 封装；全量推荐独立于图像的确定性抽样。"""
    import missingno as msno
    from matplotlib.colors import to_rgb
    from matplotlib.patches import Patch
    if not isinstance(frame, pd.DataFrame) or frame.empty or not frame.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    # 避免像素矩阵随大数据无限增长；保序均匀抽样，标题明确抽样，不影响诊断统计。
    positions = np.linspace(0, len(frame)-1, min(len(frame), 2000), dtype=int)
    preview = frame.iloc[positions, :60]
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        fig = Figure(figsize=(8, 4.5), layout="constrained")
        ax = fig.add_subplot(111)
        msno.matrix(preview, ax=ax, sparkline=False, labels=True, fontsize=9, label_rotation=25,
                    color=to_rgb(present_color))
        mask = preview.isna().to_numpy()
        rgb = np.empty((*mask.shape, 3)); rgb[:] = to_rgb(present_color); rgb[mask] = to_rgb(missing_color)
        ax.images[0].set_data(rgb)
        ax.set_yticks([0] if len(positions)==1 else [0,len(positions)-1],
                      [str(positions[0]+1)] if len(positions)==1 else [str(positions[0]+1),str(positions[-1]+1)])
        ax.set_ylabel("原数据行号（1 起）")
        fig.suptitle("缺失值矩阵 · 有色为有效值，浅块为缺失")
        fig.legend(handles=[Patch(color=present_color, label="有效值"), Patch(color=missing_color, label="缺失值")],
                   loc="outside lower center", ncol=2)
        ax.set_xlabel(f"预览 {len(preview):,}/{len(frame):,} 行 · {len(preview.columns)}/{len(frame.columns)} 列；推荐按全量计算")
        fig.dataomni_missing_mask = mask
        return fig


def draw_radar_profiles(ax, normalized, *, palette="tab10", colors=None, labels=None, figure_legend=False):
    """共享雷达绘图组件：只绘制已归一化矩阵，统计顺序由调用方明确决定。"""
    if not isinstance(normalized, pd.DataFrame) or not 3 <= len(normalized.columns) <= 16:
        raise ValueError("雷达图需要 3–16 个数值特征，请重新选择字段。")
    values = normalized.to_numpy(dtype=float)
    if normalized.empty or not np.isfinite(values).all() or (values < 0).any() or (values > 1).any():
        raise ValueError("雷达图需要有限且位于 0–1 的归一化数值。")
    angles = np.linspace(0, 2*np.pi, len(normalized.columns), endpoint=False)
    closed = np.r_[angles, angles[0]]
    labels = list(map(str, normalized.index)) if labels is None else list(labels)
    if len(labels) != len(normalized): raise ValueError("群体标签数量与画像行数不一致。")
    for row, label, shade in zip(values, labels, _colors(palette, len(normalized), colors)):
        points = np.r_[row, row[0]]
        ax.plot(closed, points, label=label, color=shade, linewidth=1.8)
        ax.fill(closed, points, alpha=.12, color=shade)
    ax.set_xticks(angles, list(map(str, normalized.columns)))
    ax.set_ylim(0, 1)
    if figure_legend:
        handles, names = ax.get_legend_handles_labels()
        ax.figure.legend(handles, names, loc="outside upper center", ncol=min(3, len(names)),
                         fontsize=8, title="群体与簇标签")
    else:
        ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.12))
    return ax


def generate_cluster_radar(profile, *, palette="tab10", colors=None, title=None):
    """复用雷达组件绘制簇均值画像；均值/归一化口径与普通样本雷达图不同。"""
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        figure = Figure(figsize=(8.5, 5.4), dpi=100, layout="constrained")
        axis = figure.add_subplot(111, projection="polar")
        labels = [f"群体 {i+1}（簇 {label}）\nn={int(profile.counts.loc[label])}"
                  for i, label in enumerate(profile.normalized.index)]
        draw_radar_profiles(axis, profile.normalized, palette=palette, colors=colors, labels=labels, figure_legend=True)
        axis.set_yticks([0, .5, 1])
        axis.set_title(title or "聚类群体画像（簇均值 Min-Max）", fontsize=11, pad=22)
        figure.supxlabel("先求簇均值 → 逐特征跨簇 Min-Max\n常量=0；缺失/非有限值不计", fontsize=8)
        figure.dataomni_cluster_means = profile.means.copy(deep=True)
        figure.dataomni_cluster_normalized = profile.normalized.copy(deep=True)
        return figure


def _generate_chart(frame: pd.DataFrame, kind: str, x: str, y: str | None = None,
                   *, title: str | None = None, xlabel: str | None = None,
                   ylabel: str | None = None, palette: str = "Blues",
                   top_n: int = 15, color: str | None = None, colors=None,
                   size: str | None = None, hue: str | None = None,
                   features=None, aggregation=None, max_words=200, background_color="white",
                   primary=None, secondary=None, dual_y=True, mean_line=False,
                   data_labels=True, facet_layout="自动", share_x=False, share_y=False,
                   bins="auto", alpha=.45, multi_mode="facet", metric_kind="bar",
                   k_max=10, random_state=42, cancelled=lambda:False, progress=lambda *a:None) -> Figure:
    kind = CHART_TYPES.get(kind, kind)
    if kind not in CHART_TYPES.values():
        raise ValueError("不支持的图表类型。")
    if kind == "combo":
        if primary is None or secondary is None:
            raise ValueError("请配置主图/副图的图表类型与字段。")
        return generate_combo_chart(frame, primary, secondary, dual_y=dual_y, mean_line=mean_line,
                                    title=title, palette=palette, colors=colors)
    if kind == "kmeans_eval":
        from src.core.model_trainer import evaluate_kmeans
        from src.core.multifeature_charts import plot_kmeans_evaluation
        table = evaluate_kmeans(frame, features, max_k=k_max, random_state=random_state,
                                cancelled=cancelled, progress=progress)
        with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
            return plot_kmeans_evaluation(table, palette=palette, colors=colors, title=title)
    if kind in {"multi_box", "multi_hist", "multi_y"}:
        from src.core.multifeature_charts import generate_multifeature
        with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
            return generate_multifeature(frame, kind, features or [], x if kind=="multi_y" else hue,
                       aggregation=normalize_aggregation(aggregation) if aggregation else "mean",
                       palette=palette, colors=colors, color=color, title=title, xlabel=xlabel, ylabel=ylabel,
                       facet_layout=facet_layout, share_x=share_x, share_y=share_y, bins=bins, alpha=alpha,
                       multi_mode=multi_mode, metric_kind=metric_kind, cancelled=cancelled, progress=progress)
    if aggregation is not None:
        aggregation = normalize_aggregation(aggregation)
    if kind == "wordcloud":
        from src.core.text_analysis import text_columns
        if x not in text_columns(frame): raise ValueError("词云需要 object/string 文本字段。")
        return generate_wordcloud(frame[x], max_words=max_words, background_color=background_color,
                                  title=title, palette=palette, color=color, colors=colors)
    if kind in {"bar", "barh", "pie", "donut"} and not y and not hue:
        if frame.empty:
            raise ValueError("当前数据为空，请导入或恢复数据。")
        with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
            return _frequency_chart(frame, kind, x, title=title, xlabel=xlabel, ylabel=ylabel,
                                    palette=palette, color=color, colors=colors)
    from src.core.extended_charts import EXTENDED_KINDS, generate_extended
    if kind in EXTENDED_KINDS or (kind in {"pie", "bar"} and ((y and aggregation is not None) or hue)) or (kind in {"scatter", "box", "hist"} and hue):
        if frame.empty:
            raise ValueError("当前数据为空，请导入或恢复数据。")
        with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
            return generate_extended(frame, kind, x, y, size=size, hue=hue, features=features,
                                     aggregation=aggregation or "mean", palette=palette, color=color, colors=colors,
                                     title=title or next((label for label, value in CHART_TYPES.items() if value == kind), kind),
                                     xlabel=xlabel, ylabel=ylabel, top_n=top_n)
    if x not in frame or (kind == "scatter" and y not in frame):
        raise ValueError("请选择有效的图表字段；散点图需要 X、Y 两个字段。")
    if frame.empty:
        raise ValueError("当前数据为空，请导入或恢复数据。")
    if color is not None:
        try:
            to_rgba(color)
        except (ValueError, TypeError) as exc:
            raise ValueError("单色必须是有效的颜色名称或 #RRGGBB。") from exc
    if colors is not None:
        _colors(palette, 1, colors)
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        fig = Figure(figsize=(8, 4.8), dpi=100, layout="constrained")
        ax = fig.add_subplot(111)
        if kind in {"violin", "bubble"}:
            _advanced_chart(frame, kind, x, y, size, hue, palette, color, colors, ax)
        elif kind in {"pie", "bar"}:
            if top_n < 2:
                raise ValueError("展示类别数至少为 2。")
            counts = frame[x].dropna().astype(str).value_counts()
            if counts.empty:
                raise ValueError("所选字段全部缺失，无法绘图。")
            if len(counts) > top_n:
                others = int(counts.iloc[top_n - 1:].sum())
                counts = counts.iloc[:top_n - 1]
                label = "其余类别（合并）"
                while label in counts.index:
                    label += "*"
                counts.loc[label] = others
            chart_colors = [color]*len(counts) if kind == "bar" and color else _colors(palette, len(counts), colors)
            if kind == "pie":
                ax.pie(counts, labels=counts.index, autopct="%1.1f%%", startangle=90,
                       colors=chart_colors, wedgeprops={"edgecolor": "white"})
                ax.set_aspect("equal")
            else:
                ax.bar(range(len(counts)), counts.to_numpy(), color=chart_colors)
                ax.set_xticks(range(len(counts)), counts.index, rotation=35, ha="right")
                ax.set_ylabel(ylabel or "数量")
                ax.set_xlabel(xlabel or x)
        else:
            cols = list(dict.fromkeys([x, y] if kind == "scatter" else [x]))
            for col in cols:
                if not is_numeric_dtype(frame[col]) or is_bool_dtype(frame[col]):
                    raise ValueError(f"「{col}」需要是数值字段。")
            clean = frame[cols].replace([np.inf, -np.inf], np.nan).dropna()
            if clean.empty:
                raise ValueError("所选字段没有可绘制的有限数值。")
            if kind == "hist":
                sns.histplot(data=clean, x=x, bins="auto", color=color or _colors(palette, 1, colors)[0], ax=ax)
                ax.set_ylabel(ylabel or "频数")
            elif kind == "box":
                sns.boxplot(data=clean, y=x, color=color or _colors(palette, 1, colors)[0], ax=ax)
            else:
                ax.scatter(clean[x], clean[y], s=30, alpha=0.65,
                           c=[color or _colors(palette, 1, colors)[0]], edgecolors="none")
                ax.set_xlabel(xlabel or x)
                ax.set_ylabel(ylabel or y)
            ax.grid(axis="y", alpha=0.2)
            dropped = len(frame) - len(clean)
            if dropped:
                ax.text(0.99, 1.01, f"已略过 {dropped} 行缺失或非有限值", transform=ax.transAxes,
                        ha="right", fontsize=9, color="#525252")
        ax.set_title(title or f"{x}" + (f" 与 {y}" if kind in {"scatter", "violin", "bubble"} else ""), loc="left", pad=16)
        if xlabel and kind not in {"pie", "bar", "scatter"}:
            ax.set_xlabel(xlabel)
        if ylabel and kind not in {"pie", "scatter"}:
            ax.set_ylabel(ylabel)
        return fig


def perform_pca_and_plot(df, feature_cols, n_components=2, color_col=None):
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    """标准化全量有效样本再降维；仅绘图确定性抽样，不修改会话或训练模型。"""
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    features = list(feature_cols) if feature_cols is not None else []
    if len(features) < 2:
        raise ValueError("PCA 降维至少需要 2 个数值特征")
    if len(set(features)) != len(features) or any(c not in df for c in features):
        raise ValueError("PCA 特征字段重复或不存在，请重新选择。")
    if isinstance(n_components, bool) or n_components not in (2, 3):
        raise ValueError("PCA 降维维度仅支持 2 或 3。")
    n_components = int(n_components)
    if len(features) < n_components:
        raise ValueError(f"生成 {n_components}D PCA 至少需要 {n_components} 个数值特征。")
    _numeric(df, features)
    if color_col is not None and color_col not in df:
        raise ValueError("颜色分组字段不存在，请重新选择。")
    # 有效行掩码按位置同步颜色标签，避免重复索引导致错位；不对输入数据填充或覆盖。
    values = df[features].to_numpy(dtype=float, na_value=np.nan)
    valid = np.isfinite(values).all(axis=1)
    clean = values[valid]
    if len(clean) < n_components:
        raise ValueError(f"剔除缺失/非有限值后，至少需要 {n_components} 行有效样本。")
    standardized = StandardScaler().fit_transform(clean)
    if not np.isfinite(standardized).all() or not np.any(np.var(standardized, axis=0) > 0):
        raise ValueError("所选特征没有有效变化，无法计算 PCA 方差解释率。")
    pca = PCA(n_components=n_components, random_state=42)
    scores = pca.fit_transform(standardized)
    ratios = pca.explained_variance_ratio_.copy()
    if not np.isfinite(ratios).all():
        raise ValueError("数据数值范围异常，无法计算有效方差解释率，请先清洗。")
    groups = None
    if color_col is not None:
        raw = df[color_col].iloc[np.flatnonzero(valid)]
        # 缺失分组使用独立编码，不与同名的真实字符串类别混合。
        keys = [("missing",) if pd.isna(v) else (type(v).__name__, str(v)) for v in raw]
        unique = list(dict.fromkeys(keys))
        if len(unique) > 30:
            raise ValueError("颜色分组超过 30 类，请选择类别较少的字段或取消分组。")
        lookup = {key: i for i, key in enumerate(unique)}
        groups = np.asarray([lookup[key] for key in keys])
        labels = ["（分组缺失）" if key == ("missing",) else key[1] for key in unique]
    # 解释率按全部有效样本计算；大量点只在显示阶段均匀抽样以保持画布响应。
    draw_positions = np.linspace(0, len(scores)-1, min(len(scores), 20000), dtype=int)
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        figure = Figure(figsize=(8.5, 5.6), dpi=100, layout="constrained")
        axis = figure.add_subplot(111, projection="3d" if n_components == 3 else None)
        if groups is None:
            axis.scatter(*scores[draw_positions].T, s=22, alpha=.7, color="#0f62fe")
        else:
            for i, (label, shade) in enumerate(zip(labels, _colors("tab10", len(labels)))):
                positions = draw_positions[groups[draw_positions] == i]
                axis.scatter(*scores[positions].T, s=22, alpha=.75, color=shade, label=label)
            axis.legend(title=str(color_col), loc="best" if n_components == 2 else "upper left", fontsize=8)
        axis.set_xlabel(f"主成分1 ({ratios[0]:.2%})")
        axis.set_ylabel(f"主成分2 ({ratios[1]:.2%})")
        if n_components == 3:
            axis.set_zlabel(f"主成分3 ({ratios[2]:.2%})")
            # 3D 投影的轴标签不参与 constrained_layout，显式留出底部说明空间。
            figure.set_layout_engine(None)
            axis.set_position([.04, .26, .88, .58])
            for label_axis in (axis.xaxis, axis.yaxis, axis.zaxis):
                label_axis.label.set_fontsize(9)
                label_axis.labelpad = 2
        axis.set_title(f"PCA {n_components}D 降维分析 · 标准化特征", pad=16)
        notice = f"共生成{n_components}个主成分，累计方差解释率：{ratios.sum():.2%}"
        figure.supxlabel(notice + f"\n有效样本 {len(clean):,}/{len(df):,} · 略过缺失/非有限值 {int((~valid).sum()):,} 行 · 绘制 {len(draw_positions):,} 点", fontsize=9, **({'y':.02} if n_components == 3 else {}))
        figure.dataomni_pca = {"features": features, "explained_variance_ratio": ratios,
                               "scores": scores, "valid_positions": np.flatnonzero(valid),
                               "draw_positions": draw_positions, "n_components": n_components}
        figure.dataomni_chart_notice = notice
        figure.dataomni_report_name = f"PCA {n_components}D 降维分析（累计方差解释率 {ratios.sum():.2%}）"
        return figure, ratios


def generate_wordcloud(series, *, max_words=200, background_color="white", font_path=None,
                       title=None, palette="viridis", color=None, colors=None, stopwords=None) -> Figure:
    """用打包字体生成真实中文词云，频率快照附在 Figure 上供预览和导出。"""
    from wordcloud import WordCloud
    from matplotlib.colors import to_hex
    from matplotlib.font_manager import FontProperties
    from src.paths import WORDCLOUD_FONT
    from src.core.text_analysis import analyze_text
    if isinstance(max_words, bool) or not isinstance(max_words, (int, np.integer)) or not 1 <= max_words <= 1000:
        raise ValueError("最大词数应为 1–1000 的整数。")
    try:
        background = to_hex(to_rgba(background_color))
        shades = [to_hex(to_rgba(color))] if color else [to_hex(value) for value in _colors(palette, 12, colors)]
    except (ValueError, TypeError) as exc:
        raise ValueError("背景颜色或词云配色无效，请使用颜色名或 #RRGGBB。") from exc
    font_path = Path(font_path) if font_path is not None else WORDCLOUD_FONT
    if not font_path.is_file(): raise ValueError("中文词云字体缺失，请检查 assets/fonts 或重新安装程序。")
    analysis = analyze_text(series, stopwords=stopwords)
    def choose_color(*_args, **kwargs):
        return shades[kwargs["random_state"].randrange(len(shades))]
    cloud = WordCloud(font_path=str(font_path), width=1400, height=700, max_words=int(max_words),
                      background_color=background, color_func=choose_color, random_state=42,
                      collocations=False, prefer_horizontal=.9).generate_from_frequencies(analysis.frequencies)
    figure = Figure(figsize=(10, 5.6), dpi=100, layout="constrained")
    axis = figure.add_subplot(111)
    axis.imshow(cloud.to_array(), interpolation="bilinear")
    axis.axis("off")
    axis.set_title(title or "中文词云与文本分析", loc="left", fontproperties=FontProperties(fname=str(font_path)), pad=12)
    figure.supxlabel(f"有效文本 {analysis.valid_rows}/{analysis.input_rows} 行 · 不同词语 {len(analysis.frequencies)} 个 · 显示最多 {max_words} 词",
                     fontproperties=FontProperties(fname=str(font_path)), fontsize=9)
    figure.dataomni_text_analysis = analysis
    figure.dataomni_wordcloud_words = dict(cloud.words_)
    return figure


def generate_chart(*args,style=None,**kwargs):
    if style:
        from src.core.workflow_templates import validate_style
        value=validate_style(style)
        kwargs.update(title=value['title'] or None,xlabel=value['xlabel'] or None,ylabel=value['ylabel'] or None,palette=value['palette'],color=value['color'] or None,colors=value['colors'] or None)
    figure=_generate_chart(*args,**kwargs)
    if style:
        from src.core.workflow_templates import apply_figure_style
        apply_figure_style(figure,style)
    return figure


def save_chart(figure: Figure, path: str | Path, dpi: int = 180) -> Path:
    path = Path(path)
    if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".svg", ".pdf"}:
        raise ValueError("图片格式支持 PNG、JPG、SVG 或 PDF。")
    # 保留当前图表主题；强制白底会让深色主题的浅色标题/刻度在导出时不可见。
    original=figure.get_size_inches().copy()
    style=getattr(figure,'dataomni_style',None)
    try:
        if style:figure.set_size_inches(style['width'],style['height'],forward=False)
        figure.savefig(path, dpi=dpi, bbox_inches="tight", facecolor=figure.get_facecolor())
    finally:
        if style:figure.set_size_inches(original,forward=False)
    return path
