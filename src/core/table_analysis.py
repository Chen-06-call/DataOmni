"""Literal typed filters and pivot computation; independent of Tk and session state."""
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype

OPERATORS = ['>=', '<=', '>', '<', 'between', '等于', '文本包含', '为空', '非空']
AGGREGATIONS = {'均值': 'mean', '求和': 'sum', '计数': 'count', '最大': 'max', '最小': 'min'}


def filter_frame(frame, conditions, combine='AND'):
    if combine not in ('AND', 'OR'): raise ValueError('条件组合请选择 AND 或 OR。')
    if not conditions: raise ValueError('请至少添加一条条件。')
    masks = []
    for rule in conditions:
        column, operator = rule.get('column'), rule.get('operator')
        if column not in frame or operator not in OPERATORS: raise ValueError('筛选字段或条件无效。')
        series = frame[column]; value = rule.get('value', '')
        if operator == '为空': mask = series.isna()
        elif operator == '非空': mask = series.notna()
        elif operator == '文本包含':
            if not str(value): raise ValueError('文本包含条件不能为空。')
            mask = series.astype('string').str.contains(str(value), regex=False, case=False, na=False)
        elif operator in ('>=', '<=', '>', '<', 'between') or (operator == '等于' and is_numeric_dtype(series) and not is_bool_dtype(series)):
            if not is_numeric_dtype(series) or is_bool_dtype(series): raise ValueError(f'字段「{column}」需要数值类型。')
            try:
                number = float(value)
                upper = float(rule.get('upper', '')) if operator == 'between' else number
            except (TypeError, ValueError) as exc: raise ValueError('比较值须为有效数值。') from exc
            if not np.isfinite([number, upper]).all(): raise ValueError('比较值须为有限数值。')
            if operator == 'between':
                if number > upper: raise ValueError('区间下界不能大于上界。')
                mask = series.between(number, upper)
            else:
                mask = {'>=': series.ge, '<=': series.le, '>': series.gt, '<': series.lt, '等于': series.eq}[operator](number)
        else: mask = series.astype('string').eq(str(value))
        masks.append(mask.fillna(False).to_numpy(dtype=bool))
    selected = np.logical_and.reduce(masks) if combine == 'AND' else np.logical_or.reduce(masks)
    return frame.iloc[np.flatnonzero(selected)].copy(deep=True)


def create_pivot(frame, row, column, value, aggregation='均值'):
    if any(c not in frame for c in (row, column, value)): raise ValueError('请选择有效的行、列和指标字段。')
    if row == column: raise ValueError('行维度与列维度请选择不同字段。')
    if aggregation not in AGGREGATIONS: raise ValueError('聚合方式无效。')
    if aggregation != '计数' and (not is_numeric_dtype(frame[value]) or is_bool_dtype(frame[value])):
        raise ValueError('该聚合方式需要数值指标；文本指标可选计数。')
    if frame[row].nunique(dropna=False)*frame[column].nunique(dropna=False)>100_000:
        raise ValueError('透视结果过大，请先筛选数据或减少维度类别。')
    # Named temporary columns allow a value field to also be a dimension.
    data = pd.DataFrame({'_row':frame[row].array, '_col':frame[column].array, '_val':frame[value].array})
    table = data.pivot_table(index='_row', columns='_col', values='_val',
                             aggfunc=AGGREGATIONS[aggregation], observed=True, dropna=False, sort=False)
    if table.empty: raise ValueError('没有可汇总的数据，请检查缺失值或筛选条件。')
    table.index.name = str(row); table.columns.name = str(column)
    return table


def pivot_export_frame(table):
    result = table.copy(); result.columns = [str(c) for c in result.columns]
    label = str(table.index.name or '行维度')
    while label in result.columns: label += '_维度'
    result.index.name = label
    return result.reset_index()


def pivot_heatmap(table):
    if table.shape[0] > 100 or table.shape[1] > 100: raise ValueError('热力图每个维度最多 100 类，请先筛选。')
    from matplotlib.figure import Figure
    from matplotlib import rc_context
    import seaborn as sns
    from src.core.chart_generator import _font
    with rc_context({'font.family': _font(), 'axes.unicode_minus':False}):
        figure = Figure(figsize=(10,6), layout='constrained')
        ax = figure.add_subplot(111)
        sns.heatmap(table.astype(float), ax=ax, cmap='Blues', annot=table.size<=100, fmt='.3g')
        ax.set_title('数据透视热力图'); ax.tick_params(axis='x', labelrotation=45)
    figure.dataomni_pivot = True
    return figure
