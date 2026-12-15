"""Windows 可重复打包入口：先构建/自检，再可恢复地替换 release 四件套。"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime

from src.version import __version__, RELEASE_DATE, RELEASE_NOTES, DOWNLOAD_URL

ROOT = Path(__file__).resolve().parent
ARTIFACT_NAMES = {"DataOmni.exe", "DataOmni.exe.sha256", "DataOmni-Setup.exe", "update.json"}


def asset_data_arguments():
    """Explicit runtime resources; never collect removed translation databases."""
    args = []
    for name in ("DataOmni.ico", "DataOmni.png", "fonts", "examples"):
        source = ROOT / "assets" / name
        if not source.exists():
            raise RuntimeError(f"缺少运行资源：{source}")
        destination = "assets/" + name if source.is_dir() else "assets"
        args.extend(["--add-data", f"{source};{destination}"])
    return args


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest():
    return {"version": __version__, "release_notes": RELEASE_NOTES,
            "download_url": DOWNLOAD_URL, "update_time": RELEASE_DATE}


def find_nsis(explicit=None):
    candidates = [explicit, os.environ.get("DATAOMNI_MAKENSIS"), shutil.which("makensis")]
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            candidates.append(str(Path(base) / "NSIS" / "makensis.exe"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate).resolve()
    raise RuntimeError("未找到 NSIS，请通过 --makensis 或 DATAOMNI_MAKENSIS 指定现有编译器。")


def run(command, *, env=None, cwd=ROOT, timeout=None):
    print("运行：", subprocess.list2cmdline([str(x) for x in command]), flush=True)
    subprocess.run([str(x) for x in command], cwd=cwd, env=env, check=True, timeout=timeout)


def smoke_exe(exe, output):
    """从隔离工作目录执行冻结程序，不依赖项目 Python、PATH 或用户配置。"""
    output.mkdir(parents=True, exist_ok=True)
    report = output / "frozen-smoke.json"
    env = dict(os.environ)
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
        env.pop(key, None)
    env["PATH"] = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32")
    env["APPDATA"] = str(output / "appdata")
    env["MPLCONFIGDIR"] = str(output / "matplotlib")
    # The full frozen suite now also exercises 18 workspace/theme combinations.
    # Bound the complete export/model/UI acceptance run independently of startup.
    run([exe, "--self-test", report], env=env, cwd=output, timeout=600)
    result = json.loads(report.read_text(encoding="utf-8"))
    if result.get("status") != "ok" or result.get("version") != __version__ or not result.get("frozen"):
        raise RuntimeError(f"冻结程序自检失败：{result}")
    return result


def validate_release(folder):
    if {p.name for p in folder.iterdir()} != ARTIFACT_NAMES:
        raise RuntimeError("release 必须恰好包含指定的四个文件。")
    for name in ("DataOmni.exe", "DataOmni-Setup.exe"):
        path = folder / name
        with path.open("rb") as stream:
            signature = stream.read(2)
        if path.stat().st_size < 1024 or signature != b"MZ":
            raise RuntimeError(f"不是有效的 Windows 程序：{name}")
    expected = f"{sha256(folder / 'DataOmni.exe')}  DataOmni.exe\n"
    if (folder / "DataOmni.exe.sha256").read_text(encoding="utf-8") != expected:
        raise RuntimeError("EXE SHA-256 校验不一致。")
    if json.loads((folder / "update.json").read_text(encoding="utf-8")) != manifest():
        raise RuntimeError("更新清单与版本真源不一致。")


def promote(candidate):
    """只替换本项目 release；旧内容移入草稿回收站，绝不递归永久删除。"""
    release = ROOT / "release"
    if release.resolve() != release or release.is_symlink():
        raise RuntimeError("拒绝替换指向项目外部的 release。")
    backup = ROOT / "草稿" / "回收站" / ("release-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup.parent.mkdir(parents=True, exist_ok=True)
    if release.exists():
        release.rename(backup)
    try:
        candidate.rename(release)
    except Exception:
        if backup.exists():
            backup.rename(release)
        raise
    return backup if backup.exists() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--makensis", help="现有 NSIS makensis.exe 的完整路径")
    parser.add_argument("--publish", action="store_true", help="成功后以四件套替换 release，旧内容移入草稿回收站")
    parser.add_argument("--verify-only", action="store_true", help="仅校验 release 四件套和 EXE 自检")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("当前构建脚本面向 Windows。")
    if args.verify_only:
        validate_release(ROOT / "release")
        smoke_exe(ROOT / "release" / "DataOmni.exe", ROOT / "草稿" / "release-validation" / "final-exe")
        return
    if importlib.util.find_spec("PyInstaller") is None:
        parser.error("缺少构建依赖，请经授权在项目 .venv 安装 requirements-build.txt。")
    nsis = find_nsis(args.makensis)
    installer_source = (ROOT / "installer.nsi").read_text(encoding="utf-8")
    if "SetOverwrite on" not in installer_source or "InstallDirRegKey" not in installer_source:
        raise RuntimeError("NSIS 必须支持原安装目录覆盖，以匹配内嵌静默更新。")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    work = ROOT / "草稿" / "build" / stamp
    candidate = work / "candidate"
    candidate.mkdir(parents=True)
    version_file = work / "windows-version.txt"
    numeric = tuple(int(p) for p in __version__.split(".")) + (0,)
    version_file.write_text(
        "VSVersionInfo(ffi=FixedFileInfo(filevers=" + repr(numeric) + ", prodvers=" + repr(numeric)
        + ", mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)), "
        + "kids=[StringFileInfo([StringTable('040904B0', ["
        + ",".join(f"StringStruct({key!r}, {value!r})" for key, value in {
            "ProductName": "DataOmni", "FileDescription": "智数全析 DataOmni",
            "FileVersion": __version__, "ProductVersion": __version__,
            "OriginalFilename": "DataOmni.exe", "LegalCopyright": "DataOmni contributors"}.items())
        + "])]), VarFileInfo([VarStruct('Translation', [1033,1200])])])", encoding="utf-8")
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(ROOT / "草稿" / "build" / "pyinstaller-cache"))
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--noconsole",
         "--name", "DataOmni", "--distpath", candidate, "--workpath", work / "work",
         "--specpath", work, "--version-file", version_file,
         "--paths", ROOT,
         "--additional-hooks-dir", ROOT / "tools" / "build_hooks",
         "--icon", ROOT / "assets" / "DataOmni.ico",
         *asset_data_arguments(),
         "--collect-data", "docx", "--collect-data", "wordcloud",
         "--collect-data", "certifi",
         "--hidden-import", "missingno",
         "--hidden-import", "mlxtend",
         "--hidden-import", "mlxtend.frequent_patterns",
         "--hidden-import", "src.core.model_trainer",
         "--hidden-import", "seaborn",
         "--exclude-module", "pytest", "--exclude-module", "IPython",
         "--exclude-module", "notebook", "--exclude-module", "jupyterlab",
         "--hidden-import", "joblib",
         "--hidden-import", "plotly",
         "--hidden-import", "snownlp",
         "--hidden-import", "mpl_toolkits.mplot3d",
         "--hidden-import", "sqlalchemy.dialects.sqlite.pysqlite",
         "--hidden-import", "sqlalchemy.dialects.mysql.pymysql",
         "--hidden-import", "pymysql", "--collect-submodules", "pymysql",
         "--copy-metadata", "SQLAlchemy", "--copy-metadata", "PyMySQL",
         "--hidden-import", "cryptography.hazmat.primitives.asymmetric.rsa",
         "--hidden-import", "openpyxl",
         "--hidden-import", "xlrd", "--hidden-import", "sklearn.utils._cython_blas",
         "--hidden-import", "matplotlib.backends.backend_svg",
         "--hidden-import", "matplotlib.backends.backend_pdf",
         ROOT / "src" / "ui" / "main_gui.py"], env=env)
    exe = candidate / "DataOmni.exe"
    smoke_exe(exe, work / "isolated-smoke")
    (candidate / "DataOmni.exe.sha256").write_text(f"{sha256(exe)}  DataOmni.exe\n", encoding="utf-8")
    (candidate / "update.json").write_text(json.dumps(manifest(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    run([nsis, "/INPUTCHARSET", "UTF8", f"/DAPP_VERSION={__version__}", f"/DEXE_FILE={exe}",
         f"/DOUTPUT_FILE={candidate / 'DataOmni-Setup.exe'}", ROOT / "installer.nsi"])
    validate_release(candidate)
    backup = promote(candidate) if args.publish else None
    final = ROOT / "release" if args.publish else candidate
    evidence = {"version": __version__, "output": str(final), "previous_release_backup": str(backup) if backup else None,
                "artifacts": [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)} for p in sorted(final.iterdir())]}
    (work / "build-result.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
