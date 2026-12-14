"""1.9.0 高级算法与特征工程回归。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import unittest
import pandas as pd
from src.core.data_cleaner import bin_numeric_column, cross_categorical_columns
from src.core.advanced_science import mine_association_rules, detect_isolation_forest, hypothesis_test


class AdvancedScienceTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({
            "age": [10., 20., 30., 40., 50., 60.],
            "group": ["A", "A", "B", "B", "A", "B"],
            "item": ["咖啡", "茶", "咖啡", "茶", "咖啡", "茶"],
            "transaction": [1, 1, 2, 2, 3, 3],
        })

    def test_feature_engineering_is_copy_and_named(self):
        result = bin_numeric_column(self.frame, "age", 3)
        self.assertIn("age_分箱", result)
        self.assertNotIn("age_分箱", self.frame)
        crossed = cross_categorical_columns(self.frame, "group", "item")
        self.assertIn("group_item", crossed)
        self.assertEqual(len(crossed), len(self.frame))

    def test_apriori_groups_long_transactions(self):
        result = mine_association_rules(self.frame, ["item"], .2, .1, "transaction")
        self.assertEqual(result.attrs["transactions"], 3)
        self.assertIn("提升度", result.columns)

    def test_isolation_forest_appends_labels(self):
        result = detect_isolation_forest(self.frame, ["age"], contamination=.2)
        self.assertIn("Is_Anomaly", result.data)
        self.assertEqual(len(result.data), len(self.frame))
        self.assertGreaterEqual(result.anomaly_ratio, 0)

    def test_t_and_chi_square(self):
        t = hypothesis_test(self.frame, "t检验", "age", "group")
        self.assertIn("P值", t)
        chi = hypothesis_test(self.frame, "卡方检验", "group", "item")
        self.assertIn("结论", chi)


if __name__ == "__main__":
    unittest.main()
