"""与界面无关的数据会话：原始快照、一步撤销、成功提交及审计文字。"""
from dataclasses import dataclass, field

import pandas as pd
from src.core.optimization_support import build_operation_record, compare_quality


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
    filter_base: pd.DataFrame | None = None
    filter_origins: dict | None = None
    previous_filter_base: pd.DataFrame | None = None
    previous_filter_origins: dict | None = None
    pipeline_steps: list[dict] = field(default_factory=list)
    previous_pipeline_steps: list[dict] | None = None

    def load(self, frame: pd.DataFrame, source: str):
        self.pipeline_steps=[];self.previous_pipeline_steps=None
        self.filter_base = self.filter_origins = None
        self.previous_filter_base = self.previous_filter_origins = None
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
        self.previous_filter_base = self.filter_base
        self.previous_filter_origins = self.filter_origins.copy() if self.filter_origins is not None else None
        self.previous_origins = self.column_origins.copy()
        from copy import deepcopy
        from src.core.workflow_templates import recipe
        self.previous_pipeline_steps=deepcopy(self.pipeline_steps)
        self.pipeline_steps.append(recipe(operation_type or description,fields,parameters))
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
        self.filter_base = self.previous_filter_base
        self.filter_origins = self.previous_filter_origins
        self.previous_filter_base = self.previous_filter_origins = None
        self.current, self.previous = restored, None
        self.pipeline_steps=self.previous_pipeline_steps or []
        self.previous_pipeline_steps=None
        self.column_origins = self.previous_origins or {c: c for c in restored.columns}
        self.previous_origins = None
        self.last_quality_comparison = compare_quality(before, restored)
        self.operation_records.append(build_operation_record(
            "撤销上一步清洗", (), {}, before, restored))
        self.history.append("已撤销上一步")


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
        if self.filter_base is not None and not self.filter_base.rename(columns=mapping).columns.is_unique:
            raise ValueError('该名称与筛选前全量数据中的字段重名，请使用其他名称。')
        if not mapping:
            return {}
        origins = {mapping.get(c, c): self.column_origins.get(c, c) for c in self.current.columns}
        self.commit(renamed, operation_type+"："+"、".join(f"{a} → {b}" for a, b in mapping.items()),
                    operation_type=operation_type, fields=list(mapping), parameters={"映射": mapping, **(parameters or {})})
        self.column_origins = origins
        if self.filter_base is not None:
            self.filter_base = self.filter_base.rename(columns=mapping)
            self.filter_origins = {mapping.get(c,c): origin for c,origin in (self.filter_origins or {}).items()}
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
        if self.filter_base is not None and not self.filter_base.rename(columns=mapping).columns.is_unique:
            raise ValueError('恢复原文会与筛选前全量字段重名，请先修改冲突名称。')
        self.commit(restored, "恢复原文表头", operation_type="恢复原文表头", parameters={"映射": mapping})
        self.column_origins = {c: c for c in restored.columns}
        if self.filter_base is not None:
            self.filter_base = self.filter_base.rename(columns=mapping)
            self.filter_origins = {mapping.get(c,c): origin for c,origin in (self.filter_origins or {}).items()}
        return mapping

    def apply_filter(self, conditions, combine='AND'):
        from src.core.table_analysis import filter_frame
        base = self.filter_base if self.filter_base is not None else self.current
        if base is None: raise ValueError('请先导入数据。')
        result = filter_frame(base, conditions, combine)
        if result.empty: raise ValueError('筛选结果为 0 行，请调整条件；当前数据保留。')
        first = self.filter_base is None
        origins = self.column_origins.copy()
        self.commit(result, f'条件筛选：{len(base):,} → {len(result):,} 行', operation_type='条件筛选',
                    fields=[c['column'] for c in conditions], parameters={'组合':combine,'条件':conditions})
        if first:
            self.filter_base = base
            self.filter_origins = origins
        return len(base), len(result)

    def clear_filter(self):
        if self.filter_base is None: return None
        base, origins = self.filter_base, self.filter_origins
        self.commit(base, f'清空筛选：恢复 {len(base):,} 行', operation_type='清空筛选')
        self.column_origins = origins or {c:c for c in base}
        self.filter_base = self.filter_origins = None
        return len(base)

    def reset(self):
        if self.original is None:
            raise ValueError("请先导入数据。")
        self.commit(self.original.copy(deep=True), "恢复导入数据")
        self.pipeline_steps=[]
        self.filter_base = self.filter_origins = None
        self.column_origins = {c: c for c in self.original.columns}
