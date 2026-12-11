"""与界面无关的数据会话：原始快照、一步撤销、成功提交及审计文字。"""
from dataclasses import dataclass, field

import pandas as pd
from src.core.optimization_support import build_operation_record, compare_quality
from src.core.header_translator import load_dictionary, header_mapping


@dataclass
class DataSession:
    current: pd.DataFrame | None = None
    original: pd.DataFrame | None = None
    previous: pd.DataFrame | None = None
    source: str = "尚未导入数据"
    history: list[str] = field(default_factory=list)
    operation_records: list[dict] = field(default_factory=list)
    last_quality_comparison: pd.DataFrame | None = None
    # 列身份独立于显示名；编码产生的新字段保留自身名称，绝不按位置误配原表头。
    column_origins: dict = field(default_factory=dict)
    previous_origins: dict | None = None

    def load(self, frame: pd.DataFrame, source: str):
        if not frame.columns.is_unique:
            raise ValueError("数据字段名重复，请先重命名。")
        self.current = frame.copy(deep=True)
        self.original = frame.copy(deep=True)
        self.previous = None
        self.source = source
        self.history = [f"导入：{source}（{len(frame)} 行 × {len(frame.columns)} 列）"]
        self.operation_records = []
        self.last_quality_comparison = None
        self.column_origins = {c: c for c in frame.columns}
        self.previous_origins = None

    def commit(self, frame: pd.DataFrame, description: str, *, operation_type: str | None = None,
               fields=(), parameters=None):
        if self.current is None:
            raise ValueError("请先导入数据。")
        before = self.current.copy(deep=True)
        if not frame.columns.is_unique:
            raise ValueError("字段名不能重复。")
        self.previous_origins = self.column_origins.copy()
        self.column_origins = {c: self.column_origins.get(c, c) for c in frame.columns}
        self.previous = before
        self.current = frame.copy(deep=True)
        self.last_quality_comparison = compare_quality(before, self.current)
        self.operation_records.append(build_operation_record(
            operation_type or description.split("：", 1)[0].split(" / ", 1)[0],
            fields, parameters or {}, before, self.current))
        self.history.append(f"{description} → {len(frame)} 行 × {len(frame.columns)} 列")

    def undo(self):
        if self.previous is None:
            raise ValueError("没有可撤销的操作；仅保留上一步。")
        before = self.current.copy(deep=True)
        restored = self.previous
        self.current, self.previous = restored, None
        self.column_origins = self.previous_origins or {c: c for c in restored.columns}
        self.previous_origins = None
        self.last_quality_comparison = compare_quality(before, restored)
        self.operation_records.append(build_operation_record(
            "撤销上一步清洗", (), {}, before, restored))
        self.history.append("已撤销上一步")

    def translate_headers(self, dictionary=None, *, normalize=True):
        """汉化沿用一次撤销与操作日志；无匹配时不覆盖现有撤销快照。"""
        if self.current is None:
            raise ValueError("请先导入数据。")
        dictionary = load_dictionary() if dictionary is None else dictionary
        # 自定义名称之后仍可重新一键汉化：优先按字段最初身份查词，而非猜测新中文名。
        lookup = [self.column_origins.get(c, c) for c in self.current.columns]
        translated = header_mapping(lookup, dictionary, normalize=normalize)
        planned = {c: translated.get(origin, c) for c, origin in zip(self.current.columns, lookup)}
        used = {c for c, value in planned.items() if c == value}
        mapping = {}
        for c, value in planned.items():
            if c == value: continue
            base, suffix = value, 2
            while value in used:
                value = f"{base}_{suffix}"; suffix += 1
            mapping[c] = value
            used.add(value)
        if mapping:
            self.rename_headers(mapping, operation_type="表头汉化", parameters={"忽略大小写与符号": normalize})
        return mapping

    def rename_headers(self, mapping, *, operation_type="自定义表头", parameters=None):
        """事务性改名，校验全部通过才提交；保留一步撤销和原始字段身份。"""
        if self.current is None:
            raise ValueError("请先导入数据。")
        if any(c not in self.current.columns for c in mapping):
            raise ValueError("待修改字段不存在。")
        if any(not isinstance(v, str) or not v.strip() for v in mapping.values()):
            raise ValueError("新字段名不能为空。")
        mapping = {k: v.strip() for k, v in mapping.items() if k != v.strip()}
        renamed = self.current.rename(columns=mapping)
        if not renamed.columns.is_unique:
            raise ValueError("字段名不能重复，请使用不同的名称。")
        if not mapping:
            return {}
        origins = {mapping.get(c, c): self.column_origins.get(c, c) for c in self.current.columns}
        self.commit(renamed, operation_type+"："+"、".join(f"{a} → {b}" for a, b in mapping.items()),
                    operation_type=operation_type, fields=list(mapping), parameters={"映射": mapping, **(parameters or {})})
        self.column_origins = origins
        return mapping

    def restore_headers(self):
        """只恢复当前仍存在字段的最初名称，保留清洗数据和后续编码派生列。"""
        if self.current is None:
            raise ValueError("请先导入数据。")
        mapping = {c: self.column_origins.get(c, c) for c in self.current.columns
                   if c != self.column_origins.get(c, c)}
        # 最初字段可能为非字符串（独立 API 支持），恢复时不强制转成字符串。
        if not mapping:
            return {}
        restored = self.current.rename(columns=mapping)
        if not restored.columns.is_unique:
            raise ValueError("恢复原文会与现有派生字段重名，请先自定义修改冲突字段。")
        self.commit(restored, "恢复原文表头", operation_type="恢复原文表头", parameters={"映射": mapping})
        self.column_origins = {c: c for c in restored.columns}
        return mapping

    def reset(self):
        if self.original is None:
            raise ValueError("请先导入数据。")
        self.commit(self.original.copy(deep=True), "恢复导入数据")
        self.column_origins = {c: c for c in self.original.columns}
