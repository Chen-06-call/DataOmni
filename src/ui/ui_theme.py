"""DataOmni Tkinter 主题色板与本地偏好设置。"""
from __future__ import annotations

import json
import os
from pathlib import Path


THEMES = {
    "ibm_light": {
        "label": "IBM 蓝系 · 浅色",
        "brand": "#0f62fe", "hover": "#0050e6", "pressed": "#002d9c",
        "canvas": "#ffffff", "surface": "#f4f4f4", "surface_alt": "#e0e0e0",
        "border": "#e0e0e0", "ink": "#161616", "muted": "#525252",
        "subtle": "#8c8c8c", "disabled": "#e0e0e0", "selection_fg": "#ffffff",
        "success": "#24a148", "warning": "#f1c21b", "error": "#da1e28",
    },
    "ibm_dark": {
        "label": "IBM 蓝系 · 深色",
        "brand": "#0f62fe", "hover": "#4589ff", "pressed": "#0043ce",
        "canvas": "#161616", "surface": "#262626", "surface_alt": "#393939",
        "border": "#525252", "ink": "#f4f4f4", "muted": "#c6c6c6",
        "subtle": "#a8a8a8", "disabled": "#393939", "selection_fg": "#ffffff",
        "success": "#42be65", "warning": "#f1c21b", "error": "#ff8389",
    },
    "warm_light": {
        "label": "暖白 · 浅色",
        "brand": "#0f62fe", "hover": "#0050e6", "pressed": "#002d9c",
        "canvas": "#fbf9f4", "surface": "#f2efe8", "surface_alt": "#e5e0d6",
        "border": "#ddd7cb", "ink": "#242321", "muted": "#5f5b54",
        "subtle": "#858077", "disabled": "#e5e0d6", "selection_fg": "#ffffff",
        "success": "#24a148", "warning": "#9a6700", "error": "#da1e28",
    },
    "warm_dark": {
        "label": "暖白 · 深色",
        "brand": "#0f62fe", "hover": "#4589ff", "pressed": "#0043ce",
        "canvas": "#211f1b", "surface": "#302d27", "surface_alt": "#403c35",
        "border": "#575147", "ink": "#f4f0e8", "muted": "#d0c9bc",
        "subtle": "#aaa294", "disabled": "#403c35", "selection_fg": "#ffffff",
        "success": "#42be65", "warning": "#f1c21b", "error": "#ff8389",
    },
}

DEFAULT_THEME = "ibm_light"

# 独立表面层级保留 canvas/surface 的旧含义，避免图表和隔行色随布局改造漂移。
for _key, _levels in {
    "ibm_light": ("#e9edf4", "#dde5f1", "#d2deef", "#cbd8eb", "#aabbd1"),
    "ibm_dark": ("#0b1019", "#1e2b40", "#18263b", "#30435d", "#526781"),
    "warm_light": ("#ece5d8", "#e5dbc9", "#ddd0b9", "#e1d2b9", "#bca98c"),
    "warm_dark": ("#15120e", "#3a3024", "#32291f", "#4c3c2a", "#736047"),
}.items():
    THEMES[_key].update(zip(("workspace", "toolbar", "status", "table_header", "panel_border"), _levels))


def preference_path() -> Path:
    """返回当前用户配置目录中的主题偏好路径。"""
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / "DataOmni" / "preferences.json"
    return Path.home() / ".config" / "DataOmni" / "preferences.json"


def load_theme(path: str | Path | None = None) -> str:
    """读取已保存主题；旧配置、损坏配置和未知值均安全回退。"""
    target = Path(path) if path is not None else preference_path()
    try:
        value = json.loads(target.read_text(encoding="utf-8")).get("theme")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_THEME
    return value if isinstance(value, str) and value in THEMES else DEFAULT_THEME


def load_preferences(path=None):
    """旧配置缺字段时默认开启；坏类型不把字符串 false 当作真值。"""
    target = Path(path) if path is not None else preference_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict): data = {}
    except (OSError, ValueError):
        data = {}
    return {"theme": data.get("theme") if isinstance(data.get("theme"), str) and data.get("theme") in THEMES else DEFAULT_THEME,
            **{key: data.get(key) if isinstance(data.get(key), bool) else True
               for key in ("auto_check_updates", "notify_updates", "auto_restore")}}


def save_preferences(theme, *, auto_check_updates=True, notify_updates=True, auto_restore=None, path=None):
    """原子合并配置，保留未知字段；旧主题保存接口不会重置更新开关。"""
    if theme not in THEMES: raise ValueError(f"未知主题：{theme}")
    if not all(isinstance(v, bool) for v in (auto_check_updates, notify_updates)):
        raise ValueError("更新开关必须是布尔值。")
    target = Path(path) if path is not None else preference_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict): data = {}
    except (OSError, ValueError): data = {}
    data.update(theme=theme, auto_check_updates=auto_check_updates, notify_updates=notify_updates)
    if auto_restore is not None:
        if not isinstance(auto_restore,bool):raise ValueError('自动恢复开关必须是布尔值。')
        data['auto_restore']=auto_restore
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    return target


def save_theme(theme: str, path: str | Path | None = None, *, auto_check_updates=None, notify_updates=None, auto_restore=None) -> Path:
    """原子保存主题设置，避免中断时留下半份配置。"""
    if theme not in THEMES:
        raise ValueError(f"未知主题：{theme}")
    preferences = load_preferences(path)
    return save_preferences(theme, auto_check_updates=preferences["auto_check_updates"] if auto_check_updates is None else auto_check_updates,
                            notify_updates=preferences["notify_updates"] if notify_updates is None else notify_updates,
                            auto_restore=preferences['auto_restore'] if auto_restore is None else auto_restore,path=path)
def style_data_tables(style, colors, font, px):
    """表头分割、边框和横向留白统一使用主题 token，四主题即时同步。"""
    style.configure("Treeview", background=colors["canvas"], fieldbackground=colors["canvas"],
                    foreground=colors["ink"], rowheight=px(34), borderwidth=1, relief="solid",
                    bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"],
                    padding=(0, 0))
    style.layout("Treeview", [("Treeview.field", {"sticky": "nswe", "border": "1", "children": [
        ("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})]})])
    style.configure("Treeview.Heading", font=(font, -px(13), "bold"), background=colors["table_header"],
                    foreground=colors["ink"], padding=(px(14), px(9)), borderwidth=1, relief="raised",
                    bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"])
    style.map("Treeview.Heading", background=[("active", colors["surface_alt"])])
    style.map("Treeview", background=[("selected", colors["brand"])],
              foreground=[("selected", colors["selection_fg"])])

