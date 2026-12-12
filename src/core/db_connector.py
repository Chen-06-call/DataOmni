"""数据库只读导入接口；连接按操作创建/关闭，凭据不进入 URL 日志或结果。"""
from contextlib import contextmanager
from pathlib import Path
import importlib
import sqlite3

import pandas as pd


class DatabaseConnectionError(ValueError):
    """可直接显示的中文错误；不携带驱动异常中的口令、SQL 或连接 URL。"""


def _sqlalchemy():
    try:
        return importlib.import_module("sqlalchemy")
    except ImportError:
        raise DatabaseConnectionError("缺少数据库依赖，请安装 SQLAlchemy。") from None


def _connection_error(exc, kind):
    """按错误码分类，绝不拼接驱动原始消息（其可能含密码/主机/查询）。"""
    original = getattr(exc, "orig", exc)
    args = getattr(original, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    if isinstance(exc, ImportError) or isinstance(original, ImportError):
        return "缺少 MySQL 驱动或认证依赖，请安装 PyMySQL[rsa]。"
    if isinstance(original, RuntimeError) and "cryptography" in str(original):
        return "缺少 MySQL 认证依赖，请安装 PyMySQL[rsa]。"
    if code in {1045, 1698}: return "MySQL 认证失败，请检查用户名、密码与访问权限。"
    if code == 1049: return "MySQL 数据库不存在，请检查 Database 名称。"
    if code in {1044, 1142, 1143}: return "数据库访问权限不足，请确认账号具有所选表的读取权限。"
    if code in {2002, 2003, 2005}: return "无法连接 MySQL，请检查 Host、Port、服务状态或网络连接。"
    if code in {2006, 2013} or isinstance(original, (TimeoutError, ConnectionError)):
        return "数据库连接超时或中断，请检查网络后重试。"
    if kind == "sqlite": return "无法读取 SQLite 数据库，请检查文件格式、访问权限或数据库是否正被锁定。"
    return "MySQL 连接或读取失败，请检查服务、连接参数、表结构和读取权限。"


class DatabaseConnector:
    """支持 SQLite/MySQL 的元数据查询与整表读取；不接受任意 SQL。"""
    def __init__(self, database_type="sqlite", *, path=None, host="127.0.0.1", port=3306,
                 user="", password="", database="", timeout=5):
        kind = str(database_type).lower()
        if kind not in {"sqlite", "mysql"}: raise DatabaseConnectionError("数据库类型仅支持 SQLite 或 MySQL。")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 1 <= timeout <= 30:
            raise DatabaseConnectionError("连接超时需为 1–30 秒。")
        self.database_type, self.timeout = kind, float(timeout)
        self._password = ""
        if kind == "sqlite":
            if not isinstance(path, (str, Path)) or not str(path).strip():
                raise DatabaseConnectionError("请选择本地 .db / .sqlite / .sqlite3 文件。")
            target = Path(path).expanduser().resolve()
            if target.suffix.lower() not in {".db", ".sqlite", ".sqlite3"} or not target.is_file():
                raise DatabaseConnectionError("SQLite 文件不存在或格式不支持；请选择现有数据库，不会创建新文件。")
            self.path = target
        else:
            if not all(isinstance(v, str) for v in (host, user, password, database)):
                raise DatabaseConnectionError("MySQL 连接参数必须是文本。")
            if not host.strip() or not user.strip() or not database.strip():
                raise DatabaseConnectionError("请填写 Host、User 和 Database。")
            try:
                if isinstance(port, bool) or (isinstance(port, float) and not port.is_integer()): raise ValueError
                parsed_port = int(port)
                if not 1 <= parsed_port <= 65535: raise ValueError
            except (TypeError, ValueError, OverflowError):
                raise DatabaseConnectionError("Port 必须为 1–65535 的整数。") from None
            self.host, self.port, self.user, self.database = host.strip(), parsed_port, user.strip(), database.strip()
            self._password = password

    def __repr__(self):
        return f"DatabaseConnector({self.database_type!r})"

    def source_label(self, table):
        """供会话与报告使用的标签，不暴露用户名、主机、密码或 URL。"""
        return f"SQLite {self.path.name} · {table}" if self.database_type == "sqlite" else f"MySQL 数据表 · {table}"

    def clear_credentials(self):
        self._password = ""

    def _make_engine(self):
        sa = _sqlalchemy()
        from sqlalchemy.pool import NullPool
        if self.database_type == "sqlite":
            target = self.path
            if not target.is_file(): raise DatabaseConnectionError("SQLite 文件已移动或删除，请重新选择。")
            def connect():
                # URI mode=ro 阻止误创建/写入数据库；编码 ?/#/中文路径由 as_uri 处理。
                con = sqlite3.connect(target.as_uri()+"?mode=ro", uri=True, timeout=self.timeout)
                con.execute("PRAGMA query_only=ON")
                return con
            return sa.create_engine("sqlite+pysqlite://", creator=connect, poolclass=NullPool,
                                    hide_parameters=True, echo=False)
        try:
            importlib.import_module("pymysql")
        except ImportError:
            raise DatabaseConnectionError("缺少 MySQL 驱动，请安装 PyMySQL。") from None
        # URL.create 正确处理 @/:# 等密码字符；不把 URL 转字符串或写日志。
        url = sa.URL.create("mysql+pymysql", username=self.user, password=self._password,
                            host=self.host, port=self.port, database=self.database, query={"charset":"utf8mb4"})
        return sa.create_engine(url, poolclass=NullPool, hide_parameters=True, echo=False,
                                connect_args={"connect_timeout":int(self.timeout), "read_timeout":15, "write_timeout":15})

    @contextmanager
    def _connection(self):
        engine = None
        try:
            engine = self._make_engine()
            with engine.connect() as connection:
                yield connection
        except DatabaseConnectionError:
            raise
        except Exception as exc:
            message = _connection_error(exc, self.database_type)
            raise DatabaseConnectionError(message) from None
        finally:
            if engine is not None: engine.dispose()

    def list_tables(self):
        sa = _sqlalchemy()
        with self._connection() as con:
            con.execute(sa.text("SELECT 1"))
            return sorted(name for name in sa.inspect(con).get_table_names()
                          if self.database_type != "sqlite" or not name.startswith("sqlite_"))

    def read_table(self, table):
        if not isinstance(table, str) or not table:
            raise DatabaseConnectionError("请选择有效的数据表。")
        sa = _sqlalchemy()
        with self._connection() as con:
            # 先确认表确实存在，再交给 SQLAlchemy 引用标识符，绝不拼接用户表名为 SQL。
            if table not in sa.inspect(con).get_table_names():
                raise DatabaseConnectionError("所选数据表已不存在，请重新连接并获取表名。")
            selected = sa.Table(table, sa.MetaData(), autoload_with=con, resolve_fks=False)
            frame = pd.read_sql(sa.select(selected), con)
        if frame.empty: raise DatabaseConnectionError("所选数据表为空，未载入；请选择其他表。")
        names = [str(c) for c in frame.columns]
        if len(set(names)) != len(names): raise DatabaseConnectionError("数据字段名重复，请先整理数据库表结构。")
        frame.columns = names
        return frame
