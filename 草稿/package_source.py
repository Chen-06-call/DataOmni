"""第二阶段源码归档与可复算校验；不引入版本/安装包体系。"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
release = ROOT / "release"
release.mkdir(exist_ok=True)

check = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True)
if check.returncode:
    raise RuntimeError(check.stdout + check.stderr)
frozen = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
(ROOT / "requirements-lock.txt").write_text(frozen, encoding="utf-8")

runner = ("import tempfile, unittest; from pathlib import Path; "
          "root=Path('草稿/tmp').resolve(); root.mkdir(exist_ok=True); "
          "class_src='class FixedTemp:\\n def __init__(self,*a,**k): self.name=str(root); self.clean()\\n def clean(self):\\n  for p in root.iterdir():\\n   if p.is_file(): p.unlink()\\n def cleanup(self): self.clean()\\n def __enter__(self): return self.name\\n def __exit__(self,*a): self.clean()'; "
          "exec(class_src); tempfile.TemporaryDirectory=FixedTemp; "
          "suite=unittest.defaultTestLoader.discover('草稿', pattern='test_*.py'); "
          "raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())")
test = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", runner],
                      cwd=ROOT, capture_output=True, encoding="utf-8")
(release / "validation" / "core-tests.txt").write_text(test.stdout + test.stderr, encoding="utf-8")
if test.returncode:
    raise RuntimeError("业务测试失败，停止归档。")
gui = json.loads((release / "validation" / "gui_results.json").read_text(encoding="utf-8"))
if gui["count"] != 13 or gui["callback_errors"]:
    raise RuntimeError("GUI 验证记录不完整。")

top = ["file_converter.py", "data_cleaner.py", "chart_generator.py", "data_session.py",
       "model_trainer.py", "model_gui.py", "main_gui.py",
       "start_dataomni.bat", "requirements.txt", "requirements-lock.txt", "README.md", "DELIVERY.md", "MERGED-DESIGN.md"]
files = [ROOT / name for name in top]
for folder in ("examples", "草稿", "release/validation"):
    for current, directories, names in os.walk(ROOT / folder):
        directories[:] = [name for name in directories
                          if name != "__pycache__" and not name.startswith("tmp")]
        files.extend(Path(current) / name for name in names)
for path in files:
    if path.suffix == ".py":
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
archive = release / "DataOmni-stage2-source.zip"
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(files):
        z.write(p, p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert all(name in z.namelist() for name in ("main_gui.py", "model_gui.py", "model_trainer.py",
                                                  "examples/iris.csv", "草稿/test_model_trainer.py"))
    assert all(not any(part in name.split("/") for part in (".venv", ".idea", ".git")) for name in z.namelist())
sha = hashlib.sha256(archive.read_bytes()).hexdigest()
(release / (archive.name + ".sha256")).write_text(f"{sha}  {archive.name}\n", encoding="ascii")
manifest = {"artifact": archive.name, "type": "Python source archive; not an EXE",
            "version": None, "version_reason": "No existing version source or build process in initial project",
            "date": __import__("datetime").date.today().isoformat(),
            "size_bytes": archive.stat().st_size, "sha256": sha,
            "core_tests": int(re.search(r"Ran (\d+) tests", test.stdout + test.stderr).group(1)),
            "gui_checks": gui["count"], "pip_check": check.stdout.strip(),
            "members": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}}
(release / "artifact-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in manifest.items() if k != "members"}, ensure_ascii=False, indent=2))
