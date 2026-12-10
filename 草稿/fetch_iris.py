"""只从 UCI 官方地址获取公开鸢尾花原始数据；运行一次后测试与演示均离线。"""
import csv
import hashlib
import io
import json
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "examples"
root.mkdir(exist_ok=True)
url = "https://archive.ics.uci.edu/ml/machine-learning-databases/iris/iris.data"
raw = urllib.request.urlopen(url, timeout=30).read()
rows = [r for r in csv.reader(io.StringIO(raw.decode("ascii"))) if r]
if len(rows) != 150 or any(len(r) != 5 for r in rows):
    raise ValueError("公开数据形状不符合预期，未写入示例。")
columns = ["萼片长度", "萼片宽度", "花瓣长度", "花瓣宽度", "品种"]
with (root / "iris.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(columns)
    writer.writerows(rows)
(root / "iris.source.json").write_text(json.dumps({
    "dataset": "Iris", "source": url, "homepage": "https://archive.ics.uci.edu/dataset/53/iris",
    "creator": "R. A. Fisher", "license": "CC BY 4.0 (UCI dataset page)",
    "retrieved_date": "2026-12-09", "original_sha256": hashlib.sha256(raw).hexdigest(),
    "transformation": "Column names translated to Chinese; UTF-8 BOM CSV, original values retained.",
    "rows": 150, "columns": 5
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("已获取 UCI Iris：150 行 × 5 列，已记录来源和原始 SHA-256。")
