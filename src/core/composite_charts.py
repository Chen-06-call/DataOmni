"""组合/拼图共享的聚合与 Axes 绘图，不依赖 pyplot/Tk，不修改输入表。"""
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from matplotlib.figure import Figure
from matplotlib import rc_context
from matplotlib.colors import LinearSegmentedColormap

AGGREGATIONS = {"不聚合": None, "平均值": "mean", "求和": "sum", "最大值": "max",
                "最小值": "min", "中位数": "median", "计数": "count"}
PANEL_TYPES = {"散点图": "scatter", "折线图": "line", "柱状图": "bar", "条形图": "barh"}


def normalize_aggregation(value):
    value = AGGREGATIONS.get(value, value)
    if value in (None, "", "none"):
        return None
    if value not in {"mean", "sum", "max", "min", "median", "count"}:
        raise ValueError("聚合方式支持平均值、求和、最大值、最小值、中位数、计数或不聚合。")
    return value


def aggregate_chart_data(df, x, y=None, aggregation=None, hue=None, color_col=None):
    """先按 X/分类分组再聚合 Y；无 Y 计记录，数值颜色按同组均值映射。"""
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    agg = normalize_aggregation(aggregation)
    wanted = list(dict.fromkeys(c for c in (x, y, hue, color_col) if c))
    if not x or any(c not in df for c in wanted):
        raise ValueError("请选择有效的 X、Y、颜色分组或颜色映射字段。")
    for c in (y, color_col):
        if c and (not is_numeric_dtype(df[c]) or is_bool_dtype(df[c])):
            raise ValueError(f"「{c}」需要是数值字段。")
    # 内部角色列避免用户字段名与聚合结果列冲突，也兼容 x==y/重复索引。
    local = pd.DataFrame({"x": df[x].to_numpy()})
    if y: local["value"] = df[y].to_numpy(dtype=float, na_value=np.nan)
    if hue: local["group"] = df[hue].to_numpy()
    if color_col: local["color"] = df[color_col].to_numpy(dtype=float, na_value=np.nan)
    local = local.replace([np.inf, -np.inf], np.nan)
    subset = ["x"] + (["group"] if hue else []) + (["value"] if y and agg != "count" else []) + (["color"] if color_col else [])
    clean = local.dropna(subset=subset)
    if clean.empty:
        raise ValueError("所选字段没有可绘制的有效数据。")
    if hue and clean["group"].nunique() > 30:
        raise ValueError("分类着色最多支持 30 类，请减少类别或取消分组。")
    keys = ["x"] + (["group"] if hue else [])
    group = clean.groupby(keys, sort=False, observed=True, dropna=False)
    if not y:
        table = group.size().rename("value").reset_index()
    elif agg:
        # count 明确计非空 Y；无 Y 才是记录数，不混淆两种统计。
        series = group["value"].count() if agg == "count" else group["value"].agg(agg)
        table = series.rename("value").reset_index()
    else:
        table = clean.copy()
    if color_col and (not y or agg):
        table = table.merge(group["color"].mean().rename("color").reset_index(), on=keys, how="left", validate="one_to_one")
    table.attrs["notice"] = (f"{'记录数' if not y else ('原始值' if agg is None else agg)}；"
                               f"有效 {len(clean):,}/{len(df):,} 行，略过 {len(df)-len(clean):,} 行；"
                               + ("颜色映射按同组均值" if color_col and agg else ""))
    return table


def _prepare(df, spec):
    spec = dict(spec)
    spec["kind"] = PANEL_TYPES.get(spec.get("kind", "bar"), spec.get("kind", "bar"))
    if spec["kind"] not in PANEL_TYPES.values():
        raise ValueError("组合/子图支持散点图、折线图、柱状图、条形图。")
    if spec["kind"] in {"scatter", "line"} and not spec.get("y"):
        raise ValueError("散点图和折线图需要选择 Y 数值字段。")
    if spec.get("color_col") and spec["kind"] != "scatter":
        raise ValueError("数值颜色映射仅适用于散点图。")
    if spec.get("color_col") and spec.get("hue"):
        raise ValueError("数值颜色映射与分类着色不能同时开启。")
    table = aggregate_chart_data(df, spec.get("x"), spec.get("y"), spec.get("aggregation"), spec.get("hue"), spec.get("color_col"))
    return spec, table


