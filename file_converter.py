"""通用表格读写。行号为物理行，从 1 开始；不依赖 GUI。"""
from __future__ import annotations

import csv
import io
import os
import tempfile
import warnings
from pathlib import Path

import chardet
import pandas as pd


def detect_encoding(path: str | Path, encoding: str | None = None) -> str:
    """严格解码；Windows 中文 ANSI 通常是 GBK，西文 ANSI 通常是 cp1252。"""
    raw = Path(path).read_bytes()
    if encoding and encoding.lower() != "auto":
        raw.decode(encoding)
        return encoding
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    candidates = ["utf-8-sig", "gb18030"]
    detected = chardet.detect(raw).get("encoding")
    if detected:
        candidates.append(detected)
    candidates.append("cp1252")
    for candidate in dict.fromkeys(candidates):
        try:
            raw.decode(candidate)
            return candidate
        except UnicodeError:
            continue
    raise ValueError("无法识别文件编码，请手动选择编码。")


def detect_delimiter(text: str) -> str:
    if not text.strip():
        raise ValueError("文件没有可读取的数据。")
    try:
        return csv.Sniffer().sniff(text[:65536], delimiters=",\t;| ").delimiter
    except csv.Error:
        # 单列文件也是合法表格；绝不丢弃或静默跳过坏行。
        return ","


def read_text(path: str | Path, *, delimiter: str | None = None,
              encoding: str | None = None, header_row: int | None = 1,
              data_start_row: int | None = None, nrows: int | None = None) -> pd.DataFrame:
    """读取 TXT/CSV。header_row=None 表示无表头；支持表头和数据之间的说明行。"""
    if header_row is not None and (not isinstance(header_row, int) or header_row < 1):
        raise ValueError("表头行必须为大于等于 1 的整数，或选择无表头。")
    start = data_start_row if data_start_row is not None else (header_row + 1 if header_row else 1)
    if not isinstance(start, int) or start < 1 or (header_row is not None and start <= header_row):
        raise ValueError("数据起始行必须大于表头行；无表头时至少为 1。")
    lines = Path(path).read_text(encoding=detect_encoding(path, encoding)).splitlines(keepends=True)
    if not lines or start > len(lines) + 1 or (header_row and header_row > len(lines)):
        raise ValueError("文件为空，或指定行号超出文件范围。")
    content = (lines[header_row - 1] if header_row else "") + "".join(lines[start - 1:])
    sep = delimiter if delimiter is not None else detect_delimiter(content)
    if sep == "\\t":
        sep = "\t"
    if sep == " ":
        sep = r"\s+"
    if not sep or (len(sep) != 1 and sep != r"\s+"):
        raise ValueError("分隔符须为单个字符；空格表示连续空白。")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", pd.errors.ParserWarning)
            frame = pd.read_csv(io.StringIO(content), sep=sep, engine="python", index_col=False,
                                header=0 if header_row else None, nrows=nrows, on_bad_lines="error")
    except pd.errors.EmptyDataError as exc:
        raise ValueError("文件中没有可解析的字段。") from exc
    except pd.errors.ParserWarning as exc:
        raise ValueError("数据列数超过表头字段数，请检查分隔符或表头行。") from exc
    if header_row is None:
        frame.columns = [f"字段_{i + 1}" for i in range(len(frame.columns))]
    return frame


def excel_sheets(path: str | Path) -> list[str]:
    with pd.ExcelFile(path, engine="xlrd" if Path(path).suffix.lower() == ".xls" else "openpyxl") as book:
        return book.sheet_names


def read_file(path: str | Path, *, sheet_name: str | int = 0, **text_options) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in {".csv", ".txt"}:
        return read_text(path, **text_options)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        frame = pd.read_excel(path, sheet_name=sheet_name,
                              engine="xlrd" if path.suffix.lower() == ".xls" else "openpyxl")
        # GUI 字段标识统一为字符串，业务数据值不做改变。
        names = [str(c) for c in frame.columns]
        if len(set(names)) != len(names):
            raise ValueError("字段名称转为文本后重复，请先在源表中重命名。")
        frame.columns = names
        return frame
    raise ValueError("请选择 CSV、TXT、XLSX 或 XLS 文件。")


def export_data(frame: pd.DataFrame, path: str | Path) -> Path:
    """同目录临时写入后替换，写入失败时保留原目标。调用方负责覆盖确认。"""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise ValueError("导出格式仅支持 CSV 或 XLSX。")
    fd, temporary = tempfile.mkstemp(suffix=suffix, dir=path.parent)
    os.close(fd)
    try:
        if suffix == ".csv":
            frame.to_csv(temporary, index=False, encoding="utf-8-sig")
        else:
            frame.to_excel(temporary, index=False, engine="openpyxl")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path


def convert_txt(path: str | Path, output: str | Path | None = None, **options) -> pd.DataFrame:
    frame = read_text(path, **options)
    if output is not None:
        export_data(frame, output)
    return frame


def summarize_data(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"字段": frame.columns.astype(str),
                         "类型": [str(t) for t in frame.dtypes],
                         "缺失数": frame.isna().sum().to_numpy(),
                         "缺失率": frame.isna().mean().fillna(0).to_numpy(),
                         "唯一值": frame.nunique().to_numpy()})
