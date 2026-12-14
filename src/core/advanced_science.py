"""高级数据科学纯函数，按需导入 Apriori；与 Tk 和数据会话完全分离。"""
from dataclasses import dataclass
import warnings
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype, is_complex_dtype
from matplotlib.figure import Figure
from matplotlib import rc_context
from scipy import stats
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.decomposition import PCA


def _frame(df):
    if not isinstance(df, pd.DataFrame) or df.empty or not df.columns.is_unique:
        raise ValueError("请先导入非空且字段名唯一的数据。")


def _numeric(df, column):
    if column not in df or not is_numeric_dtype(df[column]) or is_bool_dtype(df[column]) or is_complex_dtype(df[column]):
        raise ValueError(f"字段「{column}」必须是实数数值列。")
    values = df[column].to_numpy(dtype=float, na_value=np.nan)
    if np.isinf(values).any(): raise ValueError(f"字段「{column}」包含无穷值，请先清洗。")
    return values


def mine_association_rules(df, item_columns, min_support=.2, min_confidence=.5,
                           transaction_column=None, max_len=3):
    """长表按交易编号聚合商品；宽表每行一笔交易，token 包含字段身份。"""
    _frame(df)
    cols = list(item_columns)
    if not cols or len(set(cols)) != len(cols) or any(c not in df for c in cols):
        raise ValueError("请至少选择一个有效且不重复的商品/分类字段。")
    if transaction_column is not None and (transaction_column not in df or transaction_column in cols):
        raise ValueError("交易编号须存在，且不能同时作为商品字段。")
    if any(is_numeric_dtype(df[c]) and not is_bool_dtype(df[c]) for c in cols):
        raise ValueError("关联规则需要分类商品字段；数值字段请先分箱。")
    if (isinstance(min_support, bool) or isinstance(min_confidence, bool)
            or not 0 < float(min_support) <= 1 or not 0 < float(min_confidence) <= 1):
        raise ValueError("最小支持度和置信度须在 (0, 1] 范围。")
    if type(max_len) is not int or not 2 <= max_len <= 5: raise ValueError("最大项集长度须为 2–5。")
    try:
        from mlxtend.frequent_patterns import apriori, association_rules
    except ImportError as exc: raise ValueError("缺少 mlxtend，请安装后重试。") from exc
    # 整数 token 避免字段名或值含 '='/'、' 时发生碰撞；显示用 JSON 字符串保留身份。
    import json
    mapping, labels = {}, {}
    def token(column, value):
        key = (column, type(value).__name__, str(value))
        if key not in mapping:
            number = len(mapping); mapping[key] = number
            labels[number] = json.dumps([str(column), str(value)], ensure_ascii=False)
        return mapping[key]
    transactions = {}
    for position, row in enumerate(df[cols].itertuples(index=False, name=None)):
        if transaction_column is None: key = position
        else:
            key = df[transaction_column].iloc[position]
            if pd.isna(key): raise ValueError("交易编号存在缺失，请先清洗，避免合并未知交易。")
        basket = transactions.setdefault(key, set())
        for column, value in zip(cols, row):
            if isinstance(value, (list, tuple, set, dict)):
                raise ValueError("商品单元格含列表，请先用多值字段拆分并保留交易编号。")
            if pd.isna(value) or isinstance(value, str) and not value.strip(): continue
            basket.add(token(column, value))
    if not mapping: raise ValueError("所选字段没有有效商品。")
    if len(transactions) < 2: raise ValueError("至少需要 2 笔交易。")
    if len(mapping) > 150: raise ValueError("商品种类超过 150，请先筛选字段/商品，避免 Apriori 组合爆炸。")
    if len(transactions) * len(mapping) > 5_000_000:
        raise ValueError("交易矩阵过大，请先抽样或筛选后挖掘。")
    basket = np.zeros((len(transactions), len(mapping)), dtype=bool)
    for i, values in enumerate(transactions.values()):
        if values: basket[i, list(values)] = True
    frequent = apriori(pd.DataFrame(basket), min_support=float(min_support), use_colnames=True,
                       max_len=max_len, low_memory=True)
    columns = ['前件','后件','支持度','置信度','提升度']
    table = pd.DataFrame(columns=columns)
    if not frequent.empty and frequent['itemsets'].map(len).max() >= 2:
        rules = association_rules(frequent, metric='confidence', min_threshold=float(min_confidence))
        def display(items): return '、'.join(labels[i] for i in sorted(items))
        table = pd.DataFrame({'前件': rules['antecedents'].map(display), '后件': rules['consequents'].map(display),
                              '支持度':rules['support'], '置信度':rules['confidence'], '提升度':rules['lift']})
        table = table.sort_values(['提升度','置信度','支持度','前件','后件'], ascending=[False,False,False,True,True], kind='stable').reset_index(drop=True)
    table.attrs['transactions'] = len(transactions)
    table.attrs['empty_transactions'] = sum(not v for v in transactions.values())
    table.attrs['max_len'] = max_len
    return table


