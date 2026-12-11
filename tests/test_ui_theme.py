import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import unittest
from pathlib import Path
import shutil
import uuid

from src.ui.ui_theme import DEFAULT_THEME, THEMES, load_theme, save_theme


class ThemePreferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_root = Path(__file__).resolve().parent / f".theme-test-{uuid.uuid4().hex}"
        self.temp_root.mkdir()

    def tearDown(self):
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def test_all_four_theme_palettes_have_required_roles(self):
        self.assertEqual(set(THEMES), {"ibm_light", "ibm_dark", "warm_light", "warm_dark"})
        for palette in THEMES.values():
            for key in ("brand", "canvas", "surface", "border", "ink", "muted", "error", "success"):
                self.assertRegex(palette[key], r"^#[0-9a-fA-F]{6}$")
            self.assertEqual(palette["brand"], "#0f62fe")

    def test_load_missing_or_invalid_config_uses_default(self):
        path = self.temp_root / "preferences.json"
        self.assertEqual(load_theme(path), DEFAULT_THEME)
        path.write_text("not json", encoding="utf-8")
        self.assertEqual(load_theme(path), DEFAULT_THEME)
        path.write_text('{"theme":"not-a-theme"}', encoding="utf-8")
        self.assertEqual(load_theme(path), DEFAULT_THEME)

    def test_saved_theme_round_trips(self):
        path = self.temp_root / "nested" / "preferences.json"
        save_theme("warm_dark", path)
        self.assertEqual(load_theme(path), "warm_dark")

    def test_unknown_theme_cannot_be_saved(self):
        with self.assertRaises(ValueError):
            save_theme("not-a-theme", Path("unused.json"))


if __name__ == "__main__":
    unittest.main()
