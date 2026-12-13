"""预览和查找的纯数据计算；不接触 Tk，以行位置定位，支持重复索引。"""
import numpy as np
from src.core.file_converter import summarize_data

MAX_PREVIEW_ROWS = 1000


def preview_limit(choice, custom="200"):
    if choice == "全部":
        return MAX_PREVIEW_ROWS
    if choice == "自定义":
        try:
            count = int(custom)
        except (ValueError, TypeError) as exc:
            raise ValueError("自定义预览行数必须是正整数。") from exc
        if count < 1:
            raise ValueError("自定义预览行数必须是正整数。")
        return min(count, MAX_PREVIEW_ROWS)
    return {"前10行": 10, "前50行": 50, "前100行": 100}.get(choice, 10)


def prepare_summary(frame):
    stats = summarize_data(frame)
    stats["缺失率"] = stats["缺失率"].map(lambda value: f"{value:.1%}")
    missing = frame.isna()
    return stats, int(missing.sum().sum()), int(missing.any(axis=1).sum())


def find_rows(frame, keyword):
    """字面量、不区分大小写搜索全部单元格，不复制整张字符串表。"""
    if not keyword.strip():
        raise ValueError("请输入查找关键词。")
    matches = np.zeros(len(frame), dtype=bool)
    for column in frame:
        matches |= frame[column].astype("string").str.contains(keyword, case=False, regex=False, na=False).to_numpy(dtype=bool)
    return np.flatnonzero(matches)