@dataclass
class AnomalyResult:
    data: pd.DataFrame
    figure: Figure
    anomaly_ratio: float
    coordinates: np.ndarray
    notes: str


def detect_isolation_forest(df, feature_columns, contamination=.1, random_state=42):
    _frame(df)
    columns=list(feature_columns)
    if not columns or len(set(columns))!=len(columns): raise ValueError("请勾选至少一个不重复的数值特征。")
    if 'Is_Anomaly' in df: raise ValueError("已存在 Is_Anomaly，请先重命名，避免覆盖。")
    if len(df)<3: raise ValueError("孤立森林至少需要 3 行样本。")
    if isinstance(contamination,bool) or not 0 < float(contamination) <= .5:
        raise ValueError("预期异常比例须在 (0, 0.5] 范围。")
    values=np.column_stack([_numeric(df,c) for c in columns])
    if np.isnan(values).all(axis=0).any(): raise ValueError("所选特征含全空列，请先清洗。")
    values=SimpleImputer(strategy='median').fit_transform(values)
    scaled=StandardScaler().fit_transform(values)
    if not np.any(np.ptp(scaled,axis=0)>0): raise ValueError("所有特征均为常数，无法检测异常。")
    model=IsolationForest(n_estimators=100, contamination=float(contamination),random_state=random_state,n_jobs=1)
    labels=(model.fit_predict(scaled)==-1).astype(int)
    if len(columns)>2:
        pca=PCA(n_components=2);coordinates=pca.fit_transform(scaled)
        axes=[f'PC{i+1} ({pca.explained_variance_ratio_[i]:.1%})' for i in range(2)]
    elif len(columns)==2: coordinates=values;axes=list(map(str,columns))
    else: coordinates=np.column_stack([np.arange(1,len(df)+1),values[:,0]]);axes=['行号',str(columns[0])]
    result=df.copy(deep=True);result['Is_Anomaly']=labels
    from src.core.chart_generator import _font
    with rc_context({'font.family':_font(),'axes.unicode_minus':False}):
        figure=Figure(figsize=(9,5),layout='constrained');axis=figure.add_subplot(111)
        # 图像显示最多 10000 个点，模型始终计算完整数据；分层抽样保留正常/异常展示。
        for flag,color,name in [(0,'#0f62fe','正常'),(1,'#da1e28','异常')]:
            positions=np.flatnonzero(labels==flag)
            if len(positions)>5000: positions=positions[np.linspace(0,len(positions)-1,5000,dtype=int)]
            axis.scatter(coordinates[positions,0],coordinates[positions,1],c=color,s=24 if flag==0 else 42,alpha=.65 if flag==0 else .9,label=f'{name} ({int((labels==flag).sum())})',zorder=2+flag)
        axis.set(xlabel=axes[0],ylabel=axes[1],title=f'孤立森林异常检测 · 异常 {labels.mean():.1%}')
        axis.legend();axis.grid(alpha=.15)
    notes='缺失值仅在模型副本用中位数填充；检测使用全量数据，图按类别各最多显示 5000 点。异常标签是模型判断，需人工复核。'
    figure.dataomni_advanced=True
    figure.dataomni_report_title='孤立森林异常检测'
    return AnomalyResult(result,figure,float(labels.mean()),coordinates,notes)


