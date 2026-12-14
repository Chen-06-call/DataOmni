"""Releases API 更新提示；读取系统代理、限次重试，网络线程不访问 Tk。"""
from __future__ import annotations

import json
import queue
import re
import threading
import fnmatch
import sys
import time
import warnings
import os
import subprocess
import tempfile
import base64
import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
import requests
from urllib3.exceptions import InsecureRequestWarning

from src.version import __version__

UPDATE_URL = "https://api.github.com/repos/Chen-06-call/DataOmni/releases/latest"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_API_BYTES = 1024 * 1024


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
    sha256: str | None = None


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
    digest = data.get("sha256")
    if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest)):
        raise ValueError("更新包校验值无效。")
    return UpdateInfo(data["version"], notes, url, date, digest.lower() if digest else None)


@dataclass(frozen=True)
class UpdateCheckResult:
    """检查结论与清单分离，失败不能被误报为最新版。"""
    status: str
    info: UpdateInfo | None = None
    error: str = ""
    attempts: int = 1
    tls_unverified: bool = False


@dataclass(frozen=True)
class DownloadResult:
    """内嵌更新下载结果；取消由调用方通过异常区分。"""
    path: Path
    bytes_downloaded: int
    total_bytes: int | None


class UpdateCancelled(Exception):
    """用户取消了更新包下载。"""


def default_update_path() -> Path:
    """每次更新独立目录，避免并行实例相互覆盖。"""
    return Path(tempfile.gettempdir()) / "DataOmni-Update" / uuid.uuid4().hex / "DataOmni-Setup.exe"


def download_update(url: str, destination: str | Path | None = None, *,
                    cancel_event: threading.Event | None = None, progress_callback=None,
                    timeout: float = 15, retries: int = 2, expected_sha256: str | None = None) -> DownloadResult:
    """后台流式下载；验证 TLS、长度、PE 标记及可用的 Release digest。"""
    info = parse_manifest(json.dumps({"version": "0.0.0", "download_url": url}).encode())
    if not urlsplit(info.download_url).path.endswith("/DataOmni-Setup.exe"):
        raise ValueError("远端未提供安装包，请等待维护者上传 DataOmni-Setup.exe。")
    if expected_sha256 is not None and not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha256):
        raise ValueError("安装包校验值无效。")
    if timeout <= 0 or not 0 <= retries <= 2:
        raise ValueError("下载参数无效。")
    target = Path(destination or default_update_path()).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    cancel = cancel_event or threading.Event()
    for attempt in range(retries + 1):
        try:
            if cancel.is_set(): raise UpdateCancelled()
            started = time.monotonic()
            with requests.Session() as session:
                session.trust_env = True
                with session.get(url, headers={"User-Agent": f"DataOmni/{__version__}", "Accept-Encoding": "identity"},
                                 proxies=windows_proxies(url), timeout=(min(5, timeout), timeout),
                                 stream=True, verify=True, allow_redirects=True) as response:
                    response.raise_for_status()
                    if response.status_code != 200: raise ValueError("下载服务器返回无效响应。")
                    final = urlsplit(response.url or url)
                    if final.scheme != "https" or final.hostname not in {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}:
                        raise ValueError("更新包重定向地址无效。")
                    raw = response.headers.get("Content-Length")
                    total = int(raw) if raw and str(raw).isdigit() and int(raw) > 0 else None
                    done = 0
                    digest = hashlib.sha256()
                    with partial.open("wb") as stream:
                        for chunk in response.iter_content(256 * 1024):
                            if cancel.is_set(): raise UpdateCancelled()
                            if not chunk: continue
                            stream.write(chunk); digest.update(chunk); done += len(chunk)
                            if progress_callback:
                                progress_callback(done, total, max(time.monotonic() - started, .001))
                    if cancel.is_set(): raise UpdateCancelled()
                    if total is not None and done != total:
                        raise requests.ConnectionError("安装包不完整。")
                    with partial.open("rb") as check:
                        if done < 1024 or check.read(2) != b"MZ":
                            raise ValueError("下载内容不是有效的 Windows 安装包。")
                    if expected_sha256 and digest.hexdigest() != expected_sha256.lower():
                        raise ValueError("安装包 SHA-256 校验失败，请重新检查更新。")
                    partial.replace(target)
                    return DownloadResult(target, done, total)
        except UpdateCancelled:
            partial.unlink(missing_ok=True)
            raise
        except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as exc:
            partial.unlink(missing_ok=True)
            if attempt == retries:
                raise RuntimeError("更新包下载失败，请检查网络连接后重试。") from exc
            if cancel.wait(.25 * (attempt + 1)): raise UpdateCancelled()
        except Exception:
            partial.unlink(missing_ok=True)
            raise


def default_restart_executable() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Programs/DataOmni/DataOmni.exe"


