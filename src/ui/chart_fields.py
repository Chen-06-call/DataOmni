"""声明式图表参数与类型过滤；业务函数仍单独校验直接 API 输入。"""
from pandas.api.types import is_numeric_dtype, is_bool_dtype
from src.core.chart_generator import CHART_TYPES
from src.core.extended_charts import MULTI_KINDS

Y_KINDS = {"pie", "donut", "treemap", "bar", "barh", "grouped_bar", "stacked_bar",
           "scatter", "bubble", "violin", "strip", "swarm", "line", "area", "step", "stem", "hexbin"}
OPTIONAL_Y = {"pie", "donut", "treemap", "bar", "barh", "grouped_bar", "stacked_bar"}
CATEGORY_X = {"pie", "donut", "treemap", "bar", "barh", "grouped_bar", "stacked_bar", "violin", "strip", "swarm", "multi_y"}
HUE_KINDS = {"bar", "barh", "grouped_bar", "stacked_bar", "scatter", "bubble", "line", "area", "step",
             "stem", "pairplot", "radar", "kde", "ecdf", "hist", "box", "multi_box", "multi_hist"}
SPECIAL_MULTI = {"multi_box", "multi_hist", "multi_y", "kmeans_eval"}


def field_reasons(frame, kind, role):
    kind = CHART_TYPES.get(kind, kind)
    result = {}
    if frame is None: return result
    if kind in SPECIAL_MULTI and role in {"features", "hue"}:
        for column in frame.columns:
            numeric = is_numeric_dtype(frame[column]) and not is_bool_dtype(frame[column])
            if role == "features" and not numeric:
                result[column] = "多特征图的特征列表只接受数值字段"
            elif role == "hue" and numeric:
                result[column] = "分组/着色字段应为分类或文本字段"
        return result
    for column in frame.columns:
        numeric = is_numeric_dtype(frame[column]) and not is_bool_dtype(frame[column])
        want = "category" if role == "hue" or (role == "x" and kind in CATEGORY_X) else "numeric"
        if (want == "category" and numeric) or (want == "numeric" and not numeric):
            result[column] = ("该字段类型不适合当前图表：请选择分类/文本字段" if want == "category"
                              else "该字段类型不适合当前图表：请选择数值字段（可先清洗/编码）")
    return result
