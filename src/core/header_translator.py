"""本地词典表头映射；不联网、不改数据值，未知列原样保留。"""
from __future__ import annotations

from pathlib import Path
import re
from src.core.stardict_dictionary import StarDictDictionary

from src.paths import DICTIONARY_PATH
DEFAULT_DICTIONARY = DICTIONARY_PATH


def load_dictionary(path: str | Path = DEFAULT_DICTIONARY) -> StarDictDictionary:
    return StarDictDictionary(path)


def normalized_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _memory_mapping(columns, dictionary, *, normalize=True):
    """独立调用可显式传入内存映射；应用不提供内置英文词表或 JSON 回退。"""
    if not isinstance(dictionary, dict) or any(
            not isinstance(key, str) or not key.strip() or not isinstance(value, str) or not value.strip()
            for key, value in dictionary.items()):
        raise ValueError("表头词典必须是字段名到非空文本的映射。")
    normalized = {}
    ambiguous = set()
    for key, value in dictionary.items():
        token = normalized_header(key)
        if token in normalized and normalized[token] != value:
            ambiguous.add(token)
        normalized[token] = value
    planned = {}
    for column in columns:
        if not isinstance(column, str):
            continue
        value = dictionary.get(column)
        if value is None and normalize:
            token = normalized_header(column)
            if token and token not in ambiguous:
                value = normalized.get(token)
        if value is not None and value != column:
            planned[column] = value
    return planned


def header_mapping(columns, dictionary, *, normalize=True) -> dict:
    """已有未命中列优先保留，冲突追加 _2、_3 后缀，保证不覆盖数据。"""
    planned = (dictionary.translate(columns, normalize=normalize) if isinstance(dictionary, StarDictDictionary)
               else _memory_mapping(columns, dictionary, normalize=normalize))
    used = {column for column in columns if column not in planned}
    result = {}
    for column in columns:
        if column not in planned:
            continue
        base = planned[column]
        target, suffix = base, 2
        while target in used:
            target = f"{base}_{suffix}"
            suffix += 1
        used.add(target)
        result[column] = target
    return result
