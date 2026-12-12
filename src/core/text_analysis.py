"""本地中文分词、词频统计；不修改输入，不联网，空值和标点不计入词频。"""
from collections import Counter
from dataclasses import dataclass
import threading
import pandas as pd
from pandas.api.types import is_object_dtype

STOPWORDS = frozenset("的 了 和 是 在 与 及 或 也 都 就 很 一个 我们 你 我 它 他们 这 那 有 为 对 中 上 下 而 被 把 等 啊 呢 吧 the a an and or of to in is are for with on this that it".split())
_TOKEN_LOCK = threading.Lock()


def text_columns(frame):
    if frame is None: return []
    return [c for c in frame.columns if is_object_dtype(frame[c].dtype) or isinstance(frame[c].dtype, pd.StringDtype)]


@dataclass(frozen=True)
class TextAnalysis:
    frequencies: dict[str, int]
    input_rows: int
    valid_rows: int
    ignored_rows: int
    characters: int

    def table(self):
        return pd.DataFrame(self.frequencies.items(), columns=["词语", "词频"])


def analyze_text(series, *, stopwords=None, min_word_length=2, max_characters=2_000_000):
    """按原记录累积词频；默认剔除常用停用词及不足两字符的词，不自动去重文本。"""
    if not isinstance(series, pd.Series): raise ValueError("文本分析需要 Pandas Series。")
    if not isinstance(min_word_length, int) or min_word_length < 1: raise ValueError("最小词长应为正整数。")
    import jieba
    excluded = STOPWORDS | {str(word).casefold() for word in (stopwords or [])}
    counts, valid, length = Counter(), 0, 0
    # 单次扫描，避免把所有行拼成长字符串；分词器缓存与用户原始文件独立。
    with _TOKEN_LOCK:
        for value in series:
            if not isinstance(value, str) or not value.strip(): continue
            length += len(value)
            if length > max_characters: raise ValueError("文本总长超过 200 万字符，请先筛选数据后生成词云。")
            valid += 1
            for word in jieba.cut(value, HMM=False):
                token = word.strip().casefold()
                if len(token) >= min_word_length and token not in excluded and any(c.isalpha() for c in token):
                    counts[token] += 1
    if not counts: raise ValueError("所选文本没有有效词语；请检查空值、标点、停用词或字段选择。")
    ordered = dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))
    return TextAnalysis(ordered, len(series), valid, len(series)-valid, length)
