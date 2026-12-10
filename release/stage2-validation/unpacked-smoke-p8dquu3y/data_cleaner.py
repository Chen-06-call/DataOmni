"""纯函数清洗接口：成功返回新 DataFrame，失败不修改输入。"""
from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype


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
