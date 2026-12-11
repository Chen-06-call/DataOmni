"""只读、按需查询用户的 StarDict SQLite，不加载整库，不创建索引。"""
from contextlib import closing
from pathlib import Path
import re
import sqlite3


def _sense(translation, *, modifier=False):
    """提取中文首义；复合表头修饰词优先取形容词义，不把整段词性放进列名。"""
    if not translation:
        return None
    lines = translation.replace("\\n", "\n").splitlines()
    if modifier:
        adjectives = [line for line in lines if re.match(r"^\s*(?:a|adj)\.", line)]
        lines = adjectives + [line for line in lines if line not in adjectives]
    for line in lines:
        text = re.sub(r"\[[^\]]*\]", "", line)
        text = re.sub(r"^[^\u4e00-\u9fff]*", "", text)
        text = re.split(r"[,，;；]", text, maxsplit=1)[0].strip(" .。\t")
        if text and re.search(r"[\u4e00-\u9fff]", text):
            return text.removesuffix("的") if modifier else text
    return None


class StarDictDictionary:
    def __init__(self, path):
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise ValueError(f"找不到本地词典：{self.path}")
        try:
            with closing(self.connect()) as connection:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(stardict)")}
                if not {"word", "sw", "translation"} <= columns:
                    raise ValueError("词典缺少 stardict 表或 word/sw/translation 字段。")
        except sqlite3.Error as exc:
            raise ValueError(f"无法读取 StarDict 词典：{exc}") from exc

    def connect(self):
        connection = sqlite3.connect(self.path.as_uri()+"?mode=ro", uri=True, timeout=3)
        try:
            connection.execute("PRAGMA query_only=ON")
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    @staticmethod
    def _exact(connection, value, *, modifier=False):
        row = connection.execute(
            "SELECT translation FROM stardict WHERE word = ? COLLATE NOCASE LIMIT 1", (value,)).fetchone()
        return _sense(row[0], modifier=modifier) if row else None

    def lookup(self, connection, value, *, normalize=True):
        exact = self._exact(connection, value)
        if exact or not normalize:
            return exact
        # 括号内单位原样保留，避免将 cm 等缩写翻译成不相关的普通词义。
        unit = re.search(r"\s*([（(\[][^）)\]]+[）)\]])\s*$", value)
        suffix = unit.group(1) if unit else ""
        base = value[:unit.start()] if unit else value
        base = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", base)
        words = re.sub(r"[^a-zA-Z0-9]+", " ", base).strip()
        if not words:
            return None
        phrase = self._exact(connection, words)
        if phrase:
            return phrase + suffix
        token = re.sub(r"[^a-z0-9]", "", words.casefold())
        rows = connection.execute(
            "SELECT word, translation FROM stardict WHERE sw = ? COLLATE NOCASE ORDER BY word LIMIT 25",
            (token,)).fetchall()
        meanings = {_sense(row[1]) for row in rows}
        meanings.discard(None)
        if len(meanings) == 1:
            return meanings.pop() + suffix
        # 规范化词条有歧义时不随意选取；所有组成词均命中才组合复合表头。
        components = words.split()
        if len(components) < 2 or any(not word.isalpha() for word in components):
            return None
        translated = [self._exact(connection, word, modifier=i < len(components)-1)
                      for i, word in enumerate(components)]
        return "".join(translated) + suffix if all(translated) else None

    def translate(self, columns, *, normalize=True):
        try:
            with closing(self.connect()) as connection:
                return {column: result for column in columns if isinstance(column, str)
                        and re.search(r"[A-Za-z]", column) and not re.search(r"[\u4e00-\u9fff]", column)
                        if (result := self.lookup(connection, column, normalize=normalize)) is not None
                        and result != column}
        except sqlite3.Error as exc:
            raise ValueError(f"查询 StarDict 词典失败：{exc}") from exc