def _categories(tables):
    if all(is_numeric_dtype(t["x"]) and not is_bool_dtype(t["x"]) for t in tables):
        return None
    if any(is_numeric_dtype(t["x"]) and not is_bool_dtype(t["x"]) for t in tables):
        raise ValueError("共享 X 轴不能混用数值坐标与文本分类，请选择相同类型或取消共享。")
    values = list(dict.fromkeys(str(v) for t in tables for v in t["x"]))
    if len(values) > 50:
        raise ValueError("组合/子图分类超过 50 个，请先筛选或选择其他字段。")
    return values


def _draw(axis, spec, table, categories, shade, *, palette, colors, data_labels, prefix=""):
    from src.core.chart_generator import _colors
    cmap = LinearSegmentedColormap.from_list("DataOmniCombo", _colors(palette, max(2, len(colors or [])), colors) if colors else _colors(palette, 16))
    groups = list(table["group"].unique()) if "group" in table else [None]
    for i, group in enumerate(groups):
        part = table.loc[table["group"] == group].copy() if group is not None else table.copy()
        x = part["x"].map(lambda v: categories.index(str(v))).to_numpy() if categories is not None else part["x"].to_numpy()
        order = np.argsort(x, kind="stable")
        x, values = x[order], part["value"].to_numpy()[order]
        label = prefix + (str(group) if group is not None else str(spec.get("label") or spec.get("y") or "记录数"))
        color = _colors(palette, len(groups), colors)[i] if len(groups) > 1 else shade
        if spec["kind"] == "scatter":
            options = {"c": part["color"].to_numpy()[order], "cmap": cmap} if "color" in part else {"color": color}
            artist = axis.scatter(x, values, s=28, alpha=.8, label=label, edgecolors="none", **options)
            if "color" in part:
                axis.figure.colorbar(artist, ax=axis, label=str(spec["color_col"]), pad=.12, fraction=.045)
        elif spec["kind"] == "line":
            axis.plot(x, values, color=color, linewidth=1.8, marker="o" if len(values) < 40 else None, markersize=3, label=label)
        else:
            width = .8 / len(groups)
            positions = x-.4+width*(i+.5) if len(groups) > 1 else x
            bars = (axis.barh(positions, values, height=width, color=color, label=label) if spec["kind"] == "barh" else
                    axis.bar(positions, values, width=width, color=color, label=label))
            if data_labels:
                labels = axis.bar_label(bars, labels=[f"{value:,.3g}" for value in values], padding=3, fontsize=8)
                for text in labels: text.set_gid("dataomni-bar-label")
                axis.margins(x=.15 if spec["kind"] == "barh" else .05, y=.05 if spec["kind"] == "barh" else .18)
    value_label = str(spec.get("y") or "记录数")
    if spec["kind"] == "barh":
        axis.set_xlabel(value_label); axis.set_ylabel(str(spec["x"]))
        if categories is not None: axis.set_yticks(range(len(categories)), categories)
    else:
        axis.set_xlabel(str(spec["x"])); axis.set_ylabel(value_label)
        if categories is not None:
            axis.set_xticks(range(len(categories)), categories, rotation=45, ha="right")
    axis.grid(axis="x" if spec["kind"] == "barh" else "y", alpha=.18)
    axis.set_axisbelow(True)
    return axis.get_legend_handles_labels()