def hypothesis_test(df, method, first, second, alpha=.05):
    """Welch 独立样本 t / Pearson 卡方；缺失成对略过，报告假设及限制。"""
    _frame(df)
    if first not in df or second not in df or first==second: raise ValueError("请选择两个不同的有效字段。")
    if isinstance(alpha,bool) or not 0 < float(alpha) < 1: raise ValueError("显著性水平须在 (0,1) 范围。")
    if method=='t检验':
        _numeric(df,first)
        if is_numeric_dtype(df[second]) and not is_bool_dtype(df[second]):
            # Also accept two independent numeric sample columns as a compact
            # form when no grouping column is available.
            clean=df[[first,second]].dropna()
            arrays=[clean[first].to_numpy(dtype=float), clean[second].to_numpy(dtype=float)]
            groups=[first, second]
        else:
            clean=df[[first,second]].dropna()
            groups=list(pd.unique(clean[second]))
            if len(groups)!=2: raise ValueError("独立样本 t 检验的分组列必须恰好有两个类别。")
            arrays=[clean.loc[clean[second]==g,first].to_numpy(dtype=float) for g in groups]
        if any(len(a)<2 for a in arrays): raise ValueError("每组至少需要 2 个有效数值。")
        if any(np.var(a,ddof=1)==0 for a in arrays): raise ValueError("组内方差为零，请检查常数组或改用适当检验。")
        statistic,pvalue=stats.ttest_ind(*arrays,equal_var=False)
        note=f'Welch 独立样本、非配对；{groups[0]} n={len(arrays[0])}，{groups[1]} n={len(arrays[1])}；不验证抽样独立性和分布条件。'
        significant='两组均值存在统计显著差异'
        nonsignificant='未发现两组均值的统计显著差异，不能据此断言完全相同'
        detail=pd.DataFrame({'组别':list(map(str,groups)),'样本数':[len(a) for a in arrays],'均值':[a.mean() for a in arrays]})
    elif method=='卡方检验':
        if any(is_numeric_dtype(df[c]) and not is_bool_dtype(df[c]) for c in (first,second)):
            raise ValueError("卡方检验需要两个分类字段；数字编码请先转为分类。")
        clean=df[[first,second]].dropna()
        if any(clean[c].nunique()>100 for c in (first,second)): raise ValueError("分类过多，请先合并类别再检验。")
        table=pd.crosstab(clean[first],clean[second])
        if min(table.shape,default=0)<2: raise ValueError("列联表两个字段都至少需要 2 个有效类别。")
        statistic,pvalue,dof,expected=stats.chi2_contingency(table,correction=False)
        note=f'Pearson 卡方、不使用 Yates 校正；自由度 {dof}；有效样本 {len(clean)}。'
        if (expected<5).any(): note+=' 警告：存在期望频数 <5 的格子，渐近 P 值可能不可靠，请考虑合并类别或精确检验。'
        significant='两个分类变量存在统计显著关联（不代表因果关系）'
        nonsignificant='未发现两个分类变量的统计显著关联，不能据此证明独立'
        detail=table.reset_index()
    else: raise ValueError("请选择 t检验 或 卡方检验。")
    if not np.isfinite(statistic) or not np.isfinite(pvalue): raise ValueError("检验结果无效，请检查样本与方差。")
    conclusion=f'P {"<" if pvalue<float(alpha) else "≥"} {float(alpha):g}，'+(significant if pvalue<float(alpha) else nonsignificant)+'。'
    output=pd.DataFrame([{'检验':method,'统计量':float(statistic),'P值':float(pvalue),'显著性水平':float(alpha),'有效样本':len(clean),'略过缺失行':len(df)-len(clean),'结论':conclusion,'说明':note}])
    output.attrs['detail']=detail
    return output


# Public aliases keep the pure algorithm module convenient outside the GUI.
apriori_rules = mine_association_rules
isolation_forest = detect_isolation_forest
def t_test(df, first, second, alpha=.05):
    return hypothesis_test(df, 't检验', first, second, alpha)
def chi_square_test(df, first, second, alpha=.05):
    return hypothesis_test(df, '卡方检验', first, second, alpha)
