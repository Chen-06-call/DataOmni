"""从会话快照生成 Word / Markdown 报告，不读取 GUI，也不修改分析状态。"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
import html
import numbers
import math
import os
import re
import shutil
import tempfile
from urllib.parse import quote

import pandas as pd
from PIL import Image

from src.version import __version__


def _text(value):
    """移除 XML 不接受的控制符，保留用户文本与换行。"""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", str(value))


def _md(value):
    return html.escape(_text(value), quote=False).replace("\\", "\\\\").replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def _metric_text(value):
    # 指标展示保留 6 位有效数字，避免长浮点小数撑宽表格；不改变模型原始指标。
    if isinstance(value, numbers.Real) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            return "无定义" if math.isnan(float(value)) else _text(value)
        return f"{value:.6g}"
    return _text(value)


@dataclass(frozen=True)
class ReportChart:
    name: str
    path: str | Path
    key: str | None = None
    section: str = "charts"


class ReportExporter:
    """接收 DataSession、日志、显式 PNG 路径和可选模型结果。

    构造时复制会话及指标；只接收本次分析的图片，不扫描目录混入其他数据集。
    chart_paths 支持路径、ReportChart 或 (名称, 路径)，add_chart 可补充工作线程生成的 PNG。
    """
    def __init__(self, session, cleaning_logs=None, chart_paths=None, model_metrics=None, *,
                 model_result=None, algorithm_name=None, generated_at=None, sections=None,
                 template="标准版", business_results=None, advanced_results=None,
                 sentiment_result=None, content_selection=None):
        if session.current is None:
            raise ValueError("请先导入数据")
        self.frame = session.current.copy(deep=True)
        self.dataset_name = Path(str(session.source)).name or "未命名数据集"
        self.generated_at = generated_at or datetime.now().astimezone()
        self.template = template or "标准版"
        self.sections = set(("overview", "cleaning", "charts", "model", "business", "advanced", "sentiment") if sections is None else sections)
        # None 保留旧调用方“全部包含”的语义；UI 新版传入明确的内容 ID 集合。
        self.content_selection = None if content_selection is None else set(content_selection)
        # Figures are supplied as PNG snapshots separately, never deepcopy an active Tk canvas.
        self.business_results = [deepcopy({k:v for k,v in item.items() if k != 'figure'}) for item in business_results or []]
        self.advanced_results = [deepcopy({k:v for k,v in item.items() if k != 'figure'}) for item in advanced_results or []]
        self.sentiment_result = deepcopy(sentiment_result) if isinstance(sentiment_result, dict) else None
        self.logs = deepcopy(list(session.operation_records if cleaning_logs is None else cleaning_logs))
        self.algorithm = _text(algorithm_name or getattr(model_result, "algorithm", ""))
        self.task = _text(getattr(model_result, "task", ""))
        self.target = _text(getattr(model_result, "target_name", "") or "无（聚类或未指定）")
        self.features = list(getattr(model_result, "feature_names", []))
        self.notes = list(getattr(model_result, "notes", []))
        metrics = model_metrics if model_metrics is not None else getattr(model_result, "metrics", None)
        if isinstance(metrics, pd.DataFrame):
            self.metrics = metrics.copy(deep=True)
        elif metrics is not None:
            self.metrics = pd.DataFrame([(k, v) for k, v in dict(metrics).items()], columns=["指标", "数值"])
        else:
            self.metrics = pd.DataFrame()
        confusion = getattr(model_result, "confusion", None)
        self.confusion = confusion.copy(deep=True) if confusion is not None else None
        self.charts = []
        for item in chart_paths or []:
            self.add_chart(item)

    def add_chart(self, item):
        if isinstance(item, ReportChart):
            name, path, key, section = item.name, Path(item.path), item.key, item.section
        elif isinstance(item, tuple):
            name, path = item[0], Path(item[1])
            key = item[2] if len(item) > 2 else None
            section = item[3] if len(item) > 3 else "charts"
        else:
            path = Path(item)
            name = path.stem
            key = None
            section = "charts"
        if not self._has(section) or (key and self.content_selection is not None and key not in self.content_selection):
            return self
        try:
            data = path.read_bytes()
            with Image.open(BytesIO(data)) as image:
                if image.format != "PNG":
                    raise ValueError("报告图表需要 PNG 格式")
                image.verify()
            self.charts.append((_text(name), data, None, key, section))
        except (OSError, ValueError, SyntaxError) as exc:
            # 单张缺失或损坏不阻断其他内容；在图表对应位置说明原因。
            self.charts.append((_text(name), None, f"图表无法读取：{path.name}（{_text(exc)}）", key, section))
        return self

    def _section_charts(self, section):
        return [(name, data, error) for name, data, error, key, chart_section in self.charts
                if chart_section == section and self._has(section)
                and (self.content_selection is None or key is None or key in self.content_selection)]

    def _selected_charts(self):
        return [(name, data, error, section) for name, data, error, key, section in self.charts
                if self._has(section)
                and (self.content_selection is None or key is None or key in self.content_selection)]

    def overview(self):
        frame = self.frame
        missing = int(frame.isna().sum().sum())
        return [
            ("数据集", self.dataset_name), ("总行数", len(frame)), ("总列数", len(frame.columns)),
            ("缺失值数量", missing), ("含缺失行数", int(frame.isna().any(axis=1).sum())),
            ("缺失比例", f"{missing/frame.size:.2%}" if frame.size else "0.00%"),
        ]

    def fields(self):
        # 用位置访问可兼容非字符串字段，避免改变现有会话的列名。
        return [(str(name), str(self.frame.iloc[:, i].dtype), int(self.frame.iloc[:, i].isna().sum()),
                 f"{self.frame.iloc[:, i].isna().mean():.2%}" if len(self.frame) else "0.00%")
                for i, name in enumerate(self.frame.columns)]

    def type_distribution(self):
        return list(self.frame.dtypes.astype(str).value_counts().items())

    def _model_rows(self):
        return [[_metric_text(value) for value in row] for row in self.metrics.itertuples(index=False, name=None)]

    def export(self, path):
        path = Path(path).expanduser().absolute()
        if path.suffix.lower() not in (".docx", ".md"):
            raise ValueError("报告仅支持 Word (.docx) 或 Markdown (.md)。")
        if not path.parent.is_dir():
            raise ValueError("报告保存目录不存在。")
        return self._word(path) if path.suffix.lower() == ".docx" else self._markdown(path)

    def _has(self, section):
        return section in self.sections

    def _content(self, key):
        return self.content_selection is None or key in self.content_selection

    def _model_has(self, name):
        return self.content_selection is None or f"model:{name}" in self.content_selection

    @staticmethod
    def _business_display(frame):
        """Format presentation copies without rounding the underlying analysis/export tables."""
        if not isinstance(frame,pd.DataFrame):return None
        display=frame.copy()
        for column in display:
            if column == '占比':
                display[column]=display[column].map(lambda value:f'{value:.1%}')
            elif pd.api.types.is_datetime64_any_dtype(display[column]):
                display[column]=display[column].dt.strftime('%Y-%m-%d')
            elif pd.api.types.is_float_dtype(display[column]):
                display[column]=display[column].map(lambda value:f'{value:,.2f}' if pd.notna(value) else '—')
        if 'R_score' in display:
            display=display.rename(columns={display.columns[0]:'客户', 'R_score':'R得分','F_score':'F得分',
                                            'M_score':'M得分','RFM_score':'总分','RF_score':'总分'})
        return display

    def _business_rows(self):
        rows = []
        for index, item in enumerate(self.business_results):
            title = _text(item.get("title", "业务分析"))
            summary = _text(item.get("summary", ""))
            table = item.get("table")
            detail = item.get("detail")
            selected = self.content_selection is None or any(
                self._content(f"business:{index}:{part}") for part in ("summary", "table", "detail", "figure")
            )
            if not selected:
                continue
            rows.append((index, title, summary if self._content(f"business:{index}:summary") else "",
                         self._business_display(table) if self._content(f"business:{index}:table") else None,
                         self._business_display(detail) if self._content(f"business:{index}:detail") else None))
        return rows

    def _advanced_rows(self):
        rows = []
        for index, item in enumerate(self.advanced_results):
            if not isinstance(item, dict):
                continue
            title = _text(item.get("title", "高级算法结果"))
            summary = _text(item.get("summary", ""))
            table = item.get("table")
            selected = self.content_selection is None or any(
                self._content(f"advanced:{index}:{part}") for part in ("summary", "table", "figure")
            )
            if not selected:
                continue
            rows.append((index, title, summary if self._content(f"advanced:{index}:summary") else "",
                         table if self._content(f"advanced:{index}:table") and isinstance(table, pd.DataFrame) else None))
        return rows

    def _sentiment_summary(self):
        if self.sentiment_result:
            summary = _text(self.sentiment_result.get("summary", "")) if self._content("sentiment:summary") else ""
            table = self.sentiment_result.get("table") if self._content("sentiment:table") else None
            return summary, table
        # 情感分析写回当前会话后，即使 UI 没有显式传结果，也能在报告中给出摘要。
        if "Sentiment_Label" in self.frame.columns:
            counts = self.frame["Sentiment_Label"].value_counts(dropna=False).rename_axis("情感").reset_index(name="数量")
            counts["占比"] = counts["数量"] / max(len(self.frame), 1)
            return ("根据当前数据中的 Sentiment_Label 汇总。" if self._content("sentiment:summary") else "",
                    counts if self._content("sentiment:table") else None)
        return "", None

    def _section_numbers(self):
        canonical = ("overview", "cleaning", "charts", "model", "advanced", "business", "sentiment")
        return {key: i + 1 for i, key in enumerate(key for key in canonical if self._has(key))}

    def _template_limit(self):
        return {"精简版": 20, "标准版": 100, "详细版": 1000}.get(self.template, 100)

    @staticmethod
    def _table_md(headers, rows):
        return "\n".join(["| " + " | ".join(_md(v) for v in headers) + " |",
                          "| " + " | ".join("---" for _ in headers) + " |"] +
                         ["| " + " | ".join(_md(_metric_text(v)) for v in row) + " |" for row in rows])

    def _log_lines(self, record):
        if not isinstance(record, dict):
            return [_text(record)]
        lines = [f"时间：{record.get('时间', '未记录')}",
                 f"字段：{record.get('字段') or '全部字段'}", f"参数：{record.get('参数', '{}')}"]
        for before, after, label in (("清洗前行数", "清洗后行数", "行数"), ("清洗前缺失值", "清洗后缺失值", "缺失值")):
            if before in record and after in record:
                lines.append(f"{label}：{record[before]} → {record[after]}")
        return lines

    def _markdown(self, path):
        stamp = self.generated_at.isoformat(sep=" ", timespec="seconds")
        numbers_ = self._section_numbers()
        limit = self._template_limit()
        parts = ["# 智数全析 DataOmni 数据分析报告", f"数据集：{_md(self.dataset_name)}", f"生成时间：{stamp}",
                 f"软件版本：{__version__}", f"报告模板：{_md(self.template)}", f"排版模式：{_md(self.template)}（表格最多展示 {limit} 行）", "本报告汇总生成时的当前数据、已执行操作和现有分析结果；不自动推断因果关系或模型适用性。"]
        if self._has("overview"):
            parts += [f"## {numbers_['overview']}、数据概览", self._table_md(["项目", "当前数据"], self.overview()),
                      "### 字段类型分布", self._table_md(["类型", "字段数"], self.type_distribution()),
                      "### 字段与缺失概览", self._table_md(["字段", "类型", "缺失数量", "缺失比例"], self.fields())]
        if self._has("cleaning"):
            parts.append(f"## {numbers_['cleaning']}、数据清洗记录")
            selected_logs = [(i, record) for i, record in enumerate(self.logs) if self._content(f"cleaning:{i}")]
            if not selected_logs: parts.append("暂无已选择的清洗记录。" if self.logs else "暂无清洗记录。")
            for i, record in selected_logs:
                label = record.get("操作类型", "清洗操作") if isinstance(record, dict) else "清洗操作"
                parts += [f"### {i + 1}. {_md(label)}", "\n\n".join(_md(v) for v in self._log_lines(record))]
        if self._has("charts"):
            parts.append(f"## {numbers_['charts']}、可视化分析")
        assets = None
        temporary = None
        try:
            if any(data for _name, data, _error, _section in self._selected_charts()):
                # 每次导出创建独立资源目录；不覆盖或清理其他报告的图表。
                assets = Path(tempfile.mkdtemp(prefix=path.stem+"_assets_", dir=path.parent))
            if not self._has("charts"):
                pass
            elif not self._section_charts("charts"):
                parts.append("暂无分析结果：尚未生成图表。")
            for i, (name, data, error) in enumerate(self._section_charts("charts"), 1):
                parts.append(f"### 图 {i}　{_md(name)}")
                if error:
                    parts.append(_md(error))
                else:
                    image_path = assets / f"chart_{i:02d}.png"
                    image_path.write_bytes(data)
                    relative = quote(image_path.relative_to(path.parent).as_posix(), safe="/")
                    parts.append(f"![图 {i}]({relative})")
            if self._has("model"):
                parts.append(f"## {numbers_['model']}、智能建模评估")
                if self.metrics.empty: parts.append("暂无分析结果：尚未运行模型。")
                else:
                    if self._model_has("details"):
                        parts += [f"算法：{_md(self.algorithm or '未提供算法名称')}", f"任务：{_md(self.task or '未指定')}", f"目标字段：{_md(self.target)}", f"特征字段：{_md('、'.join(map(str, self.features)) or '未提供')} "]
                    if self._model_has("metrics"):
                        parts.append(self._table_md(self.metrics.columns, self._model_rows()))
                    if self._model_has("confusion") and self.confusion is not None:
                        parts += ["### 混淆矩阵（行是真实类别，列是预测类别）", self._table_md(["真实 / 预测"]+list(self.confusion.columns), [[index]+list(row) for index, row in zip(self.confusion.index, self.confusion.values)])]
                    if self.content_selection is None or "model:notes" in self.content_selection:
                        parts.extend(_md(note) for note in self.notes)
                for i, (name, data, error) in enumerate(self._section_charts("model"), 1):
                    parts.append(f"### 图表：{_md(name)}")
                    if error:
                        parts.append(_md(error))
                    else:
                        image_path = assets / f"model_{i:02d}.png"
                        image_path.write_bytes(data)
                        relative = quote(image_path.relative_to(path.parent).as_posix(), safe="/")
                        parts.append(f"![{_md(name)}]({relative})")
            if self._has("advanced"):
                parts.append(f"## {numbers_['advanced']}、高级算法结果")
                advanced_rows = self._advanced_rows()
                if not advanced_rows:
                    parts.append("暂无高级算法结果。")
                for _index, title, summary, table in advanced_rows:
                    parts.append(f"### {_md(title)}")
                    if summary: parts.append(_md(summary))
                    if table is not None and not table.empty:
                        parts.append(self._table_md(list(table.columns), table.head(limit).itertuples(index=False, name=None)))
                for i, (name, data, error) in enumerate(self._section_charts("advanced"), 1):
                    parts.append(f"#### 图表：{_md(name)}")
                    if error:
                        parts.append(_md(error))
                    else:
                        image_path = assets / f"advanced_{i:02d}.png"
                        image_path.write_bytes(data)
                        relative = quote(image_path.relative_to(path.parent).as_posix(), safe="/")
                        parts.append(f"![{_md(name)}]({relative})")
            if self._has("business"):
                parts.append(f"## {numbers_['business']}、业务模板分析")
                if not self.business_results:
                    parts.append("暂无业务模板结果。")
                for _index, title, summary, table, detail in self._business_rows():
                    parts.append(f"### {_md(title)}")
                    if summary: parts.append(_md(summary))
                    if table is not None and not table.empty: parts.append(self._table_md(list(table.columns), table.head(limit).itertuples(index=False, name=None)))
                    if detail is not None and not detail.empty:
                        parts += ["#### 客户明细", self._table_md(list(detail.columns), detail.head(limit).itertuples(index=False, name=None))]
                for i, (name, data, error) in enumerate(self._section_charts("business"), 1):
                    parts.append(f"#### 图表：{_md(name)}")
                    if error:
                        parts.append(_md(error))
                    else:
                        image_path = assets / f"business_{i:02d}.png"
                        image_path.write_bytes(data)
                        relative = quote(image_path.relative_to(path.parent).as_posix(), safe="/")
                        parts.append(f"![{_md(name)}]({relative})")
            if self._has("sentiment"):
                parts.append(f"## {numbers_['sentiment']}、情感分析")
                sentiment_summary, sentiment_table = self._sentiment_summary()
                if sentiment_summary: parts.append(_md(sentiment_summary))
                if sentiment_table is not None and not sentiment_table.empty:
                    parts.append(self._table_md(list(sentiment_table.columns), sentiment_table.head(limit).itertuples(index=False, name=None)))
                elif not sentiment_summary:
                    parts.append("暂无情感分析结果。")
            parts.append("说明：统计口径为生成时的当前数据。监督模型指标使用模型记录的测试集口径；聚类使用当前有效样本。Markdown 请与同级图片资源目录一起分享。")
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".md", dir=path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write("\n\n".join(parts)+"\n")
            os.replace(temporary, path)
            return path
        except Exception:
            if assets is not None:
                # 只清理由本次 mkdtemp 创建且位于目标父目录中的资源。
                if assets.parent == path.parent and assets.name.startswith(path.stem+"_assets_"):
                    shutil.rmtree(assets)
            raise
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _word(self, path):
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        document = Document()
        numbers_ = self._section_numbers()
        limit = self._template_limit()
        compact = self.template == "精简版"
        section = document.sections[0]
        section.page_width, section.page_height = Inches(8.5), Inches(11)
        section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
        for name, size in (("Normal", 10.5 if compact else 12), ("Title", 18), ("Heading 1", 14 if compact else 15), ("Heading 2", 12 if compact else 13), ("Heading 3", 11), ("Caption", 10)):
            style = document.styles[name]
            style.font.name = "Times New Roman"
            style.font.size = Pt(size)
            style.font.color.rgb = RGBColor.from_string("161616")
            rpr = style.element.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            if fonts is not None:
                for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                    fonts.attrib.pop(qn("w:"+attr), None)
                fonts.set(qn("w:eastAsia"), "宋体")
            style.paragraph_format.space_after = Pt(6)
            style.paragraph_format.line_spacing = 1.1
        for border in document.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
            border.set(qn("w:val"), "nil")
        for name in ("Heading 1", "Heading 2"):
            document.styles[name].paragraph_format.space_before = Pt(12)
            document.styles[name].paragraph_format.keep_with_next = True
        document.core_properties.title = "智数全析 DataOmni 数据分析报告"
        document.core_properties.author = "DataOmni"
        document.add_heading("智数全析 DataOmni 数据分析报告", 0)
        document.add_paragraph("数据集："+_text(self.dataset_name))
        document.add_paragraph("生成时间："+self.generated_at.isoformat(sep=" ", timespec="seconds"))
        document.add_paragraph("软件版本："+__version__)
        document.add_paragraph(f"报告模板：{_text(self.template)}（表格最多展示 {limit} 行）")
        document.add_paragraph("本报告汇总生成时的当前数据、已执行操作和现有分析结果；不自动推断因果关系或模型适用性。")

        def table(headers, rows, widths=None):
            rows = list(rows)[:limit]
            headers = list(headers)
            if widths is None and '客户分层' in headers:
                weights={'客户':.75,'R':.42,'F':.42,'M':.9,'R得分':.58,'F得分':.58,'M得分':.58,'总分':.5,'客户分层':1.4}
                columns=[weights.get(str(header),1.) for header in headers]
                widths=[6.5*value/sum(columns) for value in columns]
            tbl = document.add_table(rows=1, cols=len(headers))
            tbl.autofit = False
            for col, width in zip(tbl.columns, widths or [6.5/len(headers)]*len(headers)):
                col.width = Inches(width)
            for cell, width in zip(tbl.rows[0].cells, widths or [6.5/len(headers)]*len(headers)):
                cell.width = Inches(width)
            repeat = OxmlElement("w:tblHeader")
            tbl.rows[0]._tr.get_or_add_trPr().append(repeat)
            for index, values in enumerate([list(headers)]+rows):
                row = tbl.rows[0] if index == 0 else tbl.add_row()
                for cell, value in zip(row.cells, values):
                    cell.text = _metric_text(value)
                    properties = cell._tc.get_or_add_tcPr()
                    shade = OxmlElement("w:shd")
                    shade.set(qn("w:fill"), "0F62FE" if index == 0 else "F4F4F4" if index%2 else "FFFFFF")
                    properties.append(shade)
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.space_after = Pt(2)
                        paragraph.paragraph_format.space_before = Pt(2)
                        for run in paragraph.runs:
                            run.font.size = Pt(10.5)
                            run.bold = index == 0
                            if index == 0:
                                run.font.color.rgb = RGBColor(255, 255, 255)
                # 小表整体保留；大表允许跨页并重复表头，避免少量尾行孤立到下一页。
                if index == 0 or (len(rows) <= 8 and index < len(rows)):
                    for cell in row.cells:
                        cell.paragraphs[0].paragraph_format.keep_with_next = True
            document.add_paragraph().paragraph_format.space_after = Pt(0)
            return tbl

        if self._has("overview"):
            document.add_heading(f"{numbers_['overview']}、数据概览", 1)
            table(["项目", "当前数据"], self.overview(), [2., 4.5])
            document.add_heading("字段类型分布", 2)
            table(["类型", "字段数"], self.type_distribution(), [4.5, 2.])
            document.add_heading("字段与缺失概览", 2)
            table(["字段", "类型", "缺失数量", "缺失比例"], self.fields(), [2.5, 1.5, 1.25, 1.25])
        if self._has("cleaning"):
            document.add_heading(f"{numbers_['cleaning']}、数据清洗记录", 1)
            if not self.logs:
                document.add_paragraph("暂无清洗记录。")
            selected_logs = [(index, record) for index, record in enumerate(self.logs)
                             if self._content(f"cleaning:{index}")]
            for index, record in selected_logs:
                name = record.get("操作类型", "清洗操作") if isinstance(record, dict) else "清洗操作"
                document.add_heading(f"{index + 1}. {_text(name)}", 2)
                for line in self._log_lines(record):
                    document.add_paragraph(_text(line))
        if self._has("charts"):
            document.add_heading(f"{numbers_['charts']}、可视化分析", 1)
            if not self._section_charts("charts"):
                document.add_paragraph("暂无分析结果：尚未生成图表。")
            for index, (name, data, error) in enumerate(self._section_charts("charts"), 1):
                document.add_heading(f"图 {index}　{name}", 2)
                if error:
                    document.add_paragraph(error)
                    continue
                with Image.open(BytesIO(data)) as image:
                    width, height = image.size
                factor = min(6.5/width, 3.6/height)
                paragraph = document.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.paragraph_format.keep_with_next = True
                paragraph.add_run().add_picture(BytesIO(data), width=Inches(width*factor), height=Inches(height*factor))
                caption = document.add_paragraph(f"图 {index}　{name}", style="Caption")
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if self._has("model"):
            document.add_heading(f"{numbers_['model']}、智能建模评估", 1)
            if self.metrics.empty:
                document.add_paragraph("暂无分析结果：尚未运行模型。")
            else:
                if self._model_has("details"):
                    for label, value in (("算法", self.algorithm or "未提供算法名称"), ("任务", self.task or "未指定"),
                                         ("目标字段", self.target), ("特征字段", "、".join(map(str, self.features)) or "未提供")):
                        document.add_paragraph(f"{label}：{_text(value)}")
                selected_model_content = any(self._model_has(part) for part in ("details", "metrics", "confusion", "notes"))
                if not selected_model_content:
                    document.add_paragraph("本次未选择模型详情、指标或说明。")
                if self._model_has("metrics") and not self.metrics.empty:
                    table(self.metrics.columns, self._model_rows())
                if self._model_has("confusion") and self.confusion is not None:
                    document.add_heading("混淆矩阵", 2)
                    document.add_paragraph("行是真实类别，列是预测类别。")
                    if len(self.confusion.columns) <= 8:
                        table(["真实 / 预测"]+list(self.confusion.columns), [[index]+list(row) for index, row in zip(self.confusion.index, self.confusion.values)])
                    else:
                        for index, row in self.confusion.iterrows():
                            document.add_paragraph(_text(index)+"："+"；".join(f"{_text(k)}={v}" for k, v in row.items()))
                if self.content_selection is None or "model:notes" in self.content_selection:
                    for note in self.notes:
                        document.add_paragraph(_text(note))
            for name, data, error in self._section_charts("model"):
                document.add_heading(f"图表：{name}", 3)
                if error:
                    document.add_paragraph(error)
                else:
                    with Image.open(BytesIO(data)) as image:
                        width, height = image.size
                    factor = min(6.5/width, 3.6/height)
                    document.add_picture(BytesIO(data), width=Inches(width*factor), height=Inches(height*factor))
        if self._has("advanced"):
            document.add_heading(f"{numbers_['advanced']}、高级算法结果", 1)
            advanced_rows = self._advanced_rows()
            if not advanced_rows:
                document.add_paragraph("暂无高级算法结果。")
            for _index, title, summary, table_frame in advanced_rows:
                document.add_heading(title, 2)
                if summary: document.add_paragraph(summary)
                if table_frame is not None and not table_frame.empty:
                    table(list(table_frame.columns), table_frame.head(limit).itertuples(index=False, name=None))
            for name, data, error in self._section_charts("advanced"):
                document.add_heading(f"图表：{name}", 3)
                if error:
                    document.add_paragraph(error)
                else:
                    with Image.open(BytesIO(data)) as image:
                        width, height = image.size
                    factor = min(6.5/width, 3.6/height)
                    document.add_picture(BytesIO(data), width=Inches(width*factor), height=Inches(height*factor))
        if self._has("business"):
            document.add_heading(f"{numbers_['business']}、业务模板分析", 1)
            if not self.business_results:
                document.add_paragraph("暂无业务模板结果。")
            for _index, title, summary, table_frame, detail_frame in self._business_rows():
                document.add_heading(title, 2)
                if summary: document.add_paragraph(summary)
                if table_frame is not None and not table_frame.empty:
                    table(list(table_frame.columns), table_frame.head(limit).itertuples(index=False, name=None))
                if detail_frame is not None and not detail_frame.empty:
                    document.add_heading("客户明细", 3)
                    table(list(detail_frame.columns), detail_frame.head(limit).itertuples(index=False, name=None))
            for name, data, error in self._section_charts("business"):
                document.add_heading(f"图表：{name}", 3)
                if error:
                    document.add_paragraph(error)
                else:
                    with Image.open(BytesIO(data)) as image:
                        width, height = image.size
                    factor = min(6.5/width, 3.6/height)
                    document.add_picture(BytesIO(data), width=Inches(width*factor), height=Inches(height*factor))
        if self._has("sentiment"):
            document.add_heading(f"{numbers_['sentiment']}、情感分析", 1)
            sentiment_summary, sentiment_table = self._sentiment_summary()
            if sentiment_summary: document.add_paragraph(sentiment_summary)
            if sentiment_table is not None and not sentiment_table.empty:
                table(list(sentiment_table.columns), sentiment_table.head(limit).itertuples(index=False, name=None))
            elif not sentiment_summary:
                document.add_paragraph("暂无情感分析结果。")
        document.add_paragraph("说明：统计口径为生成时的当前数据。监督模型指标使用模型记录的测试集口径；聚类使用当前有效样本。")
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), "PAGE")
        footer._p.append(field)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".docx", dir=path.parent, delete=False) as stream:
                temporary = Path(stream.name)
            document.save(temporary)
            os.replace(temporary, path)
            return path
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