def generate_combo_chart(df, primary, secondary, *, dual_y=True, mean_line=False, title=None, palette="viridis", colors=None):
    """独立准备两组数据，在同一 X 坐标域叠加，双轴均值分别使用各自有效原始 Y。"""
    from src.core.chart_generator import _font, _colors
    first, table1 = _prepare(df, primary); second, table2 = _prepare(df, secondary)
    if "barh" in {first["kind"], second["kind"]}:
        raise ValueError("叠加图请使用散点、折线或柱状图；条形图可用于双图对比。")
    categories = _categories([table1, table2])
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        figure = Figure(figsize=(11, 6), dpi=100, layout="constrained")
        left = figure.add_subplot(111); right = left.twinx() if dual_y else left
        shades = _colors("tab10", 2, colors)
        _draw(left, first, table1, categories, shades[0], palette=palette, colors=colors, data_labels=True, prefix="主图 · ")
        _draw(right, second, table2, categories, shades[1], palette=palette, colors=colors, data_labels=True, prefix="副图 · ")
        means = []
        if mean_line:
            for axis, spec, table, shade, role in ((left, first, table1, shades[0], "主图"), (right, second, table2, shades[1], "副图")):
                if not spec.get("y"):
                    raise ValueError("总体均值参考线需要主图和副图均选择数值 Y。")
                # 先按该层所用 X/分组/颜色有效性筛选，再按原始 Y 计算；不取组均值的无权平均。
                raw = aggregate_chart_data(df, spec["x"], spec["y"], None, spec.get("hue"), spec.get("color_col"))
                mean = float(raw["value"].mean()); means.append(mean)
                axis.axhline(mean, linestyle="--", linewidth=1.3, color=shade, label=f"{role}总体均值 {mean:.3g}")
        handles1, labels1 = left.get_legend_handles_labels()
        handles2, labels2 = right.get_legend_handles_labels() if right is not left else ([], [])
        figure.legend(handles1+handles2, labels1+labels2, loc="outside upper center", ncol=2, fontsize=8)
        left.set_title(title or "组合叠加图", loc="left", pad=14)
        if not dual_y: left.set_ylabel(f"{first.get('y') or '记录数'} / {second.get('y') or '记录数'}")
        left.set_xlabel(str(first["x"]) if first["x"] == second["x"] else f"{first['x']} / {second['x']}")
        right.grid(False) if right is not left else None
        figure.supxlabel(f"主图：{table1.attrs['notice']}\n副图：{table2.attrs['notice']}" + ("；虚线=各层有效原始记录总体均值" if mean_line else ""), fontsize=8)
        figure.dataomni_composite = {"kind": "combo", "primary": table1, "secondary": table2, "means": means, "dual_y": bool(dual_y)}
        figure.dataomni_report_name = title or "组合叠加图"
        figure.dataomni_chart_notice = "组合叠加图已生成，可保存高清图片或生成报告"
        return figure


def generate_subplot_chart(df, left_spec, right_spec, *, share_x=False, share_y=False, data_labels=True, title=None, palette="tab10", colors=None):
    """同一 Figure 的真实 1×2 Axes，左右独立聚合；共享分类轴使用统一类别顺序。"""
    from src.core.chart_generator import _font, _colors
    specs, tables = zip(_prepare(df, left_spec), _prepare(df, right_spec))
    if (share_x or share_y) and (specs[0]["kind"] == "barh") != (specs[1]["kind"] == "barh"):
        raise ValueError("共享坐标轴时不能混用横向条形图与纵向图表。")
    shared_category_axis = (share_y if specs[0]["kind"] == "barh" else share_x)
    shared_categories = _categories(list(tables)) if shared_category_axis else None
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        figure = Figure(figsize=(12, 5.7), dpi=100, layout="constrained")
        axes = figure.subplots(1, 2, sharex=share_x, sharey=share_y)
        for i, (axis, spec, table, shade) in enumerate(zip(axes, specs, tables, _colors(palette, 2, colors))):
            categories = shared_categories if shared_category_axis else _categories([table])
            _draw(axis, spec, table, categories, shade, palette=palette, colors=colors, data_labels=data_labels)
            operation = "记录数" if not spec.get("y") else normalize_aggregation(spec.get("aggregation")) or "原始值"
            axis.set_title(spec.get("title") or f"{'左侧' if i == 0 else '右侧'} · {spec.get('y') or '分类数量'}（{operation}）", loc="left", pad=12)
            if spec.get("hue"): axis.legend(title=str(spec["hue"]), fontsize=8)
        figure.suptitle(title or "双图对比拼图", fontsize=13)
        figure.supxlabel(f"左：{tables[0].attrs['notice']}\n右：{tables[1].attrs['notice']}" + ("；共享 Y 轴，请留意指标量纲" if share_y else ""), fontsize=8)
        figure.dataomni_composite = {"kind": "subplots", "left": tables[0], "right": tables[1], "share_x": bool(share_x), "share_y": bool(share_y)}
        figure.dataomni_report_name = title or "双图对比拼图"
        figure.dataomni_chart_notice = "双图对比已生成，左右独立聚合，可保存高清图片或生成报告"
        return figure
