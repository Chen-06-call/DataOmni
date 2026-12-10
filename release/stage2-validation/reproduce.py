from pathlib import Path
import os
import sys
os.environ.setdefault("MPLBACKEND", "Agg")
import numpy as np
import pandas as pd
from sklearn.datasets import load_breast_cancer, load_diabetes, load_iris
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import model_trainer as mt

root = Path(__file__).parent
out = root / "repro-output"
out.mkdir(exist_ok=True)

iris = load_iris(as_frame=True).frame.rename(columns={"target": "label"})
iris["label"] = iris["label"].map({0: "setosa", 1: "versicolor", 2: "virginica"})
diabetes = load_diabetes(as_frame=True).frame
breast = load_breast_cancer(as_frame=True).frame.rename(columns={"target": "label"})

results = {}
for algo in ("线性回归", "随机森林回归"):
    results[algo] = mt.train_regression(diabetes, "target", ["bmi", "bp", "age"], algo, .2)
for algo in ("逻辑回归", "随机森林分类"):
    results[algo] = mt.train_classification(iris, "label", list(iris.columns[:-1]), algo, .2)
results["K-Means"] = mt.train_clustering(iris.drop(columns="label"), ["sepal length (cm)", "sepal width (cm)"], 3)

for name, result in results.items():
    mt.export_metrics(result, out / f"{name}-metrics.csv")
    mt.export_predictions(result, out / f"{name}-predictions.xlsx")
    mt.export_figures(result, out / name, ".png")
    print(name, len(result.figures), result.metrics.shape, result.predictions.shape)

# Mixed object features and missing values.
mixed = iris[["sepal length (cm)", "species" if "species" in iris else "label"]].copy()
mixed["category"] = pd.Series(["A" if i % 2 else 1 for i in range(len(mixed))], dtype=object)
mixed.loc[0, "category"] = None
mixed.loc[1, "sepal length (cm)"] = np.nan
mt.train_classification(mixed, mixed.columns[1], [mixed.columns[0], "category"], "逻辑回归", .2)

# Boundary: a large dominant cluster and one isolated point.
large = pd.DataFrame({"x": np.r_[np.zeros(2000), [10.0]], "y": np.r_[np.zeros(2000), [10.0]]})
try:
    boundary = mt.train_clustering(large, ["x", "y"], 2)
    print("large-cluster", boundary.metrics.iloc[0].to_dict())
except Exception as exc:
    print("large-cluster-error", type(exc).__name__, str(exc))

print("files", sum(1 for p in out.rglob("*") if p.is_file()))

# Switching a Tk preview used to detach its Figure canvas.
fig = results["线性回归"].figures["真实值-预测值"]
fig.set_canvas(None)
try:
    mt.export_figures(results["线性回归"], out / "detached", ".png")
    print("detached-export OK")
except Exception as exc:
    print("detached-export-error", type(exc).__name__, str(exc))
