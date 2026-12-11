"""用公开鸢尾花和明确标注的质量演示数据生成可复验的报告样例。"""
from pathlib import Path
import json
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.core.data_session import DataSession
from src.core.file_converter import read_file, export_data
from src.core.data_cleaner import handle_missing, remove_duplicates
from src.core.chart_generator import generate_chart, save_chart
from src.core.model_trainer import train_classification
from src.core.report_exporter import ReportExporter, ReportChart
from src.paths import EXAMPLES_DIR


def main():
    out = ROOT / "草稿" / "report-0.2.0" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    data = read_file(EXAMPLES_DIR / "iris.csv")
    # 仅为验证清洗记录构造缺失/重复；原始公开数据与 assets 不变。
    data.iloc[0, 0] = float("nan")
    data = pd.concat([data, data.iloc[[10]]], ignore_index=True)
    source = out / "iris_quality_demo.csv"
    export_data(data, source)
    session = DataSession()
    session.load(data, source.name)
    first = str(data.columns[0])
    session.commit(handle_missing(session.current, "mean", [first]), "均值填充", operation_type="缺失值处理",
                   fields=[first], parameters={"方法": "均值", "演示数据说明": "公开 Iris 派生；人工置空 1 个单元格验证清洗"})
    session.commit(remove_duplicates(session.current), "删除整行重复", operation_type="重复值去重",
                   parameters={"范围": "整行", "演示数据说明": "导入前追加 1 条重复样本"})
    columns = list(session.current.columns)
    model = train_classification(session.current, columns[-1], columns[:-1], "逻辑回归")
    chart = generate_chart(session.current, "violin", x=columns[-1], y=first,
                           title="鸢尾花：各品种的萼片长度分布", colors=["#0f62fe", "#4589ff", "#002d9c"])
    image = save_chart(chart, out / "iris_violin.png", dpi=180)
    figures = [ReportChart("各品种萼片长度分布", image)]
    # 为示例报告保留一张配套混淆矩阵；GUI 会汇总当前全部模型图表。
    name, figure = next(iter(model.figures.items()))
    path = save_chart(figure, out / "model_confusion.png", dpi=180)
    figures.append(ReportChart(f"逻辑回归：{name}", path))
    exporter = ReportExporter(session, chart_paths=figures, model_result=model)
    stamp = datetime.now().strftime("%Y%m%d")
    outputs = [exporter.export(out / f"DataOmni_Analysis_Report_{stamp}.{ext}") for ext in ("docx", "md")]
    (out / "sample-evidence.json").write_text(json.dumps({
        "source": "assets/examples/iris.csv，来源说明见 assets/examples/iris.source.json",
        "quality_demo": "在副本中置空 1 个单元格并追加 1 条重复行；不是原始 Iris 的缺陷",
        "before": [151, 5], "after": list(session.current.shape), "operations": session.operation_records,
        "algorithm": model.algorithm, "metrics": model.metrics.to_dict(orient="records"),
        "reports": list(map(str, outputs)), "images": [item.name for item in figures],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(map(str, outputs)))


if __name__ == "__main__":
    main()
