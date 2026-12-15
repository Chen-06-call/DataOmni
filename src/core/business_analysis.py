"""只读业务分析。所有日期均按交易记录的本地日历日统计。"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FREQUENCIES = {"日": "D", "周": "W-SUN", "月": "ME", "季度": "QE", "年": "YE"}
AGGREGATIONS = {"求和": "sum", "均值": "mean", "计数": "count", "最大值": "max", "最小值": "min"}


@dataclass
class RFMResult:
    detail: pd.DataFrame
    summary: pd.DataFrame
    figure: object
    reference_date: pd.Timestamp
    invalid_dates: int
    used_amount: bool
    notes: list[str]


@dataclass
class TimeSeriesResult:
    table: pd.DataFrame
    figure: object
    invalid_dates: int
    frequency: str
    aggregation: str
    notes: list[str]


def _check(frame, **fields):
    if frame is None or frame.empty:
        raise ValueError("没有可分析的记录，请先导入交易数据。")
    if not frame.columns.is_unique:
        raise ValueError("有重名列，请先修改重复的表头。")
    names = []
    for label, name in fields.items():
        if name is None:
            continue
        if not name or name not in frame.columns:
            raise ValueError(f"缺少{label}“{name}”，请检查表头并重新选择。")
        if name in names:
            raise ValueError(f"{label}与其他字段重复，请选择不同的列。")
        names.append(name)


def _calendar_days(series):
    # 字符串化避免数字列被当作 Unix 纳秒，先去掉时区偏移，以保留交易当地日期。
    s = series.reset_index(drop=True).astype("string").str.strip()
    s = s.str.replace(r"^(\d{8})\.0+$", r"\1", regex=True)
    s = s.str.replace("年", "-").str.replace("月", "-").str.replace("日", "")
    s = s.str.replace(r"(?<=\d)([Zz]|[+-]\d{2}:?\d{2})$", "", regex=True)
    s = s.where(s.str.contains(r"\d{4}", na=False) & ~s.str.fullmatch(r"\d{1,7}|\d{9,}"))
    parsed = pd.to_datetime(s, format="mixed", errors="coerce", utc=True)
    return parsed.dt.tz_localize(None).dt.normalize()


def _dates(frame, date_col):
    dates = _calendar_days(frame[date_col])
    invalid = int(dates.isna().sum())
    if invalid == len(frame):
        raise ValueError(f"“{date_col}”中没有可解析的日期，请选择交易日期列或使用 2026-12-15 这样的格式。")
    notes = [f"已跳过 {invalid:,} 行无效日期。"] if invalid else []
    return dates, invalid, notes


def _numbers(series):
    return pd.to_numeric(series.reset_index(drop=True), errors="coerce").replace([np.inf, -np.inf], np.nan)


def _score_high(values):
    """相同值共享平均名次，各组中点落入五个等宽分位区间之一。"""
    return (((values.rank(method="average") - .5) / len(values)) * 5).astype(int) + 1


def calculate_rfm(frame: pd.DataFrame, customer_col: str, date_col: str,
                  amount_col: str | None = None, reference_date=None) -> RFMResult:
    """统计截至基准日（含）的交易。缺少金额时只按 R、F 评分。"""
    _check(frame, 客户标识列=customer_col or "", 交易日期列=date_col or "", 交易金额列=amount_col or None)
    dates, invalid, notes = _dates(frame, date_col)
    reference = dates.max()
    if reference_date is not None and str(reference_date).strip():
        reference = _calendar_days(pd.Series([reference_date])).iloc[0]
        if pd.isna(reference):
            raise ValueError("统计基准日期无法解析，请输入 2026-12-15 这样的日期或留空。")
    customers = frame[customer_col].reset_index(drop=True)
    missing = customers.astype("string").str.strip().fillna("").eq("")
    later = dates > reference
    if later.any():
        notes.append(f"已排除基准日后的 {later.sum():,} 笔交易。")
    eligible = dates.notna() & ~later
    if (eligible & missing).any():
        notes.append(f"已跳过 {(eligible & missing).sum():,} 行空客户标识。")
    keep = eligible & ~missing
    if not keep.any():
        raise ValueError("基准日及之前没有有效交易，请检查客户标识和基准日期。")
    transactions = pd.DataFrame({"customer": customers[keep], "date": dates[keep]})
    if amount_col:
        amounts = _numbers(frame[amount_col])[keep]
        if amounts.isna().any():
            raise ValueError(f"“{amount_col}”有 {amounts.isna().sum()} 笔金额为空或不是数值，请先清洗或留空金额列按 RF 分层。")
        transactions["amount"] = amounts
    else:
        notes.append("未选择金额列，仅按 R 和 F 评分（2–10 分）。")

    grouped = transactions.groupby("customer", sort=False, observed=True)
    detail = pd.DataFrame({"R": (reference - grouped.date.max()).dt.days, "F": grouped.size()})
    if amount_col:
        detail["M"] = grouped.amount.sum()
    detail["R_score"] = r = _score_high(-detail["R"])
    detail["F_score"] = f = _score_high(detail["F"])
    total = r + f
    valuable = (r >= 4) & (f >= 4)
    if amount_col:
        detail["M_score"] = _score_high(detail["M"])
        total = total + detail["M_score"]
        valuable &= detail["M_score"] >= 4
    detail["RFM_score" if amount_col else "RF_score"] = total
    labels = ["重要价值客户", "流失预警客户", "重要保持客户", "重要发展客户", "沉睡客户", "一般价值客户"]
    detail["客户分层"] = np.select(
        [valuable, (r <= 2) & (f >= 4), (r >= 4) & (f >= 3), r >= 4, (r <= 2) & (f <= 2)],
        labels[:-1], default=labels[-1])
    id_name = customer_col if customer_col not in detail.columns else "客户标识"
    detail = detail.rename_axis(id_name).reset_index()
    layers = detail.groupby("客户分层", sort=False)
    summary = layers[["R", "F", "M"] if amount_col else ["R", "F"]].mean().add_prefix("平均")
    summary.insert(0, "客户数", layers.size())
    summary.insert(1, "占比", summary["客户数"] / len(detail))
    summary = summary.sort_values("客户数", ascending=False, kind="stable").reset_index()
    figure = _plot(summary, "RFM 客户分层" if amount_col else "RF 客户分层")
    return RFMResult(detail, summary, figure, reference, invalid, bool(amount_col), notes)


def resample_time_series(frame: pd.DataFrame, date_col: str, value_col: str | None = None,
                         frequency="月", aggregation="求和", moving_average=None) -> TimeSeriesResult:
    _check(frame, 日期列=date_col or "", 数值列=value_col or None)
    if frequency not in FREQUENCIES or aggregation not in AGGREGATIONS:
        raise ValueError("请选择有效的重采样粒度和聚合方式。")
    dates, invalid, notes = _dates(frame, date_col)
    if value_col:
        values = _numbers(frame[value_col])
        missing = int((dates.notna() & values.isna()).sum())
        if missing == len(frame) - invalid:
            raise ValueError(f"“{value_col}”没有有效数值，请检查数据或留空按记录计数。")
        if missing:
            notes.append(f"已忽略 {missing:,} 个空值或非数值。")
    else:
        values = pd.Series(1, index=dates.index)
        aggregation = "计数"
        notes.append("未选择数值列，按记录数统计。")
    valid = dates.notna()
    series = values[valid].set_axis(pd.DatetimeIndex(dates[valid], name="日期"))
    resampler = series.resample(FREQUENCIES[frequency])
    table = resampler.agg(AGGREGATIONS[aggregation]).rename("数值").reset_index()
    if moving_average is not None and str(moving_average).strip():
        if not str(moving_average).strip().isdecimal() or not 2 <= int(moving_average) <= 10000:
            raise ValueError("移动平均窗口请输入 2 到 10000 之间的整数，或留空关闭。")
        table["移动平均"] = table["数值"].rolling(int(moving_average), min_periods=1).mean()
    metric = f"{value_col} · {aggregation}" if value_col else "记录数"
    figure = _plot(table, f"{metric}（按{frequency}）", moving_average)
    return TimeSeriesResult(table, figure, invalid, frequency, aggregation, notes)


def _plot(table, title, window=None):
    from matplotlib import rc_context, dates as mdates
    from matplotlib.figure import Figure
    from src.core.chart_generator import _font

    with rc_context({"font.family": _font(), "axes.unicode_minus": False}):
        figure = Figure(figsize=(8, 3.9), layout="constrained")
        axis = figure.subplots()
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=.2)
        axis.spines[["top", "right"]].set_visible(False)
        if "客户分层" in table:
            palette = {"重要价值客户": "#0f62fe", "重要保持客户": "#4589ff", "重要发展客户": "#009d9a",
                       "流失预警客户": "#e66a30", "沉睡客户": "#8d8d8d", "一般价值客户": "#8a60d6"}
            bars = axis.bar(table["客户分层"], table["客户数"], width=.58, color=table["客户分层"].map(palette))
            axis.margins(y=.25)
            axis.set_ylabel("客户数")
            labels = [f"{n:,}  ({p:.1%})" for n, p in zip(table["客户数"], table["占比"])]
            for text in axis.bar_label(bars, labels=labels, padding=4, fontsize=9):
                text.set_gid("dataomni-bar-label")
            axis.tick_params(axis="x", labelsize=9)
        else:
            axis.plot(table["日期"], table["数值"], marker="o" if len(table) <= 60 else None,
                      markersize=4, color="#2773ec", label="汇总值")
            if "移动平均" in table:
                axis.plot(table["日期"], table["移动平均"], color="#e66a30", linestyle="--",
                          linewidth=2, label=f"{window} 期移动平均")
            axis.legend(loc="best")
            axis.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=7))
            axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
            axis.tick_params(axis="x", labelrotation=25, labelsize=9)
            if len(table) == 1:
                day = table["日期"].iloc[0]
                axis.set_xticks([day])
        axis.set_title(title, loc="left", pad=10, fontsize=12, weight="bold")
        figure.dataomni_report_name = title
        return figure
