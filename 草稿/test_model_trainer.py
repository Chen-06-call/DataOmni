"""第二阶段建模业务层的离线回归测试。"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_diabetes, load_iris

from file_converter import read_file
from model_trainer import (export_figures, export_metrics, export_predictions,
                           train_classification, train_clustering,
                           train_regression)


class ModelTrainerTests(unittest.TestCase):
    def setUp(self):
        self.iris = load_iris(as_frame=True).frame.rename(columns={"target": "品种"})
        self.diabetes = load_diabetes(as_frame=True).frame

    def tearDown(self):
        for result in getattr(self, "results", []):
            for figure in result.figures.values():
                figure.clear()

    def test_regression_algorithms_and_rows(self):
        before = self.diabetes.copy(deep=True)
        features = list(self.diabetes.columns[:-1])
        self.results = [train_regression(self.diabetes, "target", features, algo)
                        for algo in ("线性回归", "随机森林回归")]
        for result in self.results:
            self.assertEqual(result.task, "回归")
            self.assertEqual(set(("MAE", "MSE", "RMSE", "R²")) - set(result.metrics["指标"]), set())
            self.assertEqual(len(result.predictions), int(result.metrics.loc[result.metrics["指标"] == "测试集样本数", "数值"].iloc[0]))
            self.assertIn("当前数据行号", result.predictions)
        self.assertIn("特征重要性", self.results[1].figures)
        assert_frame_equal(self.diabetes, before)

    def test_classification_algorithms_roc_and_confusion(self):
        features = list(self.iris.columns[:-1])
        self.results = [train_classification(self.iris, "品种", features, algo)
                        for algo in ("逻辑回归", "随机森林分类")]
        for result in self.results:
            self.assertEqual(result.confusion.shape, (3, 3))
            self.assertIn("混淆矩阵", result.figures)
            self.assertIn("ROC曲线", result.figures)
            self.assertIn("ROC AUC（宏平均）", result.metrics["指标"].tolist())
            self.assertEqual(int(result.confusion.to_numpy().sum()), len(result.predictions))

    def test_mixed_categories_missing_and_duplicate_index(self):
        frame = pd.DataFrame({"x": [1, 2, None, 4, 5, 6, 7, 8, 9, 10],
                              "cat": [1, "one", 1, "one", None, 1, "one", 1, "one", 1],
                              "y": ["a", "b"] * 5}, index=[0, 0, 2, 2, 4, 4, 6, 6, 8, 8])
        result = train_classification(frame, "y", ["x", "cat"], test_size=.3)
        self.results = [result]
        self.assertEqual(len(result.predictions), 3)
        self.assertEqual(result.predictions["当前数据行号"].nunique(), 3)

    def test_regression_target_rejects_text_and_allows_missing(self):
        frame = pd.DataFrame({"x": range(10), "y": [1, 2, 3, 4, 5, 6, 7, 8, None, 10]})
        result = train_regression(frame, "y", ["x"])
        self.results = [result]
        self.assertTrue(any("剔除" in n for n in result.notes))
        frame = frame.astype({"y": object})
        frame.loc[0, "y"] = "不是数字"
        with self.assertRaisesRegex(ValueError, "无法转换为数值"):
            train_regression(frame, "y", ["x"])

    def test_classification_rare_class_has_clear_roc_note(self):
        frame = pd.DataFrame({"x": range(20), "y": ["common"] * 19 + ["rare"]})
        result = train_classification(frame, "y", ["x"], test_size=.2)
        self.results = [result]
        self.assertTrue(any("ROC" in n or "类别" in n for n in result.notes))
        self.assertIn("ROC曲线", result.figures)

    def test_clustering_one_and_many_features_and_missing(self):
        frame = self.iris.drop(columns="品种").copy()
        frame.loc[0, frame.columns[0]] = np.nan
        self.results = [train_clustering(frame, [frame.columns[0]], k=3),
                        train_clustering(frame, list(frame.columns), k=3)]
        self.assertEqual(len(self.results[0].predictions), len(frame) - 1)
        self.assertTrue(any("忽略" in note for note in self.results[0].notes))
        self.assertIn("聚类标签", self.results[0].predictions)
        self.assertIn("肘部法则", self.results[1].figures)
        repeated = self.iris.drop(columns="品种").copy()
        repeated.index = [i // 2 for i in range(len(repeated))]
        repeated.loc[repeated.index[0], repeated.columns[0]] = repeated.iloc[0, 0]
        clustered = train_clustering(repeated, [repeated.columns[0], repeated.columns[1]], k=3)
        self.results.append(clustered)
        actual_rows = clustered.predictions["当前数据行号"].to_numpy() - 1
        self.assertEqual(len(set(actual_rows.tolist())), len(actual_rows))
        self.assertTrue(np.array_equal(clustered.predictions[f"特征：{repeated.columns[0]}"].to_numpy(),
                                       repeated.iloc[actual_rows, 0].to_numpy()))
        non_numeric = self.iris.assign(品种=self.iris["品种"].map({0: "setosa", 1: "versicolor", 2: "virginica"}))
        with self.assertRaisesRegex(ValueError, "数值字段"):
            train_clustering(non_numeric, ["品种"], k=2)

    def test_validation_errors(self):
        frame = pd.DataFrame({"x": range(10), "y": range(10)})
        for call in (lambda: train_regression(frame, "y", ["x", "x"]),
                     lambda: train_regression(frame, "y", ["x"], test_size=.01),
                     lambda: train_regression(frame, "x", ["x"]),
                     lambda: train_clustering(frame, ["x"], k=10)):
            with self.subTest(call=call), self.assertRaises(ValueError):
                call()
        for invalid_k in (2.5, True, "2.5"):
            with self.subTest(k=invalid_k), self.assertRaisesRegex(ValueError, "K 值"):
                train_clustering(pd.DataFrame({"x": np.arange(20)}), ["x"], k=invalid_k)
        duplicate_columns = pd.DataFrame([[1, 2, 3]], columns=["x", "x", "y"])
        with self.assertRaisesRegex(ValueError, "重复字段名"):
            train_regression(duplicate_columns, "y", ["x"])

    def test_export_csv_xlsx_and_image_formats(self):
        result = train_classification(self.iris, "品种", list(self.iris.columns[:-1]))
        self.results = [result]
        root = Path(__file__).resolve().parent / "stage2-export-check"
        root.mkdir(exist_ok=True)
        created = []
        try:
            for ext in (".csv", ".xlsx"):
                metric_path = export_metrics(result, root / ("metrics" + ext))
                pred_path = export_predictions(result, root / ("predictions" + ext))
                created.extend([metric_path, pred_path])
                self.assertGreater(len(read_file(metric_path)), 0)
                self.assertIn("当前数据行号", read_file(pred_path).columns)
            for ext in (".png", ".jpg", ".svg"):
                paths = export_figures(result, root / ext[1:], ext)
                created.extend(paths)
                self.assertEqual(len(paths), len(result.figures))
                self.assertTrue(all(p.exists() and p.stat().st_size > 1000 for p in paths))
        finally:
            for path in created:
                path.unlink(missing_ok=True)
            for child in root.iterdir():
                child.rmdir()
            root.rmdir()


if __name__ == "__main__":
    unittest.main(verbosity=2)
