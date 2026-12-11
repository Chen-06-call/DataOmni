"""报告业务层：真实 DOCX/Markdown、快照、图片、指标和失败原子性。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime, timezone
import re
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote
from zipfile import ZipFile

import pandas as pd
from pandas.testing import assert_frame_equal
from PIL import Image
from docx import Document

from src.core.data_session import DataSession
from src.core.model_trainer import ModelResult
from src.core.report_exporter import ReportExporter, ReportChart
from src.paths import PROJECT_ROOT


class ReportExporterTests(unittest.TestCase):
    def setUp(self):
        out = PROJECT_ROOT / "草稿" / "report-0.2.0" / "tests"
        out.mkdir(exist_ok=True, parents=True)
        self.temp = tempfile.TemporaryDirectory(dir=out)
        self.folder = Path(self.temp.name)
        self.session = DataSession()
        self.session.load(pd.DataFrame({"收入": [1., None, 3.], "组别": ["a", "b", "a"]}), "收入.csv")
        self.session.commit(self.session.current.fillna({"收入": 2.}), "均值填充", fields=["收入"], parameters={"方法": "均值"})
        self.chart = self.folder / "原图.png"
        Image.new("RGB", (360, 180), "#0f62fe").save(self.chart)

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def text(doc):
        return "\n".join([p.text for p in doc.paragraphs]+[cell.text for t in doc.tables for row in t.rows for cell in row.cells])

    def test_full_reports_include_statistics_logs_image_model_and_relative_assets(self):
        original = self.session.current.copy(deep=True)
        metrics = pd.DataFrame({"指标": ["准确率", "F1"], "数值": [.8, .75], "说明": ["测试集", "加权"]})
        result = ModelResult("分类", "逻辑回归", metrics, pd.DataFrame(), notes=["测试集比例 20%"],
                             target_name="组别", feature_names=["收入"],
                             confusion=pd.DataFrame([[2, 1], [0, 2]], index=["a", "b"], columns=["a", "b"]))
        exporter = ReportExporter(self.session, chart_paths=[ReportChart("收入分布", self.chart)], model_result=result,
                                  generated_at=datetime(2026, 12, 12, tzinfo=timezone.utc))
        self.chart.unlink()  # 图像必须是导出请求时的快照，不能依赖之后仍存在的源文件。
        word = exporter.export(self.folder / "分析.docx")
        markdown = exporter.export(self.folder / "分析.md")
        document = Document(word)
        text = self.text(document)
        for value in ("收入.csv", "2026-12-12", "数据概览", "数据清洗记录", "可视化分析", "智能建模评估",
                      "准确率", "0.8", "逻辑回归", "收入分布", "均值填充", "测试集比例 20%", "混淆矩阵"):
            self.assertIn(value, text)
        self.assertEqual(len(document.inline_shapes), 1)
        with ZipFile(word) as archive:
            self.assertEqual(len([name for name in archive.namelist() if name.startswith("word/media/")]), 1)
        md = markdown.read_text(encoding="utf-8")
        relative = re.search(r"!\[图 1\]\((.*?)\)", md).group(1)
        self.assertFalse(Path(unquote(relative)).is_absolute())
        image = markdown.parent / unquote(relative)
        self.assertTrue(image.is_file())
        with Image.open(image) as content:
            self.assertEqual(content.getpixel((0, 0)), (15, 98, 254))
        self.assertIn("逻辑回归", md)
        self.assertIn("0.75", md)
        self.assertEqual(exporter.overview()[1:3], [("总行数", 3), ("总列数", 2)])
        assert_frame_equal(original, self.session.current)

    def test_snapshot_does_not_change_after_session_or_metrics_mutate(self):
        metrics = pd.DataFrame({"指标": ["R²"], "数值": [.9]})
        exporter = ReportExporter(self.session, model_metrics=metrics, algorithm_name="线性回归")
        self.session.current.iloc[0, 0] = 999
        metrics.iloc[0, 1] = -1
        self.assertEqual(exporter.frame.iloc[0, 0], 1.)
        self.assertEqual(exporter.metrics.iloc[0, 1], .9)

    def test_no_data_rejected_and_empty_imported_table_supported(self):
        with self.assertRaisesRegex(ValueError, "请先导入数据"):
            ReportExporter(DataSession())
        self.session.load(pd.DataFrame(columns=["字段"]), "empty.csv")
        exporter = ReportExporter(self.session)
        self.assertEqual(exporter.overview()[1], ("总行数", 0))
        for suffix in ("docx", "md"):
            output = exporter.export(self.folder / f"empty.{suffix}")
            content = self.text(Document(output)) if suffix == "docx" else output.read_text(encoding="utf-8")
            self.assertIn("暂无清洗记录", content)
            self.assertIn("暂无分析结果：尚未生成图表", content)
            self.assertIn("暂无分析结果：尚未运行模型", content)
        self.assertFalse(list(self.folder.glob("empty_assets_*")))

    def test_missing_corrupt_and_wrong_format_images_do_not_stop_reports(self):
        corrupt = self.folder / "corrupt.png"
        corrupt.write_text("broken", encoding="utf-8")
        wrong = self.folder / "wrong.jpg"
        Image.new("RGB", (16, 16)).save(wrong)
        exporter = ReportExporter(self.session, chart_paths=[self.chart, corrupt, wrong, self.folder / "missing.png"])
        for ext in ("md", "docx"):
            output = exporter.export(self.folder / ("partial."+ext))
            text = self.text(Document(output)) if ext == "docx" else output.read_text(encoding="utf-8")
            self.assertEqual(text.count("图表无法读取"), 3)
        self.assertEqual(len(Document(self.folder / "partial.docx").inline_shapes), 1)

    def test_failed_replace_keeps_existing_file_and_cleans_own_partial_assets(self):
        exporter = ReportExporter(self.session, chart_paths=[self.chart])
        for ext in ("md", "docx"):
            path = self.folder / ("keep."+ext)
            path.write_bytes(b"previous report")
            before = set(self.folder.iterdir())
            with patch("src.core.report_exporter.os.replace", side_effect=PermissionError("文件被占用")):
                with self.assertRaises(PermissionError):
                    exporter.export(path)
            self.assertEqual(path.read_bytes(), b"previous report")
            self.assertEqual(set(self.folder.iterdir()), before)

    def test_markdown_overwrite_does_not_overwrite_prior_asset_directories(self):
        exporter = ReportExporter(self.session, chart_paths=[("图表", self.chart)])
        path = self.folder / "重复.md"
        exporter.export(path)
        first = list(self.folder.glob("重复_assets_*"))[0]
        exporter.export(path)
        self.assertEqual(len(list(self.folder.glob("重复_assets_*"))), 2)
        self.assertTrue((first / "chart_01.png").exists())

    def test_special_labels_control_characters_and_mixed_types(self):
        self.session.load(pd.DataFrame({"A|B\n<C>": [1, None], "时间": pd.to_datetime(["2026-12-12", None]),
                                        "布尔": pd.Series([True, None], dtype="boolean")}), "特殊|名称.csv")
        exporter = ReportExporter(self.session, cleaning_logs=["参数包含\x01控制符"], model_metrics={"R²": .5})
        word = exporter.export(self.folder / "特殊.docx")
        md = exporter.export(self.folder / "特殊.md").read_text(encoding="utf-8")
        self.assertIn("A\\|B<br>&lt;C&gt;", md)
        self.assertNotIn("\x01", self.text(Document(word)))
        self.assertEqual(dict(exporter.type_distribution())["boolean"], 1)

    def test_unsupported_extension_does_not_create_output(self):
        exporter = ReportExporter(self.session)
        with self.assertRaises(ValueError):
            exporter.export(self.folder / "report.pdf")
        self.assertFalse((self.folder / "report.pdf").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
