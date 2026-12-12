"""通用表格读写。行号为物理行，从 1 开始；不依赖 GUI。"""
from __future__ import annotations

import csv
import io
import os
import tempfile
import warnings
from collections import Counter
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


def _batch_paths(file_paths):
    """批量输入单独校验，不改变原单文件读取契约。"""
    if isinstance(file_paths, (str, Path)):
        raise ValueError("批量导入需要至少两个文件的路径列表。")
    try:
        paths = [Path(path).resolve() for path in file_paths]
    except (TypeError, ValueError) as exc:
        raise ValueError("请提供有效的文件路径列表。") from exc
    if len(paths) < 2: raise ValueError("请至少选择两个 CSV/Excel 文件。")
    if len(set(paths)) != len(paths): raise ValueError("文件重复选择，请移除重复项，避免重复导入。")
    for path in paths:
        if path.suffix.lower() not in {".csv", ".xlsx", ".xls"}:
            raise ValueError(f"「{path.name}」格式不支持；批量导入仅支持 CSV、XLSX、XLS。")
    return paths


def _read_batch_files(file_paths):
    paths = _batch_paths(file_paths)
    frames = []
    for path in paths:
        try:
            frame = read_file(path)
            if not frame.columns.is_unique or not len(frame.columns):
                raise ValueError("字段名重复或没有可读字段")
            if any(not isinstance(c, str) for c in frame.columns):
                raise ValueError("字段名称必须为文本")
            frames.append(frame)
        except Exception as exc:
            raise ValueError(f"读取「{path.name}」失败：{exc}。未导入部分结果。") from exc
    return paths, frames


def inspect_batch_files(file_paths):
    """配置前后台检查文件；确认时重读并再次校验，避免使用已经变化的文件。"""
    paths, frames = _read_batch_files(file_paths)
    common = [c for c in frames[0] if all(c in df for df in frames[1:])]
    return {"paths": [str(p) for p in paths], "common_columns": common,
            "default_key": frames[0].columns[0] if frames[0].columns[0] in common else None,
            "files": [{"name": p.name, "rows": len(df), "columns": len(df.columns)} for p, df in zip(paths, frames)],
            "headers_aligned": all(list(df.columns) == list(frames[0].columns) for df in frames[1:])}


def batch_import_and_merge(file_paths, merge_type, how='outer', *, on=None, use_index=False):
    """返回完整 DataFrame，报告保存在 attrs['batch_import_report']。

    concat 始终按字段全集追加。merge 默认第一列共有键，on 可指定单/多键；
    use_index=True 明确选择按各文件的读取行序拼接，不猜测业务关联。
    Excel 读取首张工作表，与 read_file 默认行为一致，不覆盖源文件。
    """
    if not isinstance(merge_type, str) or merge_type not in {"concat", "merge"}: raise ValueError("合并方式仅支持 concat 或 merge。")
    if not isinstance(how, str) or how not in {"outer", "inner", "left", "right"}: raise ValueError("连接方式仅支持 outer、inner、left 或 right。")
    if not isinstance(use_index, bool): raise ValueError("use_index 必须为布尔值。")
    paths, frames = _read_batch_files(file_paths)
    notes, keys, sources = [], [], []
    if merge_type == "concat":
        if on is not None or use_index: raise ValueError("纵向追加不使用关联键或索引选项。")
        if any(list(df.columns) != list(frames[0].columns) for df in frames[1:]):
            notes.append("检测到表头不一致，已自动对齐并填充空值")
        # 不接受调用方 how 导致的字段交集丢失；纵向追加固定字段全集。
        merged = pd.concat(frames, ignore_index=True, join="outer", sort=False)
        mode = "纵向追加"
    else:
        if use_index and on is not None: raise ValueError("按索引拼接不能同时指定关联键。")
        if not use_index:
            if on is not None and not isinstance(on, (str, list, tuple)):
                raise ValueError("关联键需要字段名称或字段名称列表。")
            keys = [on] if isinstance(on, str) else list(on) if on is not None else [frames[0].columns[0]]
            if not keys or any(not isinstance(k, str) for k in keys) or len(set(keys)) != len(keys):
                raise ValueError("请选择有效且不重复的关联键。")
            if any(any(k not in df for k in keys) for df in frames):
                raise ValueError("找不到所有文件共有的关联键；请选择共有列，或改用按索引（行位置）拼接。")
            if any(df[keys].isna().any().any() for df in frames):
                raise ValueError("关联键含缺失值，已停止以避免空键互相匹配；请先填充键，或使用按索引拼接。")
        counts = Counter(c for df in frames for c in df if c not in keys)
        reserved = {c for df in frames for c in df}; used = set(keys)
        renamed = []
        for number, (path, df) in enumerate(zip(paths, frames), 1):
            mapping = {}
            for c in df:
                if c in keys: continue
                output = c
                if counts[c] > 1:
                    output = f"{c}__文件{number}"
                    while output in reserved or output in used: output += "_"
                used.add(output); mapping[c] = output
                sources.append({"output": output, "file": path.name, "input": c, "file_number": number})
            renamed.append(df.rename(columns=mapping).reset_index(drop=True))
        merged = renamed[0]
        for df in renamed[1:]:
            try:
                if use_index:
                    merged = pd.merge(merged, df, left_index=True, right_index=True, how=how, sort=False)
                else:
                    # 防止重复键两侧展开成笛卡尔积，用户必须先处理业务键再重试。
                    if merged.duplicated(keys).any() and df.duplicated(keys).any():
                        raise ValueError("关联键两侧均重复，可能造成多对多行数膨胀；请先去重/选择复合键，或使用按索引拼接。")
                    merged = pd.merge(merged, df, on=keys, how=how, sort=False)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"横向连接失败：{exc}。请检查键类型/唯一性，或选择按索引（行位置）拼接。") from exc
        merged = merged.reset_index(drop=True)
        mode = "按行位置横向拼接" if use_index else "按关联键横向连接"
        if use_index: notes.append("按各文件读取行序拼接；不保证不同行对应同一业务对象")
        if any(value > 1 for value in counts.values()): notes.append("非键同名列已加 __文件N 后缀，原列值完整保留")
        if how != "outer": notes.append(f"当前 {how} 连接可能仅保留部分记录；需保留全部键/行时请选择 outer 外连接")
    summary = f"成功合并 {len(paths)} 个文件，共 {len(merged):,} 行 × {len(merged.columns)} 列（{mode}）"
    report = {"summary": summary, "file_count": len(paths), "input_rows": [len(df) for df in frames],
              "rows": len(merged), "columns": len(merged.columns), "merge_type": merge_type,
              "how": "outer" if merge_type == "concat" else how, "keys": keys, "use_index": use_index,
              "warnings": notes, "files": [str(p) for p in paths], "column_sources": sources,
              "excel_sheet": "首张工作表"}
    merged.attrs["batch_import_report"] = report
    return merged
