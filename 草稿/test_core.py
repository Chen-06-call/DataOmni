"""独立业务验收：临时目录读写，不使用 GUI，不依赖在线数据。"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from file_converter import (read_file, read_text, convert_txt, export_data,
                            summarize_data, excel_sheets, detect_encoding)
from data_cleaner import (handle_missing, detect_outliers, handle_outliers,
                          remove_duplicates, normalize_data, one_hot_encode, label_encode)
from chart_generator import generate_chart, save_chart


class ConverterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def text(self, text, encoding="utf-8", name="data.txt"):
        path = self.root / name
        path.write_text(text, encoding=encoding)
        return path

    def test_encoding_and_delimiters(self):
        for encoding in ("utf-8", "utf-8-sig", "gbk", "utf-16"):
            for sep in (",", "\t", ";", " "):
                with self.subTest(encoding=encoding, sep=sep):
                    p = self.text(f"名称{sep}数值\n甲{sep}1\n乙{sep}2", encoding)
                    f = read_file(p)
                    self.assertEqual(f.shape, (2, 2))
                    self.assertEqual(f.iloc[0, 0], "甲")

    def test_western_ansi_manual(self):
        p = self.text("name;price\ncafé;3", "cp1252")
        self.assertEqual(read_text(p, encoding="cp1252").iloc[0, 0], "café")

    def test_western_ansi_auto(self):
        p = self.text("name;price\ncafé;3", "cp1252")
        self.assertEqual(read_text(p).iloc[0, 0], "café")

    def test_headers_start_and_preview(self):
        p = self.text("说明\nname;value\n单位说明\n" + "\n".join(f"a{i};{i}" for i in range(15)))
        f = read_text(p, header_row=2, data_start_row=4, nrows=10)
        self.assertEqual(f.shape, (10, 2))
        self.assertEqual(f.iloc[0, 1], 0)
        self.assertEqual(read_text(p, header_row=2, data_start_row=4).shape, (15, 2))

    def test_no_header(self):
        f = read_text(self.text("1|2\n3|4"), delimiter="|", header_row=None)
        self.assertEqual(f.columns.tolist(), ["字段_1", "字段_2"])
        self.assertEqual(f.shape, (2, 2))

    def test_quoted_csv(self):
        f = read_file(self.text('name,value\n"a,b",2\n"line\nbreak",3', name="x.csv"))
        self.assertEqual(f.iloc[0, 0], "a,b")
        self.assertEqual(f.iloc[1, 0], "line\nbreak")

    def test_bad_parameters_and_empty(self):
        p = self.text("a,b\n1,2")
        for options in ({"header_row": 0}, {"data_start_row": 1}, {"data_start_row": 20}, {"delimiter": "ab"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                read_text(p, **options)
        with self.assertRaises(ValueError):
            read_text(self.text(""))

    def test_bad_rows_raise(self):
        p = self.text("a,b\n1,2\n3,4,5")
        with self.assertRaises((pd.errors.ParserError, ValueError)):
            read_text(p, delimiter=",")

    def test_first_row_extra_columns_never_truncated(self):
        p = self.text("a,b\n1,2,3\n4,5,6")
        with self.assertRaises((pd.errors.ParserError, ValueError)):
            read_text(p, delimiter=",")

    def test_csv_xlsx_roundtrip(self):
        f = pd.DataFrame({"名称": ["甲", "乙"], "数值": [2.5, 3.5]})
        for ext in (".csv", ".xlsx"):
            with self.subTest(ext=ext):
                path = self.root / ("output" + ext)
                export_data(f, path)
                assert_frame_equal(f, read_file(path))

    def test_xlsx_sheets(self):
        p = self.root / "sheets.xlsx"
        with pd.ExcelWriter(p, engine="openpyxl") as writer:
            pd.DataFrame({"a": [1]}).to_excel(writer, sheet_name="第一页", index=False)
            pd.DataFrame({"b": [2]}).to_excel(writer, sheet_name="第二页", index=False)
        self.assertEqual(excel_sheets(p), ["第一页", "第二页"])
        self.assertEqual(read_file(p, sheet_name="第二页").iloc[0, 0], 2)

    def test_real_biff_xls(self):
        # BIFF2 标准工作表流，非改扩展名的 XLSX；用实际 xlrd 引擎解析。
        record = lambda code, body: struct.pack("<HH", code, len(body)) + body
        payload = record(0x0009, struct.pack("<HH", 2, 0x10))
        payload += record(0x0000, struct.pack("<HHHH", 0, 2, 0, 2))
        for col, label in enumerate((b"name", b"value")):
            payload += record(0x0004, struct.pack("<HH", 0, col) + b"\0\0\0" + bytes([len(label)]) + label)
        payload += record(0x0004, struct.pack("<HH", 1, 0) + b"\0\0\0\x01A")
        payload += record(0x0003, struct.pack("<HH", 1, 1) + b"\0\0\0" + struct.pack("<d", 42))
        payload += record(0x000A, b"")
        p = self.root / "legacy.xls"
        p.write_bytes(payload)
        f = read_file(p)
        self.assertEqual(f.iloc[0].tolist(), ["A", 42])

    def test_convert_and_summary(self):
        p = self.text("a;b\n1;\n2;3")
        output = self.root / "converted.xlsx"
        frame = convert_txt(p, output)
        self.assertTrue(output.exists())
        self.assertEqual(summarize_data(frame).iloc[1]["缺失数"], 1)
        self.assertEqual(summarize_data(frame).iloc[1]["缺失率"], 0.5)


class CleanerTests(unittest.TestCase):
    def setUp(self):
        self.f = pd.DataFrame({"x": [1., 2., np.nan, 2.], "group": ["a", "b", None, "b"]})

    def test_all_missing_strategies(self):
        for strategy, expected in (("mean", 5 / 3), ("median", 2), ("mode", 2), ("custom", 7)):
            with self.subTest(strategy=strategy):
                f = handle_missing(self.f, strategy, ["x"], value="7")
                self.assertAlmostEqual(f.loc[2, "x"], expected)
        self.assertEqual(len(handle_missing(self.f, "drop", ["x"])), 3)
        self.assertEqual(handle_missing(self.f, "mode", ["group"]).loc[2, "group"], "b")
        self.assertEqual(handle_missing(self.f, "custom", ["group"], "未知").loc[2, "group"], "未知")

    def test_no_mutation_and_failure_atomicity(self):
        original = self.f.copy(deep=True)
        handle_missing(self.f, "mean", ["x"])
        with self.assertRaises(ValueError):
            handle_missing(self.f, "mean", ["x", "group"])
        assert_frame_equal(self.f, original)

    def test_all_missing_errors(self):
        f = pd.DataFrame({"x": [np.nan, np.nan]})
        for strategy in ("mean", "median", "mode"):
            with self.subTest(strategy=strategy), self.assertRaises(ValueError):
                handle_missing(f, strategy, ["x"])
        self.assertEqual(handle_missing(f, "custom", ["x"], 0).x.tolist(), [0, 0])

    def test_nullable_int_fractional_fill(self):
        f = pd.DataFrame({"x": pd.Series([1, 2, None], dtype="Int64")})
        self.assertEqual(handle_missing(f, "mean", ["x"]).loc[2, "x"], 1.5)

    def test_iqr_and_sigma(self):
        f = pd.DataFrame({"x": [1.] * 30 + [100., np.nan]})
        for method in ("iqr", "3sigma"):
            with self.subTest(method=method):
                self.assertEqual(detect_outliers(f, ["x"], method).x.sum(), 1)
                self.assertEqual(len(handle_outliers(f, ["x"], method)), 31)
                self.assertEqual(handle_outliers(f, ["x"], method, "median").loc[30, "x"], 1)

    def test_degenerate_outliers(self):
        for values in ([1], [2, 2, 2], [np.nan, np.nan]):
            f = pd.DataFrame({"x": values})
            self.assertFalse(detect_outliers(f, ["x"]).any().any())

    def test_deduplicate_scope(self):
        self.assertEqual(len(remove_duplicates(self.f)), 3)
        self.assertEqual(len(remove_duplicates(self.f, ["group"])), 3)

    def test_normalization(self):
        f = pd.DataFrame({"x": [10., 20., np.nan], "constant": [7., 7., np.nan]})
        r = normalize_data(f, ["x", "constant"])
        self.assertEqual(r.x.iloc[:2].tolist(), [0., 1.])
        self.assertEqual(r.constant.iloc[:2].tolist(), [0., 0.])
        self.assertTrue(pd.isna(r.x.iloc[2]))

    def test_encoding_mapping_and_missing(self):
        r, mapping = label_encode(self.f, ["group"])
        self.assertEqual(r.group.tolist(), [0, 1, -1, 1])
        self.assertEqual(mapping["group"], {"a": 0, "b": 1})
        hot = one_hot_encode(self.f, ["group"])
        self.assertEqual(hot.filter(like="group_").sum(axis=1).tolist(), [1, 1, 1, 1])

    def test_onehot_collision_and_limit(self):
        with self.assertRaises(ValueError):
            one_hot_encode(pd.DataFrame({"a": ["x"], "a_x": [1]}), ["a"])
        with self.assertRaises(ValueError):
            one_hot_encode(pd.DataFrame({"a": range(201)}), ["a"])

    def test_invalid_types_fields_infinity(self):
        for call in (lambda: normalize_data(self.f, ["group"]),
                     lambda: handle_missing(self.f, "mean", []),
                     lambda: label_encode(self.f, ["none"]),
                     lambda: normalize_data(pd.DataFrame({"x": [np.inf]}), ["x"])):
            with self.assertRaises(ValueError):
                call()


class ChartTests(unittest.TestCase):
    def test_all_charts_and_save(self):
        f = pd.DataFrame({"类别": ["甲", "乙", "甲", None], "x": [1., 2., 3., np.inf], "y": [3., 4., 7., 8.]})
        with tempfile.TemporaryDirectory() as root:
            for kind in ("pie", "bar", "hist", "box", "scatter"):
                with self.subTest(kind=kind):
                    fig = generate_chart(f, kind, "类别" if kind in {"pie", "bar"} else "x", "y")
                    p = save_chart(fig, Path(root) / f"{kind}.png")
                    self.assertGreater(p.stat().st_size, 1000)
                    self.assertEqual(p.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                    fig.clear()

    def test_category_totals_not_lost(self):
        f = pd.DataFrame({"x": list(range(30))})
        fig = generate_chart(f, "bar", "x", top_n=5)
        self.assertEqual(sum(p.get_height() for p in fig.axes[0].patches), 30)
        self.assertEqual(len(fig.axes[0].patches), 5)

    def test_chart_validation(self):
        f = pd.DataFrame({"x": [None], "text": ["a"]})
        for args in (("hist", "text"), ("pie", "x"), ("scatter", "x", "missing"), ("other", "text")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                generate_chart(f, *args)


if __name__ == "__main__":
    unittest.main(verbosity=2)
