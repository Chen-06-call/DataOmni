"""按明确白名单打包源码，校验归档并用现有项目环境检查解包启动。"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RELEASE = ROOT / "release"
ZIP = RELEASE / "DataOmni-stage2-source.zip"
SIDECAR = RELEASE / "DataOmni-stage2-source.zip.sha256"
MANIFEST = RELEASE / "stage2-artifact-manifest.json"
FILES = (
    "file_converter.py", "data_cleaner.py", "chart_generator.py",
    "data_session.py", "model_trainer.py", "model_gui.py", "main_gui.py",
    "requirements.txt", "requirements-lock.txt", "start_dataomni.bat",
    "README.md", "DELIVERY.md", "examples/iris.csv", "examples/iris.source.json",
    *("release/stage2-validation/" + name for name in (
        "test_stage1.py", "test_stage2.py", "test_gui.py", "run_validation.py",
        "package_source.py", "validation-summary.json", "final-stage1.log",
        "final-stage2.log", "final-gui.log", "final-pip-check.log", "final-syntax.log",
    )),
)
SMOKE = '''
import tkinter as tk
from main_gui import DataOmniApp, enable_windows_dpi
from file_converter import read_file
enable_windows_dpi()
root = tk.Tk()
errors = []
root.report_callback_exception = lambda *args: errors.append(str(args))
app = DataOmniApp(root)
try:
    app._loaded(read_file("examples/iris.csv"), "examples/iris.csv")
    root.update()
    assert app.session.current.shape == (150, 5)
    assert not errors, errors
    print("解包后的 Tk 程序启动、示例导入与事件处理通过。")
finally:
    app.close()
'''


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    summary = json.loads((HERE / "validation-summary.json").read_text(encoding="utf-8"))
    if (not summary["passed"] or any(c["exit_code"] != 0 for c in summary["checks"])
            or summary["test_counts"] != {"stage1": 8, "stage2": 13, "gui": 7}):
        raise RuntimeError("验收记录未通过，停止打包。")
    # 只读取白名单，避免递归发现用户数据、虚拟环境或隔离目录。
    payloads = {name: (ROOT / name).read_bytes() for name in FILES}
    members = {name: {"bytes": len(data), "sha256": digest(data)}
               for name, data in payloads.items()}
    backups = {}
    unpacked = Path(tempfile.mkdtemp(prefix="unpacked-smoke-", dir=HERE))
    with tempfile.TemporaryDirectory(prefix="package-candidate-", dir=HERE) as staging:
        candidate = Path(staging) / ZIP.name
        with zipfile.ZipFile(candidate, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in payloads.items():
                archive.writestr(name, data)
        with zipfile.ZipFile(candidate) as archive:
            assert archive.testzip() is None, "归档 CRC 校验失败"
            assert archive.namelist() == list(FILES), "归档成员白名单不一致"
            for name in FILES:
                assert digest(archive.read(name)) == members[name]["sha256"], name
            archive.extractall(unpacked)
        for name in FILES:
            assert digest((unpacked / name).read_bytes()) == members[name]["sha256"], name
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        started = time.monotonic()
        try:
            completed = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", "-c", SMOKE],
                cwd=unpacked, env=env, encoding="utf-8", errors="replace",
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90,
            )
            output, code = completed.stdout, completed.returncode
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout or b""
            if isinstance(output, bytes):
                output = output.decode("utf-8", "replace")
            output += "\n解包启动检查超时。\n"
            code = 124
        log = HERE / "package-startup.log"
        log.write_text(output, encoding="utf-8")
        check = {
            "passed": code == 0, "crc_members_and_hashes_passed": True,
            "member_count": len(FILES), "startup_exit_code": code,
            "startup_seconds": round(time.monotonic() - started, 3),
            "interpreter": sys.executable, "unpacked_directory": str(unpacked),
            "startup_log": str(log), "backups": backups,
            "scope": "本机原项目虚拟环境；未验证新机器依赖安装或人工视觉。",
        }
        write_json(HERE / "package-check.json", check)
        if code != 0:
            print(output)
            raise RuntimeError("解包启动失败，保留旧产物，详见 package-startup.log。")
        # 候选包验证成功后才替换；每次保留唯一命名备份以便本轮回滚。
        suffix = str(time.time_ns())
        for path in (ZIP, SIDECAR, MANIFEST):
            if path.exists():
                backup = HERE / f"{path.name}.before-{suffix}"
                shutil.copy2(path, backup)
                backups[str(path)] = str(backup)
        os.replace(candidate, ZIP)
        zip_bytes = ZIP.read_bytes()
        zip_hash = digest(zip_bytes)
        SIDECAR.write_text(f"{zip_hash}  {ZIP.name}\n", encoding="utf-8")
        assert SIDECAR.read_text(encoding="utf-8").split()[0] == digest(ZIP.read_bytes())
        write_json(HERE / "package-check.json", check)
        write_json(MANIFEST, {
            "artifact": str(ZIP), "bytes": len(zip_bytes), "sha256": zip_hash,
            "sha256_sidecar": str(SIDECAR), "format": "source-zip",
            "version": None, "members": members,
            "validation_summary": summary, "package_check": check,
        })
    print(f"源码包校验及解包启动通过：{ZIP}")
    print(f"大小：{len(zip_bytes)} 字节；SHA-256：{zip_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
