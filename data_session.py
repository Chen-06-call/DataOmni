"""与界面无关的数据会话：原始快照、一步撤销、成功提交及审计文字。"""
from dataclasses import dataclass, field

import pandas as pd
from optimization_support import build_operation_record, compare_quality


@dataclass
class DataSession:
    current: pd.DataFrame | None = None
    original: pd.DataFrame | None = None
    previous: pd.DataFrame | None = None
    source: str = "尚未导入数据"
    history: list[str] = field(default_factory=list)
    operation_records: list[dict] = field(default_factory=list)
    last_quality_comparison: pd.DataFrame | None = None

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

    def commit(self, frame: pd.DataFrame, description: str, *, operation_type: str | None = None,
               fields=(), parameters=None):
        if self.current is None:
            raise ValueError("请先导入数据。")
        before = self.current.copy(deep=True)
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
        self.last_quality_comparison = compare_quality(before, restored)
        self.operation_records.append(build_operation_record(
            "撤销上一步清洗", (), {}, before, restored))
        self.history.append("已撤销上一步")

    def reset(self):
        if self.original is None:
            raise ValueError("请先导入数据。")
        self.commit(self.original.copy(deep=True), "恢复导入数据")