def installation_needs_elevation(folder: Path) -> bool:
    """实际探测安装目录可写性；仅在覆盖需要时请求 Windows UAC。"""
    try:
        with tempfile.TemporaryFile(dir=folder): pass
        return False
    except OSError:
        return True


def create_update_script(installer_path: str | Path, *, script_path: str | Path | None = None,
                         restart_executable: str | Path | None = None, process_ids=None,
                         elevate: bool | None = None) -> Path:
    """NSIS /S /D=原目录；等待本次进程（含 onefile 父进程），不误杀其他实例。"""
    installer = Path(installer_path).resolve()
    if not installer.is_file(): raise FileNotFoundError("更新安装包不存在。")
    restart = Path(restart_executable or default_restart_executable()).resolve()
    if restart.name.lower() != "dataomni.exe": raise ValueError("更新目标必须为 DataOmni.exe。")
    script = Path(script_path or installer.parent / "update.bat").resolve()
    script.parent.mkdir(parents=True, exist_ok=True)
    ids = list(process_ids) if process_ids is not None else [os.getpid()]
    if process_ids is None and getattr(sys, "frozen", False): ids.append(os.getppid())
    if not ids or any(type(pid) is not int or pid <= 0 for pid in ids): raise ValueError("旧进程编号无效。")
    def ps(value): return "'" + str(value).replace("'", "''") + "'"
    def encoded(value): return base64.b64encode(value.encode("utf-16le")).decode("ascii")
    wait = "$ErrorActionPreference='Stop';try{$ids=@(" + ','.join(map(str, ids)) + ");$limit=(Get-Date).AddSeconds(120);while(Get-Process -Id $ids -ErrorAction SilentlyContinue){if((Get-Date)-gt $limit){exit 2};Start-Sleep -Milliseconds 250};Start-Sleep -Seconds 2;exit 0}catch{exit 3}"
    elevated = installation_needs_elevation(restart.parent) if elevate is None else elevate
    # NSIS /D 必须为最后一个参数，含空格也不能在目录两侧添加引号。
    install = "$ErrorActionPreference='Stop';try{$p=Start-Process -FilePath " + ps(installer) + " -ArgumentList " + ps('/S /D=' + str(restart.parent)) + (" -Verb RunAs" if elevated else " -WindowStyle Hidden") + " -Wait -PassThru;exit $p.ExitCode}catch{exit 4}"
    run = "$ErrorActionPreference='Stop';try{Start-Process -FilePath " + ps(restart) + " -WorkingDirectory " + ps(restart.parent) + ";exit 0}catch{exit 5}"
    lines = ['@echo off', 'setlocal DisableDelayedExpansion', 'rem DataOmni: wait only for the current app process tree; do not kill other sessions.']
    for command in (wait, install, run):
        lines.extend(['powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand ' + encoded(command), 'if errorlevel 1 goto failed'])
    lines.extend(['endlocal', 'del /f /q "%~f0"', 'exit /b 0', ':failed', '>"%~dp0update-error.txt" echo Update failed: wait, UAC, installation or restart. See update.bat.', 'exit /b 1', ''])
    script.write_bytes(('\r\n'.join(lines)).encode('ascii'))
    return script


