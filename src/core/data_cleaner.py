"""纯函数清洗接口：成功返回新 DataFrame，失败不修改输入。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import re
from pandas.api.types import is_numeric_dtype, is_bool_dtype


def mask_columns(frame, columns, keep_start=0, keep_end=0):
    """Mask string values, preserve nulls, and never modify the input."""
    if type(keep_start) is not int or type(keep_end) is not int or min(keep_start,keep_end)<0:
        raise ValueError('保留字符数必须是非负整数。')
    cols=_columns(frame,columns);result=frame.copy(deep=True)
    for col in cols:
        def mask(value):
            if pd.isna(value):return pd.NA
            text=str(value)
            if len(text)<=keep_start+keep_end:return '*'*len(text)
            return text[:keep_start]+'*'*(len(text)-keep_start-keep_end)+(text[-keep_end:] if keep_end else '')
        result[col]=result[col].map(mask).astype('string')
    return result


def bin_numeric_column(df: pd.DataFrame, column: str, bins: int = 5,
                       interval_labels: bool = True, output_column: str | None = None) -> pd.DataFrame:
    """等宽分箱；缺失保持缺失，不覆盖原列，标签为区间或从 1 开始的编号。"""
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique or column not in df:
        raise ValueError("请选择有效的数值字段。")
    if not is_numeric_dtype(df[column]) or is_bool_dtype(df[column]) or pd.api.types.is_complex_dtype(df[column]):
        raise ValueError("连续值分箱需要实数数值列。")
    if type(bins) is not int or not 2 <= bins <= 100:
        raise ValueError("分箱数量须为 2–100 的整数。")
    if type(interval_labels) is not bool: raise ValueError("区间标签选项无效。")
    name = output_column if output_column is not None else f"{column}_分箱"
    if not isinstance(name, str) or not name.strip() or name in df:
        raise ValueError("新列名不能为空或与现有列重名。")
    values = df[column].to_numpy(dtype=float, na_value=np.nan)
    valid = values[~np.isnan(values)]
    if not len(valid) or not np.isfinite(valid).all():
        raise ValueError("数值字段须包含有效数据，且不能含无穷值。")
    if np.unique(valid).size < 2: raise ValueError("常数列无法进行有意义的连续值分箱。")
    cut = pd.cut(df[column], bins=bins, include_lowest=True, precision=6,
                 labels=None if interval_labels else list(range(1, bins+1)))
    result = df.copy(deep=True)
    # 文本标签便于跨 CSV/Excel/报告导出；pd.NA 不转换成字符串 "nan"。
    result[name] = cut.astype("string")
    return result


def cross_categorical_columns(df: pd.DataFrame, first: str, second: str,
                               output_column: str | None = None, separator: str = " × ") -> pd.DataFrame:
    """两个分类值转义后组合，任一值缺失则新值缺失；原数据不变。"""
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    if first not in df or second not in df or first == second:
        raise ValueError("请选择两个不同的分类字段。")
    if any(is_numeric_dtype(df[c]) and not is_bool_dtype(df[c]) for c in (first, second)):
        raise ValueError("特征交叉需要分类字段；请先将连续数值分箱。")
    name = output_column if output_column is not None else f"{first}_{second}"
    if not isinstance(name, str) or not name.strip() or name in df:
        raise ValueError("新列名不能为空或与现有列重名。")
    if not isinstance(separator, str) or not separator or "\\" in separator:
        raise ValueError("交叉分隔符不能为空或含反斜杠。")
    def escaped(series):
        return series.astype('string').str.replace('\\', '\\\\', regex=False).str.replace(separator, '\\'+separator, regex=False)
    result = df.copy(deep=True)
    result[name] = escaped(df[first]) + separator + escaped(df[second])
    return result


def analyze_sentiment(frame: pd.DataFrame, column: str):
    """使用 SnowNLP 为中文文本追加分数与标签；返回副本及标签计数。"""
    if not isinstance(frame, pd.DataFrame) or frame.empty or not frame.columns.is_unique or column not in frame.columns:
        raise ValueError("请选择有效的文本字段。")
    if any(c in frame for c in ("Sentiment_Score", "Sentiment_Label")):
        raise ValueError("已存在 Sentiment_Score 或 Sentiment_Label 列，请先重命名，避免覆盖原数据。")
    if is_numeric_dtype(frame[column]) or is_bool_dtype(frame[column]):
        raise ValueError("情感分析需要文本字段，请选择中文评论等文本列。")
    try:
        from snownlp import SnowNLP
    except ImportError as exc:
        raise ValueError("缺少中文情感分析依赖 snownlp，请安装后重试。") from exc
    result = frame.copy(deep=True)
    scores, labels = [], []
    for value in result[column]:
        if not isinstance(value, str) or not value.strip():
            score, label = np.nan, "中性"
        else:
            try:
                score = float(SnowNLP(value).sentiments)
                if not np.isfinite(score) or not 0 <= score <= 1:
                    raise ValueError("模型得分超出有效范围")
            except Exception as exc:
                raise ValueError(f"文本字段「{column}」第 {len(scores)+1} 行无法完成情感分析。") from exc
            label = "正向" if score > .6 else "负向" if score < .4 else "中性"
        scores.append(score); labels.append(label)
    result["Sentiment_Score"] = scores
    result["Sentiment_Label"] = labels
    counts = pd.Series(labels, name="数量").value_counts().reindex(["正向", "中性", "负向"], fill_value=0)
    return result, counts


def explode_multivalue_column(df: pd.DataFrame, column: str, delimiter: str = ",",
                              remove_brackets: bool = True) -> pd.DataFrame:
    """按分隔符把一列多值文本拆成多行，保持其他列并复制到每个拆分值。

    该函数只操作副本；空值保留为一个空值单元，非文本值按字符串处理，
    不会把数据中的分隔符猜成别的字符。括号/引号清理只作用于每个单元格外层。
    """
    if not isinstance(df, pd.DataFrame) or not isinstance(column, str) or column not in df.columns:
        raise ValueError("请选择有效的多值字段。")
    if not isinstance(delimiter, str) or not delimiter:
        raise ValueError("分隔符不能为空。")
    if not isinstance(remove_brackets, bool):
        raise ValueError("remove_brackets 必须是布尔值。")

    def split_value(value):
        if isinstance(value, (list, tuple)):
            return list(value) or [np.nan]
        if pd.isna(value):
            return [value]
        text = str(value).strip()
        if remove_brackets:
            text = re.sub(r"^[\[\(\{]\s*|\s*[\]\)\}]$", "", text)
            text = re.sub(r"^(['\"])(.*)\1$", r"\2", text.strip())
        parts = [part.strip() for part in text.split(delimiter)]
        return [part.strip(" '\"") for part in parts] if remove_brackets else parts

    result = df.copy(deep=True)
    result[column] = result[column].map(split_value)
    result = result.explode(column, ignore_index=True)
    return result


def recommend_missing(frame: pd.DataFrame) -> pd.DataFrame:
    """全量按列诊断，不改输入；启发式建议不推断缺失机制或保证统计无偏。"""
    if not isinstance(frame, pd.DataFrame) or frame.empty or not frame.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")
    rows = []
    names = {"none": "无需处理", "drop_column": "删除列", "mean": "均值填充",
             "median": "中位数填充", "mode": "众数填充", "manual": "人工处理"}
    for name in frame:
        series = frame[name]
        count = int(series.isna().sum()); ratio = count / len(frame)
        strategy, reason, skew, fill = "none", "没有缺失值", None, None
        if ratio > .6:
            strategy, reason = "drop_column", "缺失率严格大于 60%；采纳会删除该列，可撤销"
        elif count:
            if is_numeric_dtype(series) and not is_bool_dtype(series):
                complex_values = pd.api.types.is_complex_dtype(series)
                values = series.dropna().to_numpy(dtype=complex if complex_values else float)
                if complex_values or not np.isfinite(values).all():
                    strategy, reason = "manual", "含非有限/复数值，先人工修正，避免自动改变有效值"
                else:
                    skew = float(series.skew()) if series.count() >= 3 else None
                    if skew is not None and not np.isfinite(skew): skew = None
                    # 样本不足无法可靠估偏时保守用中位数；阈值口径明确写入推荐依据。
                    strategy = "median" if skew is None or abs(skew) > 1 else "mean"
                    fill = float(series.median() if strategy == "median" else series.mean())
                    reason = ("有效样本不足 3，保守使用中位数" if series.count()<3 else "偏度不可可靠计算，保守使用中位数") if skew is None else f"偏度 {skew:.3f}；|偏度| {'>' if abs(skew)>1 else '≤'} 1"
                    if not np.isfinite(fill):
                        strategy, fill, reason = "manual", None, "统计量溢出，请先人工检查极端数值"
            elif isinstance(series.dtype, pd.DatetimeTZDtype) or pd.api.types.is_datetime64_any_dtype(series):
                strategy, reason = "manual", "日期填充依赖业务时间规则，请人工处理"
            else:
                modes = series.mode(dropna=True)
                if modes.empty:
                    strategy, reason = "manual", "没有可用众数"
                else:
                    strategy, fill = "mode", modes.iloc[0]
                    reason = "文本/类别/布尔使用众数；并列众数取 Pandas 返回的首项"
        rows.append({"字段": name, "类型": str(series.dtype), "缺失数": count, "缺失率": ratio,
                     "偏度": skew, "推荐操作": names[strategy], "填充值": fill, "依据": reason, "策略": strategy})
    return pd.DataFrame(rows)


def apply_missing_recommendations(frame: pd.DataFrame) -> pd.DataFrame:
    """重新计算建议并在副本一次完成；任何失败均不修改输入或提交部分结果。"""
    plan = recommend_missing(frame)
    drops = plan.loc[plan["策略"] == "drop_column", "字段"].tolist()
    if len(drops) == len(frame.columns):
        raise ValueError("全部字段都将被删除；请先手动保留或填充至少一个字段。")
    result = frame.drop(columns=drops).copy(deep=True)
    for row in plan.to_dict("records"):
        if row["策略"] in {"mean", "median", "mode"}:
            result = handle_missing(result, row["策略"], [row["字段"]])
    return result


def _columns(frame, columns):
    selected = list(frame.columns if columns is None else columns)
    if not selected:
        raise ValueError("请至少选择一个目标字段。")
    if len(set(selected)) != len(selected) or any(c not in frame for c in selected):
        raise ValueError("目标字段不存在或重复，请重新选择。")
    return selected


def _numeric(frame, columns):
    cols = _columns(frame, columns)
    for col in cols:
        if not is_numeric_dtype(frame[col]) or is_bool_dtype(frame[col]):
            raise ValueError(f"字段「{col}」不是数值字段。")
        if np.isinf(frame[col].dropna().to_numpy(dtype=float)).any():
            raise ValueError(f"字段「{col}」含无穷值，请先修正源数据。")
    return cols


def handle_missing(frame: pd.DataFrame, strategy: str, columns=None, value=None) -> pd.DataFrame:
    cols = _columns(frame, columns)
    if strategy == "drop":
        return frame.dropna(subset=cols).copy()
    if strategy not in {"mean", "median", "mode", "custom"}:
        raise ValueError("未知缺失值处理方式。")
    if strategy in {"mean", "median"}:
        _numeric(frame, cols)
    result = frame.copy(deep=True)
    for col in cols:
        if not result[col].isna().any():
            continue
        series = result[col]
        if strategy == "custom":
            fill = value
            if fill is None or pd.isna(fill):
                raise ValueError("请提供非空的自定义填充值。")
            if is_numeric_dtype(series):
                try:
                    fill = float(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"「{col}」需要数值填充值。") from exc
                if not np.isfinite(fill):
                    raise ValueError("数值填充值必须是有限数。")
                series = series.astype(float)
        elif strategy == "mode":
            modes = series.mode(dropna=True)
            if modes.empty:
                raise ValueError(f"「{col}」全部缺失，无法计算众数；请使用自定义填充。")
            fill = modes.iloc[0]
        else:
            fill = series.mean() if strategy == "mean" else series.median()
            if pd.isna(fill):
                raise ValueError(f"「{col}」全部缺失，无法计算统计量。")
            series = series.astype(float)
        try:
            result[col] = series.fillna(fill)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"「{col}」与填充值类型不兼容。") from exc
    return result


def detect_outliers(frame: pd.DataFrame, columns=None, method: str = "iqr") -> pd.DataFrame:
    """返回逐单元格布尔掩码；缺失值、常数列、单样本不判为异常。3σ 用总体标准差。"""
    cols = _numeric(frame, columns)
    if method not in {"iqr", "3sigma"}:
        raise ValueError("异常值方法仅支持 iqr 或 3sigma。")
    result = pd.DataFrame(False, index=frame.index, columns=cols)
    for col in cols:
        s = frame[col]
        if method == "iqr":
            q1, q3 = s.quantile([0.25, 0.75])
            lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        else:
            mean, std = s.mean(), s.std(ddof=0)
            lo, hi = mean - 3 * std, mean + 3 * std
        result[col] = ((s < lo) | (s > hi)).fillna(False)
    return result


def handle_outliers(frame: pd.DataFrame, columns=None, method="iqr", action="drop") -> pd.DataFrame:
    mask = detect_outliers(frame, columns, method)
    result = frame.copy(deep=True)
    if action == "drop":
        return result.loc[~mask.any(axis=1)].copy()
    if action == "median":
        for col in mask:
            if not mask[col].any():
                continue
            fill = frame.loc[~mask[col], col].median()
            if pd.isna(fill):
                raise ValueError(f"「{col}」没有可用于替换异常值的正常样本。")
            result[col] = result[col].astype(float).mask(mask[col], fill)
        return result
    raise ValueError("异常值处理仅支持删除行或正常样本中位数替换。")


def remove_duplicates(frame: pd.DataFrame, columns=None) -> pd.DataFrame:
    return frame.drop_duplicates(subset=None if columns is None else _columns(frame, columns)).copy()


def normalize_data(frame: pd.DataFrame, columns=None) -> pd.DataFrame:
    result = frame.copy(deep=True)
    for col in _numeric(frame, columns):
        s = frame[col].astype(float)
        span = s.max() - s.min()
        result[col] = (s - s.min()) / span if span != 0 else s.where(s.isna(), 0.0)
    return result


def one_hot_encode(frame: pd.DataFrame, columns=None, max_categories=200) -> pd.DataFrame:
    cols = _columns(frame, columns)
    if any(frame[c].nunique(dropna=False) > max_categories for c in cols):
        raise ValueError(f"单字段类别超过 {max_categories}，请减少类别后再编码。")
    result = pd.get_dummies(frame.copy(), columns=cols, dummy_na=True, dtype=int)
    if not result.columns.is_unique:
        raise ValueError("独热编码生成了重复字段名，请重命名源字段或类别后重试。")
    return result


def label_encode(frame: pd.DataFrame, columns=None) -> tuple[pd.DataFrame, dict]:
    """按首次出现顺序编码，缺失=-1；同时返回映射，便于后续建模复用。"""
    result, mappings = frame.copy(deep=True), {}
    for col in _columns(frame, columns):
        codes, uniques = pd.factorize(frame[col], sort=False)
        result[col] = codes
        mappings[col] = {value: i for i, value in enumerate(uniques.tolist())}
    return result, mappings
