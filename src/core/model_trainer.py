"""DataOmni 第二阶段建模业务层。

所有函数都复制输入数据，不修改当前会话；预处理器只在训练集上拟合，
因此可被 Tkinter、脚本或单元测试独立调用。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import os
import tempfile

import joblib

import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, auc, confusion_matrix,
                             f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, recall_score,
                             r2_score, roc_auc_score, roc_curve,
                             silhouette_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.model_selection import train_test_split

from src.core.chart_generator import _font, save_chart
from src.core.file_converter import export_data


def mine_association_rules(*args, **kwargs):
    from src.core.advanced_science import mine_association_rules as calculate
    return calculate(*args, **kwargs)


def detect_isolation_forest(*args, **kwargs):
    from src.core.advanced_science import detect_isolation_forest as calculate
    return calculate(*args, **kwargs)


def hypothesis_test(*args, **kwargs):
    from src.core.advanced_science import hypothesis_test as calculate
    return calculate(*args, **kwargs)


# Stable, discoverable aliases for callers that prefer algorithm-specific names.
def apriori_rules(*args, **kwargs):
    return mine_association_rules(*args, **kwargs)


def isolation_forest(*args, **kwargs):
    return detect_isolation_forest(*args, **kwargs)


def t_test(df, first, second, alpha=.05):
    return hypothesis_test(df, "t检验", first, second, alpha)


def chi_square_test(df, first, second, alpha=.05):
    return hypothesis_test(df, "卡方检验", first, second, alpha)


@dataclass
class ModelResult:
    """一次建模的结果快照，可直接交给导出函数或 GUI。"""

    task: str
    algorithm: str
    metrics: pd.DataFrame
    predictions: pd.DataFrame
    model: Any = None
    figures: dict[str, Figure] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    target_name: str | None = None
    feature_names: list[str] = field(default_factory=list)
    confusion: pd.DataFrame | None = None
    class_labels: list[Any] = field(default_factory=list)
    train_data: pd.DataFrame | None = None
    test_data: pd.DataFrame | None = None
    split_info: dict = field(default_factory=dict)
    explain_X: pd.DataFrame | None = None
    explain_y: Any = None


@dataclass
class ModelComparisonResult(ModelResult):
    """兼容原导出/报告接口；metrics 为一行一个模型的对比表。"""
    models: dict[str, ModelResult] = field(default_factory=dict)


@dataclass
class ClusterProfile:
    """画像快照：原始均值与归一化值同时保留，避免只看相对值误判绝对差异。"""
    means: pd.DataFrame
    normalized: pd.DataFrame
    counts: pd.Series
    ignored_features: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def compute_cluster_profile(result: ModelResult) -> ClusterProfile:
    """从聚类结果的原始特征快照计算均值，绝不把当前会话按索引拼接到旧标签。

    原训练函数继续只接受数值；外部聚类结果含文本/类别时画像独立忽略这些列。
    """
    if result.task != "聚类" or result.algorithm != "K-Means":
        raise ValueError("请先完成 K-Means 聚类，再生成群体画像。")
    data = result.predictions
    if data.empty or not data.columns.is_unique or "聚类标签" not in data:
        raise ValueError("聚类结果为空或缺少有效标签，请重新训练。")
    if data["聚类标签"].isna().any():
        raise ValueError("聚类标签包含缺失值，请重新训练。")
    if len(set(result.feature_names)) != len(result.feature_names):
        raise ValueError("聚类特征名称重复。")
    numeric, ignored = [], []
    for name in result.feature_names:
        column = f"特征：{name}"
        if column not in data:
            raise ValueError(f"聚类结果缺少原始特征「{name}」，请重新训练。")
        if pd.api.types.is_numeric_dtype(data[column]) and not pd.api.types.is_bool_dtype(data[column]):
            numeric.append(name)
        else:
            ignored.append(name)
    if not numeric: raise ValueError("没有可计算均值的数值特征；文本/类别/布尔字段已忽略。")
    values = pd.DataFrame({name: pd.to_numeric(data[f"特征：{name}"], errors="coerce").to_numpy(dtype=float, na_value=np.nan)
                           for name in numeric})
    values.replace([np.inf, -np.inf], np.nan, inplace=True)
    labels = data["聚类标签"].reset_index(drop=True)
    # 以位置对应标签，重复原始索引不会复制/错配样本；groupby 用独立 Series 避免字段名冲突。
    means = values.groupby(labels, sort=True, observed=True).mean()
    counts = labels.value_counts(sort=False).reindex(means.index)
    notes = ["仅使用本次聚类有效样本；按簇先计算原始特征均值，再跨簇逐特征归一化。"]
    if int(values.isna().sum().sum()):
        notes.append(f"均值忽略 {int(values.isna().sum().sum())} 个缺失/非有限特征值，不使用训练时的填充值。")
    unusable = list(means.columns[~np.isfinite(means.to_numpy()).all(axis=0)])
    if unusable:
        means = means.drop(columns=unusable)
        ignored.extend(unusable)
        notes.append("以下字段至少一个簇没有可用均值，已忽略："+"、".join(unusable))
    if ignored: notes.append("已忽略非数值/不可计算字段："+"、".join(ignored))
    if len(means) < 2: raise ValueError("至少需要两个有效簇才能对比群体画像。")
    if not 3 <= len(means.columns) <= 16:
        raise ValueError(f"群体雷达图需要 3–16 个有效数值特征，当前 {len(means.columns)} 个；请重新选择特征。"
                         + ("已忽略："+"、".join(ignored) if ignored else ""))
    low, high = means.min(), means.max()
    span = high-low
    normalized = ((means-low)/span.replace(0, 1)).clip(0, 1)
    constant = list(span.index[span == 0])
    if constant: notes.append("跨簇均值相同的字段归一化记为 0："+"、".join(constant))
    notes.append("0/1 表示本次各簇均值的相对最小/最大，不表示优劣；群体编号只用于展示。")
    return ClusterProfile(means.copy(), normalized, counts, ignored, notes)


def generate_cluster_profile(result: ModelResult, *, palette="tab10", colors=None):
    """独立生成结果及图，调用方在成功后才追加到模型图表，失败保留原结果。"""
    from src.core.chart_generator import generate_cluster_radar
    profile = compute_cluster_profile(result)
    return profile, generate_cluster_radar(profile, palette=palette, colors=colors)


def _validate(frame: pd.DataFrame, features: list[str], target: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("当前数据为空，无法建模。")
    if frame.columns.has_duplicates:
        duplicate = frame.columns[frame.columns.duplicated()].tolist()
        raise ValueError("数据存在重复字段名，请先重命名：" + ", ".join(map(str, duplicate)))
    if any(not isinstance(c, str) for c in frame.columns):
        raise ValueError("字段名必须是文本，请先在数据源中修正字段名。")
    if not isinstance(features, (list, tuple)):
        raise ValueError("特征字段必须是字段名列表。")
    features = list(features)
    if len(set(features)) != len(features):
        raise ValueError("特征字段不能重复选择。")
    if not features:
        raise ValueError("请至少选择一个特征字段。")
    wanted = features + ([target] if target is not None else [])
    missing = [c for c in wanted if c not in frame.columns]
    if missing:
        raise ValueError("字段不存在：" + ", ".join(map(str, missing)))
    if target is not None and target in features:
        raise ValueError("目标字段不能同时作为特征字段。")
    return frame.copy(deep=True), features


def _clean_features(X: pd.DataFrame) -> pd.DataFrame:
    """统一 nullable、无穷值和混合类别，避免 imputer 比较异构对象。"""
    result = X.copy(deep=True)
    for col in result.columns:
        if pd.api.types.is_numeric_dtype(result[col]) and not pd.api.types.is_bool_dtype(result[col]):
            result[col] = pd.to_numeric(result[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        else:
            result[col] = result[col].map(lambda v: np.nan if pd.isna(v) else str(v)).astype(object)
    return result


def _preprocessor(X: pd.DataFrame, scale: bool = True) -> ColumnTransformer:
    numeric = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])]
    categorical = [c for c in X.columns if c not in numeric]
    transformers = []
    if numeric:
        steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median", keep_empty_features=True))]
        if scale:
            steps.append(("scaler", StandardScaler()))
        transformers.append(("num", Pipeline(steps), numeric))
    if categorical:
        transformers.append(("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value="（缺失）", keep_empty_features=True)),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical))
    if not transformers:
        raise ValueError("没有可用的特征字段。")
    return ColumnTransformer(transformers, remainder="drop", verbose_feature_names_out=False)


def _split(X: pd.DataFrame, y: np.ndarray | pd.Series, test_size: float, *, stratify=None, random_state=42):
    try:
        return train_test_split(X, y, test_size=float(test_size), random_state=random_state, stratify=stratify)
    except ValueError as exc:
        raise ValueError("训练集/测试集划分失败：" + str(exc)) from exc


def _figure_context():
    return rc_context({"axes.unicode_minus": False, "font.family": _font()})


def _metric_frame(items: list[tuple[str, Any, str]]) -> pd.DataFrame:
    return pd.DataFrame(items, columns=["指标", "数值", "说明"])


def _check_test_size(test_size: float):
    try:
        value = float(test_size)
    except (TypeError, ValueError) as exc:
        raise ValueError("测试集比例必须是数字。") from exc
    if not 0.05 <= value <= 0.5:
        raise ValueError("测试集比例应在 0.05 到 0.50 之间。")
    return value


def _row_columns(frame: pd.DataFrame, positions: pd.Index) -> dict[str, list[Any]]:
    values = frame.index.to_numpy()[positions.to_numpy(dtype=int)]
    return {"当前数据行号": (positions.to_numpy(dtype=int) + 1).tolist(),
            "原始索引": [str(v) for v in values]}


def _supervised_rows(frame: pd.DataFrame, features: list[str], target: str):
    positions = pd.RangeIndex(len(frame))
    target_raw = frame[target].reset_index(drop=True)
    target_num = pd.to_numeric(target_raw, errors="coerce")
    invalid = target_raw.notna() & target_num.isna()
    if bool(invalid.any()):
        bad = int(invalid.sum())
        raise ValueError(f"目标字段包含 {bad} 个无法转换为数值的非空值，请先清洗。")
    target_values = target_num.to_numpy(dtype="float64", na_value=np.nan)
    valid = target_num.notna() & np.isfinite(target_values)
    X = _clean_features(frame[features].reset_index(drop=True).loc[valid])
    y = target_values[valid.to_numpy()]
    pos = positions[valid.to_numpy()]
    return X, y, pos, int((~valid).sum())


def train_regression(frame: pd.DataFrame, target: str, features: list[str],
                     algorithm: str = "线性回归", test_size: float = 0.2,
                     random_state: int = 42) -> ModelResult:
    """训练线性回归或随机森林回归。"""
    df, features = _validate(frame, features, target)
    test_size = _check_test_size(test_size)
    X, y, positions, dropped = _supervised_rows(df, features, target)
    notes = [f"已剔除目标字段缺失或非有限值 {dropped} 行。"] if dropped else []
    if len(X) < 4:
        raise ValueError("有效样本少于 4 行，无法划分训练集和测试集。")
    n_test = int(np.ceil(len(X) * test_size))
    if n_test < 2 or len(X) - n_test < 2:
        raise ValueError("训练集和测试集都至少需要 2 行。")
    if algorithm in {"随机森林回归", "RandomForestRegressor"}:
        estimator, algo_name = RandomForestRegressor(n_estimators=200, random_state=random_state, n_jobs=1), "随机森林回归"
    elif algorithm in {"线性回归", "LinearRegression"}:
        estimator, algo_name = LinearRegression(), "线性回归"
    else:
        raise ValueError("不支持的回归算法。")
    model = Pipeline([("preprocessor", _preprocessor(X, scale=algo_name == "线性回归")), ("model", estimator)])
    X_train, X_test, y_train, y_test, p_train, p_test = train_test_split(
        X, y, positions, test_size=test_size, random_state=random_state)
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    mse = float(mean_squared_error(y_test, pred))
    r2 = float(r2_score(y_test, pred)) if len(y_test) >= 2 and np.ptp(y_test) else np.nan
    if np.isnan(r2):
        notes.append("测试集真实值为常量，R² 无定义。")
    metrics = _metric_frame([
        ("MAE", float(mean_absolute_error(y_test, pred)), "测试集平均绝对误差"),
        ("MSE", mse, "测试集均方误差"),
        ("RMSE", float(np.sqrt(mse)), "测试集均方根误差"),
        ("R²", r2, "测试集决定系数"),
        ("训练集样本数", len(X_train), "用于拟合模型"),
        ("测试集样本数", len(X_test), "用于评估模型"),
    ])
    pred_frame = pd.DataFrame(_row_columns(df, p_test))
    pred_frame["真实值"] = y_test
    pred_frame["预测值"] = pred
    pred_frame["残差"] = y_test - pred
    with _figure_context():
        f_actual = Figure(figsize=(7, 5), layout="constrained")
        ax = f_actual.add_subplot(111)
        ax.scatter(y_test, pred, alpha=.75, color="#0f62fe")
        lo, hi = float(min(y_test.min(), pred.min())), float(max(y_test.max(), pred.max()))
        ax.plot([lo, hi], [lo, hi], "--", color="#da1e28", label="理想线")
        ax.set(xlabel="真实值", ylabel="预测值", title="真实值-预测值")
        ax.legend()
        f_resid = Figure(figsize=(7, 5), layout="constrained")
        ar = f_resid.add_subplot(111)
        sns.histplot(pred_frame["残差"], bins="auto", kde=True, color="#4589ff", ax=ar)
        ar.set(xlabel="残差（真实值 - 预测值）", ylabel="频数", title="残差分布")
        figures: dict[str, Figure] = {"真实值-预测值": f_actual, "残差分布": f_resid}
        if algo_name == "随机森林回归":
            names = model.named_steps["preprocessor"].get_feature_names_out()
            importance = model.named_steps["model"].feature_importances_
            order = np.argsort(importance)[-15:]
            f_imp = Figure(figsize=(8, 5), layout="constrained")
            ai = f_imp.add_subplot(111)
            ai.barh(np.asarray(names)[order], importance[order], color="#24a148")
            ai.set(xlabel="重要性", title="随机森林特征重要性")
            figures["特征重要性"] = f_imp
    result=ModelResult("回归", algo_name, metrics, pred_frame, model, figures, notes, target, features)
    _attach_split(result,df,p_train,p_test,X_test,y_test,test_size,random_state)
    _coefficient_chart(result)
    return result


def _label_key(value: Any) -> str:
    return f"{type(value).__name__}:{repr(value)}"


def train_classification(frame: pd.DataFrame, target: str, features: list[str],
                         algorithm: str = "逻辑回归", test_size: float = 0.2,
                         random_state: int = 42) -> ModelResult:
    """训练逻辑回归或随机森林分类，并绘制二分类/多分类 ROC。"""
    df, features = _validate(frame, features, target)
    test_size = _check_test_size(test_size)
    raw = df[target].reset_index(drop=True)
    valid = raw.notna().to_numpy()
    X = _clean_features(df[features].reset_index(drop=True).loc[valid])
    pos = pd.RangeIndex(len(df))[valid]
    labels_raw = raw.loc[valid].tolist()
    unique_keys: list[str] = []
    raw_display: list[str] = []
    for value in labels_raw:
        key = _label_key(value)
        if key not in unique_keys:
            unique_keys.append(key)
            raw_display.append(str(value))
    display = list(raw_display)
    duplicate_text = {text for text in display if display.count(text) > 1}
    if duplicate_text:
        display = [f"{text} ({key.split(':', 1)[0]})" if text in duplicate_text else text
                   for text, key in zip(display, unique_keys)]
    mapping = {key: i for i, key in enumerate(unique_keys)}
    y = np.asarray([mapping[_label_key(v)] for v in labels_raw], dtype=int)
    notes = [f"已剔除目标字段缺失 {int((~valid).sum())} 行。"] if int((~valid).sum()) else []
    if len(unique_keys) < 2:
        raise ValueError("分类目标至少需要两个类别。")
    if len(X) < 6:
        raise ValueError("有效样本过少，无法完成分类训练。")
    counts = np.bincount(y, minlength=len(unique_keys))
    n_test = int(np.ceil(len(X) * test_size))
    if n_test < 2 or len(X) - n_test < 2:
        raise ValueError("训练集和测试集都至少需要 2 行。")
    stratify = y if counts.min() >= 2 and n_test >= len(unique_keys) and len(X) - n_test >= len(unique_keys) else None
    if stratify is None:
        notes.append("类别样本数或测试集容量不足，划分时未使用分层抽样；测试集可能未覆盖全部类别。")
    if algorithm in {"随机森林分类", "RandomForestClassifier"}:
        estimator, algo_name = RandomForestClassifier(n_estimators=200, random_state=random_state, n_jobs=1, class_weight="balanced"), "随机森林分类"
    elif algorithm in {"逻辑回归", "LogisticRegression"}:
        estimator, algo_name = LogisticRegression(max_iter=1000, random_state=random_state), "逻辑回归"
    else:
        raise ValueError("不支持的分类算法。")
    model = Pipeline([("preprocessor", _preprocessor(X, scale=True)), ("model", estimator)])
    labels = np.arange(len(unique_keys))
    X_train, X_test, y_train, y_test, p_train, p_test = train_test_split(
        X, y, pos, test_size=test_size, random_state=random_state, stratify=stratify)
    train_classes = set(np.unique(y_train).tolist())
    missing_train = sorted(set(labels.tolist()) - train_classes)
    if len(train_classes) < 2 or missing_train:
        raise ValueError("训练集未覆盖全部类别，无法训练分类模型；请增加样本或调整测试集比例。")
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    cm = confusion_matrix(y_test, pred, labels=labels)
    metrics_items = [
        ("准确率", float(accuracy_score(y_test, pred)), "测试集准确率"),
        ("精确率", float(precision_score(y_test, pred, labels=labels, average="weighted", zero_division=0)), "weighted 平均"),
        ("召回率", float(recall_score(y_test, pred, labels=labels, average="weighted", zero_division=0)), "weighted 平均"),
        ("F1", float(f1_score(y_test, pred, labels=labels, average="weighted", zero_division=0)), "weighted 平均"),
        ("训练集样本数", len(X_train), "用于拟合模型"),
        ("测试集样本数", len(X_test), "用于评估模型"),
    ]
    pred_frame = pd.DataFrame(_row_columns(df, p_test))
    pred_frame["真实标签"] = [display[i] for i in y_test]
    pred_frame["预测标签"] = [display[i] if i < len(display) else str(i) for i in pred]
    pred_frame["真实编码"] = y_test
    pred_frame["预测编码"] = pred
    f_cm = Figure(figsize=(7, 5), layout="constrained")
    f_roc = Figure(figsize=(7, 5), layout="constrained")
    with _figure_context():
        ac = f_cm.add_subplot(111)
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ac,
                    xticklabels=display, yticklabels=display)
        ac.set(xlabel="预测标签", ylabel="真实标签", title="混淆矩阵")
        ar = f_roc.add_subplot(111)
        proba = model.predict_proba(X_test)
        model_classes = np.asarray(model.named_steps["model"].classes_, dtype=int)
        plotted = 0
        if len(unique_keys) == 2:
            positive = 1 if 1 in model_classes else None
            if positive is not None and len(np.unique(y_test)) == 2:
                col = int(np.where(model_classes == positive)[0][0])
                fpr, tpr, _ = roc_curve(y_test, proba[:, col], pos_label=positive)
                roc_auc = float(auc(fpr, tpr))
                ar.plot(fpr, tpr, label=f"AUC={roc_auc:.3f}")
                metrics_items.append(("ROC AUC", roc_auc, f"二分类测试集 AUC；正类={display[positive]}（编码 {positive}）"))
                plotted = 1
            else:
                notes.append("测试集只有一个类别，二分类 ROC/AUC 无定义。")
        else:
            aucs = []
            for class_id, name in enumerate(display):
                if class_id not in model_classes:
                    continue
                binary = (y_test == class_id).astype(int)
                if binary.min() == binary.max():
                    continue
                col = int(np.where(model_classes == class_id)[0][0])
                fpr, tpr, _ = roc_curve(binary, proba[:, col])
                value = float(auc(fpr, tpr))
                aucs.append(value)
                ar.plot(fpr, tpr, label=f"{name} AUC={value:.3f}")
                plotted += 1
            if aucs:
                metrics_items.append(("ROC AUC（宏平均）", float(np.mean(aucs)), "测试集中有正负样本的类别宏平均"))
            else:
                notes.append("测试集未覆盖足够类别，ROC/AUC 无法绘制。")
        ar.plot([0, 1], [0, 1], "--", color="#8d8d8d")
        ar.set(xlabel="假阳性率", ylabel="真阳性率", title="ROC 曲线（OvR）")
        if plotted:
            ar.legend(loc="lower right")
    metrics = _metric_frame(metrics_items)
    confusion_frame = pd.DataFrame(cm, index=display, columns=display)
    result=ModelResult("分类", algo_name, metrics, pred_frame, model,
                       {"混淆矩阵": f_cm, "ROC曲线": f_roc}, notes, target, features, confusion_frame,
                       [next(v for v in labels_raw if _label_key(v) == key) for key in unique_keys])
    _attach_split(result,df,p_train,p_test,X_test,y_test,test_size,random_state)
    _coefficient_chart(result)
    return result


def _attach_split(result,frame,train_positions,test_positions,X_test,y_test,ratio,seed):
    result.train_data=frame.iloc[np.asarray(train_positions,dtype=int)].copy(deep=True)
    result.test_data=frame.iloc[np.asarray(test_positions,dtype=int)].copy(deep=True)
    result.split_info=dict(test_size=ratio,random_seed=seed,train_positions=list(map(int,train_positions)),test_positions=list(map(int,test_positions)))
    result.explain_X=X_test.copy(deep=True);result.explain_y=np.asarray(y_test).copy()


def _coefficient_chart(result):
    estimator=result.model.named_steps['model']
    if not hasattr(estimator,'coef_'):return
    names=result.model.named_steps['preprocessor'].get_feature_names_out()
    values=np.atleast_2d(estimator.coef_);top=np.argsort(np.max(np.abs(values),axis=0))[-20:]
    with _figure_context():
        fig=Figure(figsize=(8,5),layout='constrained');ax=fig.add_subplot(111)
        for i,vector in enumerate(values):
            positions=np.arange(len(top))+(i-(len(values)-1)/2)*.8/len(values)
            ax.barh(positions,vector[top],height=.8/len(values),label=(str(result.class_labels[i]) if len(values)>1 else '系数'))
        ax.set_yticks(np.arange(len(top)),np.asarray(names)[top]);ax.axvline(0,color='gray',lw=.8)
        ax.set(xlabel='预处理后的系数（非因果效应）',title=result.algorithm+' · 线性系数')
        ax.legend();fig.supxlabel('系数对应已标准化数值/独热编码特征；仅展示绝对值较大的前 20 项。',fontsize=8)
    result.figures['线性模型系数']=fig


def explain_model(result,features=None,*,permutation=True,seed=42):
    """Post-fit explanation on held-out data; no refitting or UI objects."""
    if result is None or isinstance(result,ModelComparisonResult) or result.task not in ('分类','回归') or result.explain_X is None:
        raise ValueError('请先完成单模型回归或分类训练，再生成解释图。')
    X=result.explain_X; y=result.explain_y
    if len(X)>1000:
        positions=np.random.RandomState(seed).choice(len(X),1000,replace=False);X=X.iloc[positions];y=np.asarray(y)[positions]
    figures={}
    try:
        with _figure_context():
            if permutation:
                from sklearn.inspection import permutation_importance
                scoring='accuracy' if result.task=='分类' else 'neg_root_mean_squared_error'
                importance=permutation_importance(result.model,X,y,scoring=scoring,n_repeats=5,random_state=seed,n_jobs=1)
                order=np.argsort(importance.importances_mean)[-20:]
                fig=Figure(figsize=(8,5),layout='constrained');ax=fig.add_subplot(111)
                ax.barh(np.array(result.feature_names)[order],importance.importances_mean[order],xerr=importance.importances_std[order],color='#4589ff')
                ax.axvline(0,color='gray',lw=.8);ax.set(xlabel='打乱特征后的评分下降（越高越重要）',title='测试集置换重要性')
                fig.supxlabel(f'留出集最多 1000 行 · 5 次重复 · 种子 {seed} · 非因果解释',fontsize=8);figures['置换重要性']=fig
            if features:
                if len(features)>2 or any(c not in result.feature_names for c in features):raise ValueError('PDP 请选择模型使用的 1–2 个数值特征。')
                from sklearn.inspection import PartialDependenceDisplay
                for c in features:
                    if not pd.api.types.is_numeric_dtype(X[c]) or X[c].nunique()<2:raise ValueError(f'PDP 字段「{c}」需是有变化的数值列。请换一个特征。')
                X=X.copy(deep=True)
                for c in features:X[c]=X[c].astype(float)
                fig=Figure(figsize=(8,4.8),layout='constrained');axes=fig.subplots(1,len(features),squeeze=False)[0]
                target=0 if result.task=='分类' and len(result.class_labels)>2 else None
                PartialDependenceDisplay.from_estimator(result.model,X,features,method='brute',grid_resolution=25,ax=axes,target=target)
                fig.suptitle('部分依赖 PDP'+(f' · 类别 {result.class_labels[0]}' if target is not None else ''))
                fig.supxlabel('各面板独立考察一个特征；其他特征按留出样本平均，不表示因果关系。',fontsize=8);figures['部分依赖 PDP']=fig
        return figures
    except Exception:
        for fig in figures.values():fig.clear()
        raise


def train_clustering(frame: pd.DataFrame, features: list[str], k: int = 3,
                     random_state: int = 42, max_k: int = 10, *, cancelled=lambda:False, progress=lambda *a:None) -> ModelResult:
    """数值字段 K-Means 聚类，缺失值在全数据上以中位数补齐。"""
    df, features = _validate(frame, features)
    try:
        if isinstance(k, (bool, np.bool_)) or (isinstance(k, (float, np.floating)) and not float(k).is_integer()):
            raise ValueError
        if isinstance(max_k, (bool, np.bool_)) or (isinstance(max_k, (float, np.floating)) and not float(max_k).is_integer()):
            raise ValueError
        k = int(k)
        max_k = int(max_k)
    except (TypeError, ValueError) as exc:
        raise ValueError("K 值必须是整数。") from exc
    if k < 2:
        raise ValueError("K 值至少为 2。")
    if max_k < k:
        max_k = k
    X_raw = df[features].reset_index(drop=True).copy()
    for c in features:
        if not pd.api.types.is_numeric_dtype(X_raw[c]) or pd.api.types.is_bool_dtype(X_raw[c]):
            raise ValueError(f"聚类字段「{c}」必须是数值字段。")
    X_raw = X_raw.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    all_missing = X_raw.isna().all(axis=1).to_numpy()
    dropped = int(all_missing.sum())
    positions = pd.Index(np.flatnonzero(~all_missing), dtype="int64")
    if dropped:
        X_raw = X_raw.loc[~all_missing].reset_index(drop=True)
    if len(X_raw) <= k:
        raise ValueError("有效样本数必须大于 K。")
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(imputer.fit_transform(X_raw))
    unique_points = np.unique(np.round(scaled, 12), axis=0).shape[0]
    if unique_points < k:
        raise ValueError("不同的有效数据点少于 K，无法形成稳定簇。")
    km = KMeans(n_clusters=k, random_state=random_state, n_init=10)
    labels = km.fit_predict(scaled)
    model = Pipeline([("imputer", imputer), ("scaler", scaler), ("model", km)])
    notes = [f"已忽略全部字段缺失或非有限值的 {dropped} 行。"] if dropped else []
    if len(set(labels)) > 1 and len(X_raw) > len(set(labels)):
        sample_size = min(2000, len(X_raw))
        # 大数据随机抽样可能漏掉极小簇；评估不可计算不应撤销已经成功的聚类。
        try:
            score_value: Any = float(silhouette_score(scaled, labels, sample_size=sample_size, random_state=random_state))
            score_note = f"轮廓系数，越接近 1 聚类分离越明显；评估样本数 {sample_size}"
        except ValueError:
            score_value, score_note = "不可计算", "评估抽样未覆盖足够簇或有效样本"
            notes.append("轮廓系数抽样未覆盖足够簇或有效样本；聚类标签仍有效。")
        if sample_size < len(X_raw):
            notes.append(f"轮廓系数使用固定种子随机抽样，最多 {sample_size} 行；非全量评估。")
    else:
        score_value, score_note = "不可计算", "簇数或样本不足，轮廓系数无定义"
    metrics = _metric_frame([("轮廓系数", score_value, score_note), ("聚类数 K", k, "用户设置"),
                             ("有效样本数", len(X_raw), "参与聚类"), ("忽略行数", dropped, "全部特征缺失/非有限")])
    out = pd.DataFrame(_row_columns(df, positions))
    out["聚类标签"] = labels
    for c in features:
        out[f"特征：{c}"] = df.iloc[positions.to_numpy(), df.columns.get_loc(c)].to_numpy()
    counts = pd.Series(labels).value_counts().sort_index()
    metrics = pd.concat([metrics, _metric_frame([(f"簇 {i} 样本数", int(counts.get(i, 0)), "该簇样本数") for i in range(k)])], ignore_index=True)
    if len(features) == 1:
        coords = np.column_stack([scaled[:, 0], np.zeros(len(scaled))])
        xlabel, ylabel = features[0] + "（标准化）", "（单字段展示）"
    elif len(features) == 2:
        coords, xlabel, ylabel = scaled[:, :2], features[0] + "（标准化）", features[1] + "（标准化）"
    else:
        coords, xlabel, ylabel = PCA(n_components=2, random_state=random_state).fit_transform(scaled), "PCA 1", "PCA 2"
    with _figure_context():
        fs = Figure(figsize=(7, 5), layout="constrained")
        ax = fs.add_subplot(111)
        points = ax.scatter(coords[:, 0], coords[:, 1], c=labels, cmap="tab10", s=35, alpha=.8)
        handles, _ = points.legend_elements(num=list(range(k)))
        ax.legend(handles, [f"簇 {i}" for i in range(k)], title="聚类标签")
        ax.set(xlabel=xlabel, ylabel=ylabel, title="K-Means 聚类结果")
        fe = Figure(figsize=(7, 5), layout="constrained")
        ae = fe.add_subplot(111)
        upper = min(max_k, len(X_raw) - 1, unique_points)
        ks = list(range(1, max(1, upper) + 1))
        evaluation = _scan_kmeans(scaled, upper, random_state, cancelled, progress)
        inertias = evaluation.inertia.to_list()
        ae.plot(ks, inertias, marker="o", color="#0f62fe")
        ae.axvline(k, color="#da1e28", linestyle="--", label=f"当前 K={k}")
        ae.set(xlabel="K", ylabel="簇内平方和", title="肘部法则")
        ae.legend()
        from src.core.multifeature_charts import plot_kmeans_evaluation
        fd = plot_kmeans_evaluation(evaluation, current_k=k)
        fscore = Figure(figsize=(7, 5), layout="constrained")
        score_axis = fscore.add_subplot(111)
        score_axis.plot(evaluation.k, evaluation.silhouette, marker="s", linestyle="--", color="#8664b5")
        score_axis.set(xlabel="聚类数 k", ylabel="轮廓系数", title="轮廓系数随 k 变化")
        score_axis.set_xticks(evaluation.k); score_axis.grid(alpha=.18)
    result = ModelResult("聚类", "K-Means", metrics, out, model,
                         {"聚类结果": fs, "肘部法则": fe, "轮廓系数": fscore, "肘部法则 + 轮廓系数": fd},
                         notes, None, features)
    result.kmeans_evaluation = evaluation
    return result


def _scan_kmeans(scaled, upper, random_state, cancelled=lambda: False, progress=lambda *a: None):
    rows = []
    for candidate in range(1, upper + 1):
        if cancelled(): raise ValueError("K-Means 评估已取消，旧结果保留。")
        progress(candidate-1, upper, f"评估 k={candidate}")
        estimator = KMeans(n_clusters=candidate, random_state=random_state, n_init=10).fit(scaled)
        score = np.nan
        if 1 < len(set(estimator.labels_)) < len(scaled):
            try:
                score = float(silhouette_score(scaled, estimator.labels_, sample_size=min(2000,len(scaled)), random_state=random_state))
            except ValueError:
                pass
        rows.append((candidate,float(estimator.inertia_),score))
    if cancelled(): raise ValueError("K-Means 评估已取消，旧结果保留。")
    progress(upper, upper, "评估完成")
    return pd.DataFrame(rows,columns=["k","inertia","silhouette"])


def evaluate_kmeans(frame, features, *, max_k=10, random_state=42, cancelled=lambda:False, progress=lambda *a:None):
    """Independent evaluation for chart/batch use; preserves original training interface."""
    df, selected = _validate(frame, list(features or []))
    if isinstance(max_k,bool) or not isinstance(max_k,(int,np.integer)) or not 2 <= max_k <= 30:
        raise ValueError("评估最大 k 应为 2–30 的整数。")
    for c in selected:
        if not pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c]):
            raise ValueError(f"聚类字段「{c}」必须是数值字段。")
    values = df[selected].astype(float).replace([np.inf,-np.inf],np.nan).dropna(how="all")
    if len(values)<3: raise ValueError("K-Means 评估至少需要 3 行有效数值样本。")
    scaled = StandardScaler().fit_transform(SimpleImputer(strategy="median",keep_empty_features=True).fit_transform(values))
    unique = np.unique(np.round(scaled,12),axis=0).shape[0]
    upper = min(max_k,len(values)-1,unique)
    if upper<2: raise ValueError("不同的有效数据点少于 2，无法评估聚类。")
    return _scan_kmeans(scaled, upper, random_state, cancelled, progress)



def train_models(frame: pd.DataFrame, target: str, features: list[str], algorithms: list[str],
                 task: str = "回归", test_size: float = .2, random_state: int = 42) -> ModelComparisonResult:
    """复用单模型训练，以同样本/同划分对比；失败时不交付不完整的比较结论。

    指标是固定留出集的结果，不意味着交叉验证或泛化最优；预处理仍各自只拟合训练集。
    """
    allowed = {"回归": ["线性回归", "随机森林回归"], "分类": ["逻辑回归", "随机森林分类"]}
    if task not in allowed:
        raise ValueError("多模型对比支持回归与分类；聚类请使用单模型训练。")
    if (not isinstance(algorithms, (list, tuple)) or len(algorithms) < 2
            or any(not isinstance(a, str) for a in algorithms)):
        raise ValueError("请至少勾选两个适配的算法。")
    if len(set(algorithms)) != len(algorithms):
        raise ValueError("对比算法不能重复。")
    if any(a not in allowed[task] for a in algorithms):
        raise ValueError(f"所选算法与{task}任务不适配。")
    snapshot, features = _validate(frame, features, target)
    ratio = _check_test_size(test_size)
    train = train_regression if task == "回归" else train_classification
    models, rows, predictions = {}, [], []
    figure = None
    try:
        first_positions = None
        for name in algorithms:
            result = train(snapshot, target, features, name, ratio, random_state)
            models[name] = result
            positions = result.predictions["当前数据行号"].to_numpy()
            if first_positions is not None and not np.array_equal(first_positions, positions):
                raise RuntimeError("模型测试集不一致，停止比较，请重新训练。")
            first_positions = positions
            row = {"模型": result.algorithm}
            row.update({metric["指标"]: metric["数值"] for _, metric in result.metrics.iterrows()})
            rows.append(row)
            prediction = result.predictions.copy(deep=True)
            prediction.insert(0, "模型", name)
            predictions.append(prediction)
        metrics = pd.DataFrame(rows)
        keys = ["R²", "RMSE"] if task == "回归" else ["准确率", "F1"]
        figures = {}
        with _figure_context():
            for index, key in enumerate(keys):
                figure = Figure(figsize=(8, 4.6), layout="constrained")
                axis = figure.add_subplot(111)
                values = pd.to_numeric(metrics[key], errors="coerce").to_numpy(dtype=float)
                finite = np.isfinite(values)
                bars = axis.bar(np.arange(len(metrics)), np.where(finite, values, 0),
                                width=.55, color=["#0f62fe", "#24a148"][:len(metrics)])
                axis.set_xticks(np.arange(len(metrics)), metrics["模型"])
                axis.set_title(f"多模型 {key} 对比"+("（越低越好）" if key == "RMSE" else "（越高越好）"), loc="left", pad=12)
                axis.axhline(0, color="#8d8d8d", linewidth=.7)
                axis.grid(axis="y", alpha=.2)
                axis.bar_label(bars, labels=[f"{v:.4g}" if ok else "无定义" for v, ok in zip(values, finite)], padding=4)
                if key in {"准确率", "F1"}: axis.set_ylim(0, 1.15)
                else: axis.margins(y=.2)
                figure.supxlabel(f"同一测试集 · 比例 {ratio:.0%} · 随机种子 {random_state}", fontsize=8)
                figures["多模型指标对比" if index == 0 else f"{key}指标对比"] = figure
        notes = [f"{len(models)} 个模型使用相同测试样本；测试集比例 {ratio:.0%}，随机种子 {random_state}。",
                 "分类精确率/召回率/F1 为 weighted 平均；指标仅代表本次留出集，不能作为泛化最优的结论。"
                 if task == "分类" else "R² 越高越好，MAE/MSE/RMSE 越低越好；不同行量纲不混用。"]
        for name, model in models.items():
            notes.extend(f"{name}：{note}" for note in model.notes)
        return ModelComparisonResult(task=task, algorithm="多模型对比", metrics=metrics,
                                     predictions=pd.concat(predictions, ignore_index=True), figures=figures,
                                     notes=notes, target_name=target, feature_names=features, models=models)
    except Exception:
        for model in models.values():
            for chart in model.figures.values(): chart.clear()
        for chart in locals().get("figures", {}).values(): chart.clear()
        if figure is not None: figure.clear()
        raise


MODEL_FILE_ERROR = "模型文件无法解析，请确保是由 DataOmni 导出的有效模型"


def _validate_saved_model(bundle):
    """校验本地文件的协议和已拟合结构；joblib 文件只应来自可信来源。"""
    from sklearn.utils.validation import check_is_fitted
    if not isinstance(bundle, dict) or bundle.get("format") != "DataOmni-model" or bundle.get("format_version") != 1:
        raise ValueError(MODEL_FILE_ERROR)
    features = bundle.get("features")
    model = bundle.get("model")
    if (not isinstance(features, list) or not features or any(not isinstance(c, str) for c in features)
            or len(set(features)) != len(features) or not isinstance(model, Pipeline)
            or bundle.get("task") not in {"回归", "分类"}):
        raise ValueError(MODEL_FILE_ERROR)
    try:
        check_is_fitted(model)
        processor = model.named_steps["preprocessor"]
        if list(processor.feature_names_in_) != features:
            raise ValueError("特征顺序不一致")
        numeric = list(processor.transformers_[0][2]) if processor.transformers_[0][0] == "num" else []
        if bundle.get("numeric_features") != numeric:
            raise ValueError("字段类型不一致")
        if bundle["task"] == "分类":
            labels = bundle.get("class_labels")
            classes = model.named_steps["model"].classes_
            if not isinstance(labels, list) or not labels or list(classes) != list(range(len(labels))):
                raise ValueError("分类标签映射不完整")
    except Exception as exc:
        raise ValueError(MODEL_FILE_ERROR) from exc
    return bundle


def save_model(result: ModelResult, filepath: str | Path) -> Path:
    """原子保存完整预处理 Pipeline，不序列化图表、Tk 控件或训练数据。"""
    from src.version import __version__
    if isinstance(result, ModelComparisonResult) or result.task not in {"回归", "分类"} or result.model is None:
        raise ValueError("请先完成单模型回归或分类训练，再保存模型。")
    processor = result.model.named_steps.get("preprocessor")
    if processor is None:
        raise ValueError("模型缺少已拟合的预处理管线，请重新训练。")
    numeric = next((list(cols) for name, _, cols in processor.transformers_ if name == "num"), [])
    bundle = {"format": "DataOmni-model", "format_version": 1, "app_version": __version__,
              "task": result.task, "algorithm": result.algorithm, "target": result.target_name,
              "features": list(result.feature_names), "numeric_features": numeric,
              "class_labels": list(result.class_labels), "model": result.model}
    _validate_saved_model(bundle)
    path = Path(filepath)
    if path.suffix.lower() != ".pkl":
        raise ValueError("模型文件请使用 .pkl 扩展名。")
    # 临时文件放在目标目录，保存失败时保留原有模型文件。
    handle, name = tempfile.mkstemp(prefix=".dataomni-model-", suffix=".tmp", dir=path.parent)
    os.close(handle)
    try:
        joblib.dump(bundle, name, compress=3)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return path


def load_model(filepath: str | Path) -> dict:
    """读取用户信任的 DataOmni 模型；不重新训练，不需要原训练数据。"""
    try:
        return _validate_saved_model(joblib.load(filepath))
    except Exception as exc:
        raise ValueError(MODEL_FILE_ERROR) from exc


def predict_new_data(bundle: dict, frame: pd.DataFrame) -> pd.DataFrame:
    """按保存的字段顺序预测，返回副本；分类解码回原始标签。"""
    bundle = _validate_saved_model(bundle)
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("预测数据为空，请选择包含数据行的 CSV/Excel 文件。")
    if not frame.columns.is_unique:
        raise ValueError("预测数据的字段名重复，请先调整列名。")
    missing = [c for c in bundle["features"] if c not in frame]
    if missing:
        raise ValueError("预测数据缺少模型所需特征列：" + "、".join(missing)+'。模型需要：'+'、'.join(bundle['features'])+'；请检查表头或重新选择特征。')
    if "Prediction" in frame:
        raise ValueError("新数据已存在 Prediction 列，请先重命名该列，避免覆盖原数据。")
    X = frame.loc[:, bundle["features"]].copy(deep=True)
    for col in bundle["numeric_features"]:
        values = pd.to_numeric(X[col], errors="coerce")
        if pd.api.types.is_bool_dtype(X[col]) or (X[col].notna() & values.isna()).any():
            raise ValueError(f"特征列「{col}」需要数值，包含无法转换的值；请先清洗或更换数据。")
        X[col] = values.astype(float)
    for col in (c for c in bundle["features"] if c not in bundle["numeric_features"]):
        # 新 CSV 可能把训练时的数字类别读成数值；仍按训练类型进行字符串编码。
        X[col] = X[col].map(lambda v: np.nan if pd.isna(v) else str(v)).astype(object)
    X = _clean_features(X)
    try:
        predictions = bundle["model"].predict(X)
        if bundle["task"] == "分类":
            predictions = [bundle["class_labels"][int(i)] for i in predictions]
    except Exception as exc:
        raise ValueError("预测失败，数据类型与模型不兼容，请检查特征字段：" + str(exc)) from exc
    output = frame.copy(deep=True)
    # 用位置写入，重复索引或额外字段都不改变原始数据行序。
    output["Prediction"] = list(predictions)
    return output


def export_metrics(result: ModelResult, path: str | Path) -> Path:
    """导出指标和口径说明；分类结果另外附加混淆矩阵单元格。"""
    metrics = result.metrics.copy()
    metrics.insert(0, "任务", result.task)
    metrics.insert(1, "算法", result.algorithm)
    metrics["目标字段"] = result.target_name or "（无，聚类）"
    metrics["特征字段"] = ", ".join(result.feature_names)
    if result.notes:
        metrics["备注"] = "；".join(result.notes)
    if result.confusion is not None:
        rows = []
        for actual, row in result.confusion.iterrows():
            for predicted, value in row.items():
                rows.append({"任务": result.task, "算法": result.algorithm, "指标": "混淆矩阵", "数值": int(value),
                             "说明": f"真实={actual}；预测={predicted}", "目标字段": result.target_name or "", "特征字段": ", ".join(result.feature_names), "备注": ""})
        metrics = pd.concat([metrics, pd.DataFrame(rows)], ignore_index=True)
    return export_data(metrics, path)


def export_predictions(result: ModelResult, path: str | Path) -> Path:
    output = result.predictions.copy()
    output.insert(0, "任务", result.task)
    output.insert(1, "算法", result.algorithm)
    return export_data(output, path)


def export_figures(result: ModelResult, directory: str | Path, extension: str = ".png") -> list[Path]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    ext = extension if str(extension).startswith(".") else "." + str(extension)
    if ext.lower() not in {".png", ".jpg", ".jpeg", ".svg"}:
        raise ValueError("图表格式仅支持 PNG、JPG 或 SVG。")
    paths = []
    for name, figure in result.figures.items():
        path = directory / f"{name}{ext}"
        # GUI 解除预览绑定后仍允许独立导出无画布的 Figure。
        if figure.canvas is None:
            FigureCanvasAgg(figure)
        save_chart(figure, path)
        paths.append(path)
    return paths
