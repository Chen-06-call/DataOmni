import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import unittest
from pathlib import Path
import shutil
import uuid

from src.ui.ui_theme import DEFAULT_LAYOUT, DEFAULT_THEME, LAYOUTS, THEMES, load_layout, load_preferences, load_theme, save_preferences, save_theme


class ThemePreferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_root = Path(__file__).resolve().parent / f".theme-test-{uuid.uuid4().hex}"
        self.temp_root.mkdir()

    def tearDown(self):
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def test_all_six_theme_palettes_have_required_roles(self):
        # 1.13.0 规范：6 套主题（4 亮 2 深），每套必须带完整角色色与派生状态色。
        self.assertEqual(set(THEMES), {"ibm_light", "mist_blue", "warm_light", "iris_white", "ibm_dark", "warm_dark"})
        required = ("brand", "accent", "canvas", "surface", "surface_alt", "border", "ink", "muted",
                    "subtle", "disabled", "selection_fg", "error", "success", "warning",
                    "workspace", "toolbar", "status", "table_header", "panel_border", "zebra")
        for key, palette in THEMES.items():
            for role in required:
                self.assertRegex(palette[role], r"^#[0-9a-fA-F]{6}$", f"{key}.{role} 缺失或非法")
            self.assertIsInstance(palette["chart_colors"], (list, tuple))
            self.assertGreaterEqual(len(palette["chart_colors"]), 4)
            for color in palette["chart_colors"]:
                self.assertRegex(color, r"^#[0-9a-fA-F]{6}$")
        # 深色主题带 elevated 表面层级且标记 dark；亮色主题不标记。
        for key in ("ibm_dark", "warm_dark"):
            self.assertTrue(THEMES[key]["dark"], key)
            self.assertNotEqual(THEMES[key]["surface_alt"], THEMES[key]["surface"])
        for key in ("ibm_light", "mist_blue", "warm_light", "iris_white"):
            self.assertFalse(THEMES[key]["dark"], key)

    def test_theme_specs_match_v113_color_targets(self):
        # 六套规范色的底色/品牌色抽查，防止回退到旧 IBM 蓝。
        targets = {
            "ibm_light": ("#F5F7F6", "#087F6D"),
            "mist_blue": ("#F3F6FA", "#245FC5"),
            "warm_light": ("#F6F3ED", "#865A2A"),
            "iris_white": ("#F6F5FA", "#6950B5"),
            "ibm_dark": ("#151A1D", "#59D5B3"),
            "warm_dark": ("#111827", "#88B4FF"),
        }
        for key, (canvas, brand) in targets.items():
            self.assertEqual(THEMES[key]["canvas"], canvas.lower(), key)
            self.assertEqual(THEMES[key]["brand"], brand.lower(), key)

    def test_layouts_cover_three_workbench_modes(self):
        self.assertEqual(LAYOUTS, {"A": "分析功能区", "B": "专注工作台", "C": "分析项目台"})
        self.assertEqual(DEFAULT_LAYOUT, "A")

    def test_load_missing_or_invalid_config_uses_default(self):
        path = self.temp_root / "preferences.json"
        self.assertEqual(load_theme(path), DEFAULT_THEME)
        self.assertEqual(load_layout(path), DEFAULT_LAYOUT)
        path.write_text("not json", encoding="utf-8")
        self.assertEqual(load_theme(path), DEFAULT_THEME)
        self.assertEqual(load_layout(path), DEFAULT_LAYOUT)
        path.write_text('{"theme":"not-a-theme","layout":"Z"}', encoding="utf-8")
        self.assertEqual(load_theme(path), DEFAULT_THEME)
        self.assertEqual(load_layout(path), DEFAULT_LAYOUT)

    def test_preferences_include_layout_and_keep_unknown_fields(self):
        path = self.temp_root / "preferences.json"
        path.write_text('{"theme":"iris_white","layout":"C","auto_restore":false,"custom_flag":1}',
                        encoding="utf-8")
        prefs = load_preferences(path)
        self.assertEqual(prefs["theme"], "iris_white")
        self.assertEqual(prefs["layout"], "C")
        self.assertFalse(prefs["auto_restore"])
        save_preferences("mist_blue", layout="B", auto_check_updates=False, path=path)
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["theme"], "mist_blue")
        self.assertEqual(data["layout"], "B")
        self.assertFalse(data["auto_check_updates"])
        self.assertEqual(data["custom_flag"], 1)

    def test_saved_theme_round_trips(self):
        path = self.temp_root / "nested" / "preferences.json"
        save_theme("warm_dark", path)
        self.assertEqual(load_theme(path), "warm_dark")
        self.assertEqual(load_layout(path), DEFAULT_LAYOUT)

    def test_save_theme_preserves_layout_and_layout_validates(self):
        path = self.temp_root / "preferences.json"
        save_theme("ibm_dark", path, layout="B")
        self.assertEqual(load_layout(path), "B")
        # save_theme 不传 layout 时保留已存布局。
        save_theme("warm_light", path)
        self.assertEqual(load_layout(path), "B")
        with self.assertRaises(ValueError):
            save_preferences("ibm_light", layout="Z", path=path)

    def test_unknown_theme_cannot_be_saved(self):
        with self.assertRaises(ValueError):
            save_theme("not-a-theme", Path("unused.json"))


if __name__ == "__main__":
    unittest.main()
