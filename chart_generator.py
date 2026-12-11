"""无 pyplot 全局状态的图表接口，可独立测试或嵌入 Tkinter。"""
from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import font_manager, rc_context
from matplotlib.figure import Figure
from pandas.api.types import is_numeric_dtype, is_bool_dtype

CHART_TYPES = {"饼图": "pie", "柱状图": "bar", "直方图": "hist", "箱线图": "box", "散点图": "scatter"}


def _font():
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return next((f for f in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans") if f in installed), "DejaVu Sans")


def generate_chart(frame: pd.DataFrame, kind: str, x: str, y: str | None = None,
                   *, title: str | None = None, xlabel: str | None = None,
                   ylabel: str | None = None, palette: str = "Blues",
                   top_n: int = 15) -> Figure:
    kind = CHART_TYPES.get(kind, kind)
    if kind not in CHART_TYPES.values():
        raise ValueError("不支持的图表类型。")
    if x not in frame or (kind == "scatter" and y not in frame):
        raise ValueError("请选择有效的图表字段；散点图需要 X、Y 两个字段。")
    if frame.empty:
        raise ValueError("当前数据为空，请导入或恢复数据。")
    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        fig = Figure(figsize=(8, 4.8), dpi=100, layout="constrained")
        ax = fig.add_subplot(111)
        if kind in {"pie", "bar"}:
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
            colors = sns.color_palette(palette, n_colors=len(counts))
            if kind == "pie":
                ax.pie(counts, labels=counts.index, autopct="%1.1f%%", startangle=90,
                       colors=colors, wedgeprops={"edgecolor": "white"})
                ax.set_aspect("equal")
            else:
                ax.bar(range(len(counts)), counts.to_numpy(), color=colors)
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
                sns.histplot(data=clean, x=x, bins="auto", color=sns.color_palette(palette, n_colors=1)[0], ax=ax)
                ax.set_ylabel(ylabel or "频数")
            elif kind == "box":
                sns.boxplot(data=clean, y=x, color=sns.color_palette(palette, n_colors=1)[0], ax=ax)
            else:
                ax.scatter(clean[x], clean[y], s=30, alpha=0.65,
                           c=[sns.color_palette(palette, n_colors=1)[0]], edgecolors="none")
                ax.set_xlabel(xlabel or x)
                ax.set_ylabel(ylabel or y)
            ax.grid(axis="y", alpha=0.2)
            dropped = len(frame) - len(clean)
            if dropped:
                ax.text(0.99, 1.01, f"已略过 {dropped} 行缺失或非有限值", transform=ax.transAxes,
                        ha="right", fontsize=9, color="#525252")
        ax.set_title(title or f"{x}" + (f" 与 {y}" if kind == "scatter" else ""), loc="left", pad=16)
        if xlabel and kind not in {"pie", "bar", "scatter"}:
            ax.set_xlabel(xlabel)
        if ylabel and kind not in {"pie", "scatter"}:
            ax.set_ylabel(ylabel)
        return fig


def save_chart(figure: Figure, path: str | Path, dpi: int = 180) -> Path:
    path = Path(path)
    if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".svg", ".pdf"}:
        raise ValueError("图片格式支持 PNG、JPG、SVG 或 PDF。")
    figure.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    return path
