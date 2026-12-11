"""第三阶段辅助优化独立验收：质量快照、日志、撤销、样式和高清导出。"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core.chart_generator import generate_chart, save_chart
from src.core.data_session import DataSession
from src.core.optimization_support import (build_operation_record, compare_quality,
                                  export_operation_log, records_frame,
                                  summarize_quality)

OUT = ROOT / "\u8349\u7a3f" / "release-validation" / "stage3-output"
OUT.mkdir(parents=True, exist_ok=True)


class OptimizationTests(unittest.TestCase):
    def setUp(self):
        self.before = pd.DataFrame({"x": [1., np.nan, 3., 3.], "group": ["a", "b", "a", "a"]})
        self.after = self.before.drop_duplicates().copy()
        self.after["x"] = self.after["x"].fillna(2.)

    def test_quality_comparison_and_record(self):
        quality = summarize_quality(self.before)
        self.assertEqual(quality["缺失值数量"], 1)
        self.assertEqual(quality["重复值数量"], 1)
        comparison = compare_quality(self.before, self.after)
        self.assertEqual(list(comparison.columns), ["指标", "清洗前", "清洗后", "变化"])
        record = build_operation_record("缺失值处理", ["x"], {"策略": "mean"}, self.before, self.after,
                                       timestamp="2026-12-10T12:00:00+08:00")
        self.assertEqual(record["字段"], "x")
        self.assertIn("mean", record["参数"])
        self.assertEqual(len(records_frame([record])), 1)

    def test_session_undo_and_log_exports(self):
        session = DataSession()
        session.load(self.before, "fixture")
        session.commit(self.after, "均值填充", operation_type="缺失值处理", fields=["x"], parameters={"策略": "mean"})
        self.assertIsNotNone(session.last_quality_comparison)
        session.undo()
        self.assertTrue(session.current["x"].isna().any())
        self.assertEqual(len(session.operation_records), 2)
        for suffix in ("csv", "txt"):
            path = export_operation_log(session.operation_records, OUT / f"operations.{suffix}")
            self.assertGreater(path.stat().st_size, 20)
            if suffix == "csv":
                self.assertIn("操作类型", pd.read_csv(path).columns)
            else:
                self.assertIn("撤销上一步清洗", path.read_text(encoding="utf-8"))

    def test_styled_high_dpi_exports(self):
        frame = pd.DataFrame({"x": [1., 2., 3.], "y": [2., 4., 5.]})
        figure = generate_chart(frame, "scatter", "x", "y", title="样式验收", xlabel="横轴", ylabel="纵轴", palette="viridis")
        self.assertEqual(figure.axes[0].get_title(loc="left"), "样式验收")
        self.assertEqual(figure.axes[0].get_xlabel(), "横轴")
        for suffix in ("png", "jpg", "svg"):
            path = save_chart(figure, OUT / f"styled.{suffix}", dpi=450)
            self.assertGreater(path.stat().st_size, 1000)
        figure.clear()


if __name__ == "__main__":
    unittest.main(verbosity=2)
