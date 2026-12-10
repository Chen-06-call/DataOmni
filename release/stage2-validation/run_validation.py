"""顺序运行本轮验收，保存原始输出及退出码；不扫描项目其他目录。"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULES = (
    "file_converter.py", "data_cleaner.py", "chart_generator.py",
    "data_session.py", "model_trainer.py", "model_gui.py", "main_gui.py",
)


def main():
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    checks = []
    jobs = [(name, [sys.executable, "-X", "utf8", "-B", str(HERE / filename)])
            for name, filename in (("stage1", "test_stage1.py"),
                                   ("stage2", "test_stage2.py"),
                                   ("gui", "test_gui.py"))]
    jobs.append(("pip-check", [sys.executable, "-m", "pip", "check"]))
    for name, command in jobs:
        started = time.monotonic()
        try:
            completed = subprocess.run(command, cwd=ROOT, env=env, encoding="utf-8",
                                       errors="replace", stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, timeout=240)
            output, code = completed.stdout, completed.returncode
        except subprocess.TimeoutExpired as exc:
            raw = exc.stdout or b""
            output = (raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw) + "\n验收超时\n"
            code = 124
        log = HERE / f"final-{name}.log"
        log.write_text(output, encoding="utf-8")
        record = {"check": name, "exit_code": code,
                  "seconds": round(time.monotonic() - started, 3), "log": str(log)}
        checks.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    # 内存编译避免在源目录产生缓存，明确覆盖七个业务/界面模块。
    syntax_errors = []
    for filename in MODULES:
        try:
            compile((ROOT / filename).read_text(encoding="utf-8-sig"), filename, "exec")
        except Exception as exc:
            syntax_errors.append(f"{filename}: {exc}")
    (HERE / "final-syntax.log").write_text(
        "\n".join(syntax_errors) if syntax_errors else "七个模块内存语法编译通过。\n", encoding="utf-8")
    checks.append({"check": "syntax", "exit_code": int(bool(syntax_errors)),
                   "modules": list(MODULES), "log": str(HERE / "final-syntax.log")})
    passed = all(item["exit_code"] == 0 for item in checks)
    report = {"passed": passed, "python": sys.version, "executable": sys.executable,
              "test_counts": {"stage1": 8, "stage2": 13, "gui": 7}, "checks": checks}
    (HERE / "validation-summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
