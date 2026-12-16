"""本地离线看板：按角色隔离用户字段，显式记录统计/抽样口径。"""
from pathlib import Path
import tempfile
import uuid
import webbrowser
import html

import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype, is_datetime64_any_dtype


def generate_dashboard(df, config=None):
    try:
        import plotly.express as px
        from plotly.subplots import make_subplots
    except ImportError as exc:
        raise ValueError("缺少交互看板依赖 plotly，请安装后重试。") from exc
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    cfg = dict(config or {})
    numeric = [c for c in df if is_numeric_dtype(df[c]) and not is_bool_dtype(df[c])]
    if not numeric:
        raise ValueError("交互看板至少需要一个数值字段；请先清洗或编码数据。")
    category = cfg.get("category", next((c for c in df if c not in numeric), None))
    value = cfg.get("value", numeric[0])
    x = cfg.get("x", numeric[0]); y = cfg.get("y", numeric[1] if len(numeric) > 1 else numeric[0])
    time_col = cfg.get("time", next((c for c in df if is_datetime64_any_dtype(df[c])), None))
    for col in (value, x, y):
        if col not in numeric:
            raise ValueError(f"看板数值字段「{col}」不存在或不是数值类型。")
    for col in (category, time_col):
        if col is not None and col not in df:
            raise ValueError(f"看板字段「{col}」不存在。")
    template = cfg.get("template", "plotly_white")
    if template not in {"plotly_white", "plotly_dark"}:
        raise ValueError("看板主题仅支持 plotly_white 或 plotly_dark。")
    # 本地角色表兼容 x==y、多字段同名角色，不向用户数据写入内部列。
    table = pd.DataFrame({"X": df[x].to_numpy(dtype=float, na_value=np.nan),
                          "Y": df[y].to_numpy(dtype=float, na_value=np.nan),
                          "Value": df[value].to_numpy(dtype=float, na_value=np.nan),
                          "Row": np.arange(1, len(df)+1)})
    table.replace([np.inf, -np.inf], np.nan, inplace=True)
    table["Category"] = df[category].astype("string").fillna("（缺失）").to_numpy() if category is not None else "全部记录"
    # 图内文本经过转义，字段/分类中的 HTML 不作为网页标记执行。
    table["Category"] = table["Category"].map(lambda v: html.escape(str(v)))
    counts = table.Category.value_counts().head(20).rename_axis("Category").reset_index(name="Count")
    valid = table.dropna(subset=["X", "Y"])
    if valid.empty or table.Value.notna().sum() == 0:
        raise ValueError("所选数值字段没有可绘制的有限数值。")
    limit = 10000
    drawn = valid.iloc[np.linspace(0, len(valid)-1, min(limit, len(valid)), dtype=int)].copy()
    # 高基数颜色合并，避免每行一个 trace；频次始终按全表统计。
    top = table.Category.value_counts().head(12).index
    other = "（其余分类）"
    while other in set(table.Category): other += "*"
    drawn["Group"] = drawn.Category.where(drawn.Category.isin(top), other)
    label = lambda v: html.escape(str(v))
    titles = ("分类频次 · Top 20", f"数值分布 · {label(value)}", "多维散点 · 按类别着色", "趋势折线 · 按行序" if time_col is None else f"趋势折线 · {label(time_col)}")
    fig = make_subplots(rows=2, cols=2, subplot_titles=titles, vertical_spacing=.20, horizontal_spacing=.12)
    bar = px.bar(counts, x="Category", y="Count", labels={"Category": label(category or "分组"), "Count": "频次"}, template=template)
    hist = px.histogram(table.dropna(subset=["Value"]), x="Value", nbins=30, labels={"Value": label(value)}, template=template)
    scatter = px.scatter(drawn, x="X", y="Y", color="Group", hover_data=["Row", "Category"],
                         labels={"X": label(x), "Y": label(y), "Row": "原始行号", "Category": "分类", "Group": label(category or "分组")}, template=template)
    trend = table[["Value", "Row"]].copy()
    if time_col is None:
        trend["Time"] = trend.Row
    else:
        raw_time = df[time_col]
        trend["Time"] = raw_time.to_numpy()
        trend = trend.dropna(subset=["Time"])
        if is_numeric_dtype(raw_time) or is_datetime64_any_dtype(raw_time):
            trend = trend.sort_values("Time", kind="stable")
        else:
            trend["Time"] = trend.Time.map(lambda v: label(v))
    trend = trend.dropna(subset=["Value"])
    if len(trend) > limit: trend = trend.iloc[np.linspace(0, len(trend)-1, limit, dtype=int)]
    line = px.line(trend, x="Time", y="Value", hover_data=["Row"], labels={"Time": label(time_col or "原始行号"), "Value": label(value), "Row": "原始行号"}, template=template)
    for source, row, col in ((bar, 1, 1), (hist, 1, 2), (scatter, 2, 1), (line, 2, 2)):
        for trace in source.data:
            trace.showlegend = source is scatter
            trace.legendgroup = str(trace.name)
            fig.add_trace(trace, row=row, col=col)
    fig.update_xaxes(title_text=label(category or "分组"), tickangle=-30, row=1, col=1)
    fig.update_yaxes(title_text="记录数", row=1, col=1)
    fig.update_xaxes(title_text=label(value), row=1, col=2); fig.update_yaxes(title_text="频数", row=1, col=2)
    fig.update_xaxes(title_text=label(x), row=2, col=1); fig.update_yaxes(title_text=label(y), row=2, col=1)
    fig.update_xaxes(title_text=label(time_col or "原始行号"), row=2, col=2); fig.update_yaxes(title_text=label(value), row=2, col=2)
    note = (f"全表 {len(df):,} 行；频次显示前 {len(counts)} 类；分布按 {int(table.Value.notna().sum()):,} 个有限值统计。"
            f"散点 {len(drawn):,}/{len(valid):,} 个有效点，趋势 {len(trend):,} 点（各最多 {limit:,} 点均匀抽样）；"
            "悬浮查看字段/行号，拖拽框选缩放、双击复位、点击图例隐藏类别。四图独立交互，不联动筛选。")
    fig.update_layout(template=template, title=label(cfg.get("title", "DataOmni · 交互数据看板")), height=860,
                      legend_title_text=label(category or "分组"), margin=dict(l=65, r=35, t=95, b=75), dragmode="zoom", bargap=.15)
    path = Path(cfg["output"]) if cfg.get("output") else Path(tempfile.gettempdir()) / f"DataOmni_dashboard_{uuid.uuid4().hex}.html"
    if path.suffix.lower() != ".html": raise ValueError("交互看板请保存为 .html 文件。")
    path.parent.mkdir(parents=True, exist_ok=True)
    document = fig.to_html(include_plotlyjs=True, full_html=True, config={"responsive": True, "displaylogo": False, "scrollZoom": True})
    banner = f'<p style="font:14px sans-serif;padding:12px 30px;color:{"#ddd" if template == "plotly_dark" else "#444"}">{html.escape(note)}</p>'
    document = document.replace("<body>", f'<body style="margin:0;background:{"#111" if template == "plotly_dark" else "white"}">' + banner)
    selected = cfg.get("features")
    if selected:
        from src.core.multifeature_charts import _data
        values, selected, codes, labels = _data(df, selected, category)
        if codes is None:
            codes=np.zeros(len(values),dtype=int);labels=["全部"]
        local=values.copy();local.columns=[f"f{i}" for i in range(len(selected))]
        local["group"]=codes
        long=local.melt(id_vars="group",var_name="feature",value_name="value").dropna(subset=["value"])
        long=long[long.group>=0]
        long["feature"]=long.feature.map({f"f{i}":str(c) for i,c in enumerate(selected)})
        long["group"]=long.group.map(dict(enumerate(labels)))
        display=long.iloc[np.linspace(0,len(long)-1,min(len(long),20000),dtype=int)]
        grouped_hist=px.histogram(display,x="value",color="group",facet_col="feature",facet_col_wrap=2,
                                   barmode="overlay",opacity=.45,template=template,nbins=25,
                                   labels={"value":"数值","group":html.escape(str(category or "分组")),"feature":"特征"})
        grouped_hist.update_xaxes(matches=None,showticklabels=True);grouped_hist.update_yaxes(matches=None,showticklabels=True)
        grouped_hist.update_layout(height=max(500,320*int(np.ceil(len(selected)/2))),title="多特征分类分面直方图（最多 20000 个观测值用于网页显示）")
        section=grouped_hist.to_html(include_plotlyjs=False,full_html=False,config={"responsive":True,"displaylogo":False})
        document=document.replace("</body>",'<h2 style="font:20px sans-serif;padding:0 30px">多特征分类分面直方图</h2>'+section+"</body>")
    path.write_text(document, encoding="utf-8")
    if cfg.get("open_browser", True) and not webbrowser.open(path.resolve().as_uri()):
        raise ValueError(f"看板已保存，但未能打开默认浏览器，请手动打开：{path}")
    return path
