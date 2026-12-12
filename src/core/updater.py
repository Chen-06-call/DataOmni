"""仅使用标准库的更新提示；网络线程不访问 Tk，不下载或执行安装包。"""
from __future__ import annotations

import json
import queue
import re
import threading
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from src.version import __version__

UPDATE_URL = "https://raw.githubusercontent.com/Chen-06-call/DataOmni/main/release/update.json"
MAX_MANIFEST_BYTES = 64 * 1024


def version_tuple(value: str) -> tuple[int, int, int]:
    """按数值比较三段正式版本，避免把 0.0.10 排在 0.0.9 前面。"""
    if not isinstance(value, str) or not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value):
        raise ValueError("版本必须是 X.Y.Z 格式。")
    return tuple(int(part) for part in value.split("."))


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    release_notes: str
    download_url: str
    update_time: str


def parse_manifest(payload: bytes) -> UpdateInfo:
    if len(payload) > MAX_MANIFEST_BYTES:
        raise ValueError("更新清单过大。")
    data = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("更新清单必须是对象。")
    version_tuple(data.get("version"))
    url = data.get("download_url", "")
    if not isinstance(url, str):
        raise ValueError("无效的下载地址。")
    parts = urlsplit(url)
    # 只允许本项目的 GitHub Release HTTPS 链接，不接受任意远端协议或其他仓库。
    if (parts.scheme != "https" or parts.netloc != "github.com"
            or not parts.path.startswith("/Chen-06-call/DataOmni/releases/download/")
            or parts.query or parts.fragment):
        raise ValueError("下载地址必须指向本项目 GitHub Release。")
    notes, date = data.get("release_notes", ""), data.get("update_time", "")
    if not isinstance(notes, str) or not isinstance(date, str):
        raise ValueError("更新说明和日期必须是文本。")
    return UpdateInfo(data["version"], notes, url, date)


@dataclass(frozen=True)
class UpdateCheckResult:
    """检查结论与清单分离，失败不能被误报为最新版。"""
    status: str
    info: UpdateInfo | None = None
    error: str = ""


def check_update_status(local_version: str = __version__, *, timeout: float = 5) -> UpdateCheckResult:
    """精确返回 update_available/latest/error；远端旧版另记 remote_older，避免假称同版。"""
    try:
        local = version_tuple(local_version)
        request = Request(UPDATE_URL, headers={"User-Agent": f"DataOmni/{local_version}",
                                               "Accept": "application/json"})
        with urlopen(request, timeout=timeout) as response:
            info = parse_manifest(response.read(MAX_MANIFEST_BYTES + 1))
        remote = version_tuple(info.version)
        status = "update_available" if remote > local else "latest" if remote == local else "remote_older"
        return UpdateCheckResult(status, info)
    except Exception as exc:
        return UpdateCheckResult("error", error=str(exc))


def check_for_update(local_version: str = __version__, *, timeout: float = 5) -> UpdateInfo | None:
    """保留原启动接口：仅返回新版；网络失败仍静默、不阻塞工作台。"""
    result = check_update_status(local_version, timeout=timeout)
    return result.info if result.status == "update_available" else None


class UpdateMonitor:
    """延迟启动一次检查，在主线程轮询结果；关闭窗口后丢弃网络结果。"""

    def __init__(self, root, on_update, *, checker=check_for_update):
        self.root, self.on_update, self.checker = root, on_update, checker
        self.results = queue.Queue()
        self.closed = False
        self.after_id = None

    def start(self):
        if self.after_id is None and not self.closed:
            self.after_id = self.root.after(1500, self._launch)

    def _launch(self):
        if self.closed:
            return
        def worker():
            try:
                info = self.checker()
            except Exception:
                info = None
            self.results.put(info)
        threading.Thread(target=worker, daemon=True, name="DataOmni-update").start()
        self.after_id = self.root.after(150, self._poll)

    def _poll(self):
        self.after_id = None
        if self.closed:
            return
        try:
            info = self.results.get_nowait()
        except queue.Empty:
            self.after_id = self.root.after(150, self._poll)
        else:
            if info is not None:
                self.on_update(info)

    def close(self):
        self.closed = True
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
