"""与界面无关的数据会话：原始快照、一步撤销、成功提交及审计文字。"""
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class DataSession:
    current: pd.DataFrame | None = None
    original: pd.DataFrame | None = None
    previous: pd.DataFrame | None = None
    source: str = "尚未导入数据"
    history: list[str] = field(default_factory=list)

    def load(self, frame: pd.DataFrame, source: str):
        if not frame.columns.is_unique:
            raise ValueError("数据字段名重复，请先重命名。")
        self.current = frame.copy(deep=True)
        self.original = frame.copy(deep=True)
        self.previous = None
        self.source = source
        self.history = [f"导入：{source}（{len(frame)} 行 × {len(frame.columns)} 列）"]

    def commit(self, frame: pd.DataFrame, description: str):
        if self.current is None:
            raise ValueError("请先导入数据。")
        self.previous = self.current
        self.current = frame
        self.history.append(f"{description} → {len(frame)} 行 × {len(frame.columns)} 列")

    def undo(self):
        if self.previous is None:
            raise ValueError("没有可撤销的操作；仅保留上一步。")
        self.current, self.previous = self.previous, None
        self.history.append("已撤销上一步")

    def reset(self):
        if self.original is None:
            raise ValueError("请先导入数据。")
        self.commit(self.original.copy(deep=True), "恢复导入数据")
