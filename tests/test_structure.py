"""目录迁移边界：无根目录业务副本、包导入和资源/构建入口一致。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import importlib
import pkgutil
import unittest

import src
from src.paths import ASSETS_DIR, EXAMPLES_DIR, PROJECT_ROOT


class StructureTests(unittest.TestCase):
    def test_packages_import_and_no_legacy_root_modules(self):
        modules = [module.name for module in pkgutil.walk_packages(src.__path__, "src.")]
        for name in modules:
            importlib.import_module(name)
        self.assertTrue(modules)
        self.assertFalse((PROJECT_ROOT / "main_gui.py").exists())
        self.assertFalse((PROJECT_ROOT / "data_cleaner.py").exists())
        self.assertFalse((PROJECT_ROOT / "stardict.db").exists())

    def test_resources_and_documents(self):
        self.assertEqual(ASSETS_DIR, PROJECT_ROOT / "assets")
        self.assertFalse((ASSETS_DIR / "stardict.db").exists())
        self.assertTrue((EXAMPLES_DIR / "iris.csv").is_file())
        self.assertTrue((ASSETS_DIR / "DataOmni.ico").is_file())
        for name in ("README.md", "CHANGELOG.md", "DELIVERY.md"):
            self.assertTrue((PROJECT_ROOT / "docs" / name).is_file())
            self.assertFalse((PROJECT_ROOT / name).exists())

    def test_launcher_and_build_share_entry_and_assets(self):
        launcher = (PROJECT_ROOT / "start_dataomni.bat").read_text(encoding="utf-8")
        self.assertIn("src\\ui\\main_gui.py", launcher)
        build = (PROJECT_ROOT / "build.py").read_text(encoding="utf-8")
        self.assertIn('ROOT / "src" / "ui" / "main_gui.py"', build)
        self.assertIn("asset_data_arguments()", build)
        self.assertIn('"--paths", ROOT', build)


if __name__ == "__main__":
    unittest.main(verbosity=2)
