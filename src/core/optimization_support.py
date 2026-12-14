"""第三阶段辅助功能：质量快照、清洗审计日志、导出及剪贴板。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import ctypes
import io
import json
import platform
from typing import Any, Iterable

import pandas as pd


def summarize_quality(frame: pd.DataFrame | None) -> dict[str, Any]:
    """返回可比较的质量指标，空会话也能安全展示。"""
    if frame is None:
        return {"行数": 0, "列数": 0, "缺失值数量": 0, "缺失行数": 0, "重复值数量": 0, "完整率": 0.0}
    cells = int(frame.size)
    missing = int(frame.isna().sum().sum())
    return {
        "行数": int(len(frame)),
        "列数": int(len(frame.columns)),
        "缺失值数量": missing,
        "缺失行数": int(frame.isna().any(axis=1).sum()),
        "重复值数量": int(frame.duplicated().sum()),
        "完整率": round((cells - missing) / cells, 6) if cells else 0.0,
    }


def compare_quality(before: pd.DataFrame | None, after: pd.DataFrame | None) -> pd.DataFrame:
    """生成适合 Treeview 和导出的前后质量对比表。"""
    old, new = summarize_quality(before), summarize_quality(after)
    rows = []
    for name in ("行数", "列数", "缺失值数量", "缺失行数", "重复值数量", "完整率"):
        rows.append({"指标": name, "清洗前": old[name], "清洗后": new[name], "变化": new[name] - old[name]})
    return pd.DataFrame(rows)


def build_operation_record(operation_type: str, fields: Iterable[str] | str, parameters: Any,
                           before: pd.DataFrame | None, after: pd.DataFrame | None,
                           *, timestamp: str | None = None) -> dict[str, Any]:
    """创建稳定的结构化审计记录；参数使用 JSON 字符串便于 CSV/TXT 携带。"""
    field_text = fields if isinstance(fields, str) else ", ".join(map(str, fields))
    try:
        param_text = json.dumps(parameters, ensure_ascii=False, sort_keys=True, default=str)
    except TypeError:
        param_text = str(parameters)
    # 日志仅需要规模和缺失数，不能为四个字段反复触发整表 duplicated。
    before_missing = int(before.isna().sum().sum()) if before is not None else 0
    after_missing = int(after.isna().sum().sum()) if after is not None else 0
    return {
        "时间": timestamp or datetime.now().astimezone().isoformat(timespec="seconds"),
        "操作类型": operation_type,
        "字段": field_text,
        "参数": param_text,
        "清洗前行数": len(before) if before is not None else 0,
        "清洗后行数": len(after) if after is not None else 0,
        "清洗前缺失值": before_missing,
        "清洗后缺失值": after_missing,
    }


def records_frame(records: Iterable[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(list(records), columns=["时间", "操作类型", "字段", "参数", "清洗前行数", "清洗后行数", "清洗前缺失值", "清洗后缺失值"])


def export_operation_log(records: Iterable[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    frame = records_frame(records)
    if path.suffix.lower() == ".csv":
        frame.to_csv(path, index=False, encoding="utf-8-sig")
    elif path.suffix.lower() == ".txt":
        with path.open("w", encoding="utf-8") as output:
            frame.to_string(buf=output, index=False)
    else:
        raise ValueError("日志仅支持 CSV 或 TXT。")
    return path


def copy_figure_to_clipboard(figure) -> None:
    """Windows 使用 CF_DIB 写入位图；其他平台通过 Tk 图片通道尽力复制。"""
    if platform.system() != "Windows":
        raise RuntimeError("图表剪贴板复制目前仅支持 Windows。")
    try:
        from PIL import Image
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        canvas = FigureCanvasAgg(figure)
        canvas.draw()
        image = Image.frombuffer("RGBA", canvas.get_width_height(), canvas.buffer_rgba(), "raw", "RGBA", 0, 1).convert("RGB")
        output = io.BytesIO()
        image.save(output, "BMP")
        dib = output.getvalue()[14:]
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        # 显式声明句柄类型，避免 64 位 Windows 将 HGLOBAL 截断为默认 int。
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.EmptyClipboard.argtypes = []
        user32.EmptyClipboard.restype = ctypes.c_bool
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = ctypes.c_bool
        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.restype = ctypes.c_void_p
        hmem = kernel32.GlobalAlloc(0x0002, len(dib))
        if not hmem:
            raise OSError("无法分配剪贴板内存")
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            raise OSError("无法锁定剪贴板内存")
        ctypes.memmove(ptr, dib, len(dib))
        kernel32.GlobalUnlock(hmem)
        if not user32.OpenClipboard(None):
            kernel32.GlobalFree(hmem)
            raise OSError("无法打开系统剪贴板")
        try:
            user32.EmptyClipboard()
            if not user32.SetClipboardData(8, hmem):  # CF_DIB
                kernel32.GlobalFree(hmem)
                raise OSError("无法写入系统剪贴板")
            hmem = None
        finally:
            user32.CloseClipboard()
        if hmem:
            kernel32.GlobalFree(hmem)
    except Exception as exc:
        raise RuntimeError(f"复制图表失败：{exc}") from exc