def launch_update_script(script_path: str | Path):
    """外部 cmd 不继承 PyInstaller 解包环境；失败时不退出当前应用。"""
    script = Path(script_path).resolve()
    if not script.is_file(): raise FileNotFoundError("更新脚本不存在。")
    if sys.platform != "win32": raise RuntimeError("静默更新仅支持 Windows。")
    env = dict(os.environ)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/cmd.exe"
    command = f'"{system}" /d /s /c ""{script}""'
    process = subprocess.Popen(command, cwd=str(script.parent), env=env, close_fds=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    if process.poll() is not None: raise RuntimeError("无法启动更新助手，当前工作台保持打开。")
    return process


def windows_proxies(url=UPDATE_URL):
    """显式读取当前用户 HTTP/HTTPS 静态代理，缺省时让 requests 继续使用环境设置。

    只读注册表，不改变用户配置；PAC 需要脚本执行，不在此冒充已解析支持。
    """
    if sys.platform != "win32": return {}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
            if not int(winreg.QueryValueEx(key, "ProxyEnable")[0]): return {}
            server = winreg.QueryValueEx(key, "ProxyServer")[0]
            try: bypass = winreg.QueryValueEx(key, "ProxyOverride")[0]
            except OSError: bypass = ""
        if not isinstance(server, str): return {}
        host = urlsplit(url).hostname or ""
        for pattern in str(bypass).split(";"):
            pattern = pattern.strip().casefold()
            if pattern and ((pattern == "<local>" and "." not in host) or fnmatch.fnmatchcase(host.casefold(), pattern)):
                return {}
        parts = dict(item.strip().split("=", 1) for item in server.split(";") if "=" in item)
        proxies = {}
        for protocol in ("http", "https"):
            value = parts.get(protocol) if parts else server.strip()
            if not value: continue
            value = value.strip()
            value = value if "://" in value else "http://"+value
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or not parsed.port:
                continue
            proxies[protocol] = value
        return proxies
    except (OSError, ValueError, TypeError):
        return {}


def parse_release(payload: bytes) -> UpdateInfo:
    """提取 tag/body/安装资产；不接受草稿、预发布、外部下载域或缺失资产。"""
    if len(payload) > MAX_API_BYTES: raise ValueError("Release 响应过大。")
    data = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        raise ValueError("没有可用的正式 Release。")
    tag = data.get("tag_name", "")
    if not isinstance(tag, str): raise ValueError("Release 缺少有效版本号。")
    version = tag[1:] if tag.startswith(("v", "V")) else tag
    version_tuple(version)
    assets = data.get("assets")
    if not isinstance(assets, list): raise ValueError("Release 缺少安装资产。")
    download = None
    digest = None
    for name in ("DataOmni-Setup.exe", "DataOmni.exe"):
        found = [item for item in assets if isinstance(item, dict) and item.get("name") == name]
        if len(found) == 1:
            download = found[0].get("browser_download_url")
            raw_digest = found[0].get("digest")
            if isinstance(raw_digest, str) and raw_digest.startswith("sha256:"):
                digest = raw_digest[7:]
            break
    if not download: raise ValueError("Release 未提供 DataOmni 安装包或主程序。")
    notes = data.get("body") or "暂无更新说明。"
    published = data.get("published_at") or ""
    if not isinstance(notes, str) or not isinstance(published, str): raise ValueError("Release 说明或时间无效。")
    # 复用原更新清单校验，保持下载目标为本项目 HTTPS Release。
    return parse_manifest(json.dumps({"version": version, "release_notes": notes[:12000],
                                     "download_url": download, "update_time": published[:10], "sha256": digest}, ensure_ascii=False).encode())


def check_update_status(local_version: str = __version__, *, timeout: float = 5, retries: int = 2) -> UpdateCheckResult:
    """精确返回 update_available/latest/error；远端旧版另记 remote_older，避免假称同版。"""
    attempt, verify = 0, True
    try:
        local = version_tuple(local_version)
        if timeout <= 0 or not 0 <= retries <= 2: raise ValueError("更新超时或重试次数无效。")
        proxies = windows_proxies()
        headers = {"User-Agent": f"DataOmni/{local_version}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        with requests.Session() as session:
            session.trust_env = True
            for attempt in range(1, retries+2):
                try:
                    # 优先验证 TLS；仅在证书验证失败后按用户要求回退 verify=False，限制在本次检查内。
                    with warnings.catch_warnings():
                        if not verify: warnings.simplefilter("ignore", InsecureRequestWarning)
                        with session.get(UPDATE_URL, headers=headers, proxies=proxies, timeout=(min(3, timeout), timeout),
                                         verify=verify, stream=True, allow_redirects=False) as response:
                            response.raise_for_status()
                            if response.status_code != 200: raise ValueError("更新接口未返回正式 Release。")
                            chunks, length = [], 0
                            for chunk in response.iter_content(16384):
                                length += len(chunk)
                                if length > MAX_API_BYTES: raise ValueError("Release 响应过大。")
                                chunks.append(chunk)
                            info = parse_release(b"".join(chunks))
                    remote = version_tuple(info.version)
                    status = "update_available" if remote > local else "latest" if remote == local else "remote_older"
                    return UpdateCheckResult(status, info, attempts=attempt, tls_unverified=not verify)
                except requests.exceptions.SSLError:
                    if attempt > retries: raise
                    verify = False
                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                    if attempt > retries: raise
                except requests.exceptions.HTTPError as exc:
                    if attempt > retries or exc.response is None or exc.response.status_code not in {429, 500, 502, 503, 504}:
                        raise
                time.sleep(.15*attempt)
    except Exception as exc:
        # 不把代理认证信息或任意远端文本写入界面/日志。
        return UpdateCheckResult("error", error=type(exc).__name__, attempts=attempt, tls_unverified=not verify)


def check_for_update(local_version: str = __version__, *, timeout: float = 5) -> UpdateInfo | None:
    """保留原启动接口：仅返回新版；网络失败仍静默、不阻塞工作台。"""
    result = check_update_status(local_version, timeout=timeout)
    return result.info if result.status == "update_available" else None


class UpdateMonitor:
    """延迟启动一次检查，在主线程轮询结果；关闭窗口后丢弃网络结果。"""

    def __init__(self, root, on_update, *, checker=None):
        self.root, self.on_update, self.checker = root, on_update, checker or check_for_update
        self.results = queue.Queue()
        self.closed = False
        self.after_id = None
        self.started = False

    def start(self):
        if not self.started and not self.closed:
            self.started = True
            self.after_id = self.root.after(2000, self._launch)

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
