"""Reproducible positional sampling and train/test exports."""
from pathlib import Path
import math
import numpy as np
import pandas as pd
from src.core.file_converter import export_data
from src.core.workflow_templates import atomic_json

def sample_data(frame, *, fraction=None, count=None, seed=42, stratify=None):
    if frame is None or frame.empty:raise ValueError('请先导入非空数据，再进行抽样。')
    if (fraction is None)==(count is None):raise ValueError('请选择比例或样本数其中一种方式。')
    if type(seed) is not int or not 0<=seed<2**32:raise ValueError('随机种子应为 0–4294967295 的整数。')
    if fraction is not None:
        if isinstance(fraction,bool) or not 0<float(fraction)<=1:raise ValueError('抽样比例需大于 0 且不超过 100%。')
        count=max(1,int(round(len(frame)*float(fraction))))
    if type(count) is not int or not 1<=count<=len(frame):raise ValueError(f'样本数需为 1–{len(frame)} 的整数。')
    rng=np.random.RandomState(seed)
    if stratify is None:positions=rng.choice(len(frame),count,replace=False)
    else:
        if stratify not in frame:raise ValueError(f'找不到分层字段「{stratify}」，请重新选择。')
        codes,_=pd.factorize(frame[stratify],use_na_sentinel=False)
        groups=[np.flatnonzero(codes==c) for c in np.unique(codes)]
        if count<len(groups):raise ValueError(f'共有 {len(groups)} 个分层，样本数至少需 {len(groups)}，以保留每层。')
        sizes=np.array([len(g) for g in groups]);ideal=sizes*count/len(frame)
        allocation=np.maximum(1,np.floor(ideal).astype(int))
        while allocation.sum()>count:
            candidates=np.flatnonzero(allocation>1);i=candidates[np.argmax((allocation-ideal)[candidates])];allocation[i]-=1
        while allocation.sum()<count:
            candidates=np.flatnonzero(allocation<sizes);i=candidates[np.argmax((ideal-allocation)[candidates])];allocation[i]+=1
        positions=np.concatenate([rng.choice(g,n,replace=False) for g,n in zip(groups,allocation)])
        rng.shuffle(positions)
    result=frame.iloc[positions].copy(deep=True)
    result.attrs['sampling']={'seed':seed,'source_rows':len(frame),'sample_rows':count,'fraction':count/len(frame),'stratify':stratify}
    return result

def export_split(result,train_path,test_path):
    train=getattr(result,'train_data',None);test=getattr(result,'test_data',None)
    if train is None or test is None:raise ValueError('当前没有训练/测试集。请先完成单模型回归或分类训练。')
    first,second=Path(train_path),Path(test_path)
    if first.resolve()==second.resolve():raise ValueError('训练集和测试集请使用不同文件名。')
    paths=[export_data(train,first),export_data(test,second)]
    metadata={'algorithm':result.algorithm,'target':result.target_name,'features':result.feature_names,
              **getattr(result,'split_info',{}),'train_file':str(first),'test_file':str(second),
              'train_rows':len(train),'test_rows':len(test)}
    atomic_json(first.with_suffix(first.suffix+'.split.json'),metadata)
    return paths,metadata
