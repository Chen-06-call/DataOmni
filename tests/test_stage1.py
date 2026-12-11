"""第一阶段回归测试；临时夹具及输出仅存入本轮验证目录。"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
import src.core.file_converter as fc
import src.core.data_cleaner as dc
from src.core.data_session import DataSession
from src.core.chart_generator import generate_chart, save_chart

OUT = ROOT / "\u8349\u7a3f" / "release-validation" / "stage1-output"
OUT.mkdir(parents=True, exist_ok=True)


class Stage1Tests(unittest.TestCase):
    def test_encoding_and_delimiters(self):
        for encoding in ("utf-8-sig", "gbk", "cp1252"):
            for delimiter in (",", "\t", " ", ";"):
                with self.subTest(encoding=encoding, delimiter=repr(delimiter)):
                    words = ("姓名", "小明") if encoding != "cp1252" else ("name", "café")
                    path = OUT / "encoding.txt"
                    path.write_text(f"{words[0]}{delimiter}value\n{words[1]}{delimiter}12\n", encoding=encoding)
                    frame = fc.read_text(path)
                    self.assertEqual(frame.iloc[0, 0], words[1])
                    self.assertEqual(frame.iloc[0, 1], 12)

    def test_header_start_manual_preview(self):
        path = OUT / "physical-lines.txt"
        path.write_text("说明\n姓名|数值\n单位\n" + "".join(f"人{i}|{i}\n" for i in range(15)), encoding="utf-8")
        options = dict(delimiter="|", header_row=2, data_start_row=4)
        self.assertEqual(len(fc.read_text(path, nrows=10, **options)), 10)
        frame = fc.convert_txt(path, OUT / "converted.xlsx", **options)
        self.assertEqual(len(frame), 15)
        assert_frame_equal(fc.read_file(OUT / "converted.xlsx"), frame)
        path.write_text("1\t2\n3\t4\n", encoding="utf-8")
        frame = fc.read_text(path, header_row=None, delimiter="\\t")
        self.assertEqual(list(frame.columns), ["字段_1", "字段_2"])
        self.assertEqual(frame.shape, (2, 2))

    def test_csv_excel_and_summary(self):
        frame = pd.DataFrame({"数值": [1., np.nan, 3.], "名称": ["甲", "乙", "丙"]})
        for ext in ("csv", "xlsx"):
            path = fc.export_data(frame, OUT / f"roundtrip.{ext}")
            assert_frame_equal(fc.read_file(path), frame)
        self.assertEqual(fc.excel_sheets(OUT / "roundtrip.xlsx"), ["Sheet1"])
        self.assertEqual(fc.summarize_data(frame).set_index("字段").loc["数值", "缺失数"], 1)

    def test_all_missing_strategies(self):
        frame = pd.DataFrame({"x": [1., 1., 4., np.nan]})
        before = frame.copy(deep=True)
        for strategy, expected in (("mean", 2.), ("median", 1.), ("mode", 1.), ("custom", 9.)):
            self.assertEqual(dc.handle_missing(frame, strategy, ["x"], 9).iloc[-1, 0], expected)
        self.assertEqual(len(dc.handle_missing(frame, "drop", ["x"])), 3)
        assert_frame_equal(frame, before)
        with self.assertRaises(ValueError):
            dc.handle_missing(pd.DataFrame({"x": [np.nan]}), "mean", ["x"])

    def test_both_outlier_methods(self):
        frame = pd.DataFrame({"x": [1.] * 30 + [100., np.nan]})
        for method in ("iqr", "3sigma"):
            mask = dc.detect_outliers(frame, ["x"], method)
            self.assertEqual(mask["x"].sum(), 1)
            self.assertFalse(mask.iloc[-1, 0])
            self.assertEqual(len(dc.handle_outliers(frame, ["x"], method, "drop")), 31)
            self.assertEqual(dc.handle_outliers(frame, ["x"], method, "median").iloc[-2, 0], 1.)

    def test_duplicates_normalize_encodings(self):
        frame = pd.DataFrame({"x": [2., 4., 4.], "c": ["甲", "乙", "乙"]})
        self.assertEqual(len(dc.remove_duplicates(frame)), 2)
        self.assertEqual(dc.normalize_data(frame, ["x"])["x"].tolist(), [0., 1., 1.])
        self.assertEqual(dc.normalize_data(pd.DataFrame({"x": [2., np.nan, 2.]}), ["x"])["x"].iloc[0], 0.)
        self.assertNotIn("c", dc.one_hot_encode(frame, ["c"]).columns)
        encoded, mapping = dc.label_encode(frame, ["c"])
        self.assertEqual(encoded["c"].tolist(), [0, 1, 1])
        self.assertTrue(mapping)

    def test_five_basic_charts(self):
        frame = pd.DataFrame({"x": [1., 2., 3., 4.], "y": [2., 3., 5., 9.], "c": ["甲", "乙", "甲", "乙"]})
        for kind in ("pie", "bar", "hist", "box", "scatter"):
            figure = generate_chart(frame, kind, "c" if kind in ("pie", "bar") else "x", "y")
            path = OUT / f"{kind}.png"
            save_chart(figure, path)
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))
            self.assertGreater(path.stat().st_size, 1000)
            figure.clear()

    def test_session_load_commit_undo_reset(self):
        original = pd.DataFrame({"x": [1., np.nan, 3.]})
        session = DataSession()
        session.load(original, "fixture")
        original.iloc[0, 0] = 999.
        self.assertEqual(session.current.iloc[0, 0], 1.)
        cleaned = dc.handle_missing(session.current, "mean", ["x"])
        session.commit(cleaned, "均值填充")
        session.undo()
        self.assertTrue(pd.isna(session.current.iloc[1, 0]))
        session.commit(cleaned, "均值填充")
        session.reset()
        self.assertTrue(pd.isna(session.current.iloc[1, 0]))
        session.undo()
        self.assertEqual(session.current.iloc[1, 0], 2.)


if __name__ == "__main__":
    unittest.main(verbosity=2)
