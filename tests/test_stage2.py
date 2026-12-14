"""第二阶段独立验收；不读取隔离目录，测试产物仅写入本目录。"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.datasets import load_iris, load_diabetes, load_breast_cancer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, accuracy_score
from sklearn.model_selection import train_test_split
import src.core.model_trainer as mt

OUT = ROOT / "\u8349\u7a3f" / "release-validation" / "test-output"
OUT.mkdir(parents=True, exist_ok=True)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.iris = load_iris(as_frame=True).frame
        cls.diabetes = load_diabetes(as_frame=True).frame
        cls.results = {}
        for algo in ("线性回归", "随机森林回归"):
            cls.results[algo] = mt.train_regression(cls.diabetes, "target", list(cls.diabetes.columns[:-1]), algo)
        for algo in ("逻辑回归", "随机森林分类"):
            cls.results[algo] = mt.train_classification(cls.iris, "target", list(cls.iris.columns[:-1]), algo)
        cls.results["K-Means"] = mt.train_clustering(cls.iris, list(cls.iris.columns[:-1]), 3)

    def test_regression_metrics(self):
        for name in ("线性回归", "随机森林回归"):
            result = self.results[name]
            p = result.predictions
            values = result.metrics.set_index("指标")["数值"]
            self.assertAlmostEqual(values["MAE"], mean_absolute_error(p["真实值"], p["预测值"]))
            self.assertAlmostEqual(values["MSE"], mean_squared_error(p["真实值"], p["预测值"]))
            self.assertAlmostEqual(values["RMSE"], np.sqrt(values["MSE"]))
            self.assertAlmostEqual(values["R²"], r2_score(p["真实值"], p["预测值"]))
            self.assertEqual(len(result.figures), 3)

    def test_multiclass_metrics(self):
        for name in ("逻辑回归", "随机森林分类"):
            result = self.results[name]
            p = result.predictions
            values = result.metrics.set_index("指标")["数值"]
            self.assertAlmostEqual(values["准确率"], accuracy_score(p["真实编码"], p["预测编码"]))
            self.assertEqual(result.confusion.to_numpy().sum(), len(p))
            self.assertIn("ROC AUC（宏平均）", values)

    def test_binary_classification(self):
        data = load_breast_cancer(as_frame=True).frame
        result = mt.train_classification(data, "target", list(data.columns[:-1]))
        self.assertIn("ROC AUC", result.metrics["指标"].tolist())
        self.assertTrue(any("正类" in str(v) for v in result.metrics["说明"]))

    def test_clustering(self):
        result = self.results["K-Means"]
        self.assertEqual(len(result.predictions), 150)
        self.assertEqual(result.predictions["聚类标签"].nunique(), 3)
        score = result.metrics.set_index("指标").loc["轮廓系数", "数值"]
        self.assertTrue(-1 <= score <= 1)

    def test_sparse_cluster_sampling(self):
        # 固定种子的 2000 行随机样本会漏掉唯一小簇；训练仍应返回结果和解释。
        df = pd.DataFrame({"x": np.r_[np.zeros(10000), 10.], "y": np.r_[np.zeros(10000), 10.]})
        result = mt.train_clustering(df, ["x", "y"], 2)
        self.assertEqual(len(result.predictions), 10001)
        self.assertTrue(result.notes)

    def test_detached_figure_export(self):
        result = self.results["线性回归"]
        next(iter(result.figures.values())).set_canvas(None)
        paths = mt.export_figures(result, OUT / "detached")
        self.assertTrue(all(p.stat().st_size > 1000 for p in paths))

    def test_exports_all_algorithms(self):
        for name, result in self.results.items():
            for ext in ("csv", "xlsx"):
                metric = mt.export_metrics(result, OUT / f"{name}-metrics.{ext}")
                pred = mt.export_predictions(result, OUT / f"{name}-results.{ext}")
                read = pd.read_csv if ext == "csv" else pd.read_excel
                self.assertIn("说明", read(metric).columns)
                self.assertEqual(len(read(pred)), len(result.predictions))
            for ext in ("png", "jpg", "svg"):
                paths = mt.export_figures(result, OUT / name, ext)
                self.assertEqual(len(paths), len(result.figures))
                for path in paths:
                    content = path.read_bytes()
                    self.assertGreater(len(content), 1000)
                    if ext == "png": self.assertTrue(content.startswith(b"\x89PNG"))
                    if ext == "jpg": self.assertTrue(content.startswith(b"\xff\xd8"))
                    if ext == "svg": self.assertIn(b"<svg", content)

    def test_input_unchanged_and_index(self):
        df = self.diabetes.copy()
        df.index = ["重复索引"] * len(df)
        before = df.copy(deep=True)
        result = mt.train_regression(df, "target", ["bmi", "bp"])
        assert_frame_equal(df, before)
        self.assertEqual(set(result.predictions["原始索引"]), {"重复索引"})
        self.assertEqual(result.predictions["当前数据行号"].nunique(), len(result.predictions))

    def test_mixed_missing_features(self):
        df = self.iris.copy()
        df["mixed"] = pd.Series([1 if i % 2 else "a" for i in range(len(df))], dtype=object)
        df.loc[0:10, "mixed"] = None
        df.loc[0:10, df.columns[0]] = np.nan
        df["empty"] = np.nan
        result = mt.train_classification(df, "target", [df.columns[0], "mixed", "empty"])
        self.assertFalse(result.predictions.isna().any().any())

    def test_preprocessing_train_only(self):
        df = pd.DataFrame({"x": np.arange(40, dtype=float), "target": np.arange(40, dtype=float)})
        train, test = train_test_split(np.arange(40), test_size=.2, random_state=42)
        df.loc[test, "x"] = 1000000
        df.loc[train[0], "x"] = np.nan
        result = mt.train_regression(df, "target", ["x"])
        imputer = result.model.named_steps["preprocessor"].named_transformers_["num"].named_steps["imputer"]
        self.assertEqual(imputer.statistics_[0], df.loc[train, "x"].median())

    def test_constant_target(self):
        df = pd.DataFrame({"x": range(30), "y": [1.] * 30})
        result = mt.train_regression(df, "y", ["x"])
        self.assertTrue(pd.isna(result.metrics.set_index("指标").loc["R²", "数值"]))
        self.assertTrue(result.notes)

    def test_invalid_inputs(self):
        for value in (0, .9, np.nan, "abc"):
            with self.subTest(ratio=value), self.assertRaises(ValueError):
                mt.train_regression(self.diabetes, "target", ["bmi"], test_size=value)
        for k in (1, 1.5, True, 200):
            with self.subTest(k=k), self.assertRaises(ValueError):
                mt.train_clustering(self.iris, [self.iris.columns[0]], k)
        for features in ([], ["target"], ["missing"], ["bmi", "bmi"]):
            with self.subTest(features=features), self.assertRaises(ValueError):
                mt.train_regression(self.diabetes, "target", features)
        with self.assertRaises(ValueError):
            mt.train_classification(pd.DataFrame({"x": range(10), "y": [1] * 10}), "y", ["x"])

    def test_missing_targets_and_cluster_rows(self):
        df = self.diabetes.copy()
        df.loc[0:10, "target"] = np.nan
        result = mt.train_regression(df, "target", ["bmi"])
        self.assertTrue((result.predictions["当前数据行号"] > 11).all())
        cluster = pd.DataFrame({"x": [np.nan, 1., 2., 10., 11., 12.]})
        result = mt.train_clustering(cluster, ["x"], 2)
        self.assertEqual(result.predictions["当前数据行号"].tolist(), [2, 3, 4, 5, 6])


if __name__ == "__main__":
    unittest.main(verbosity=2)
