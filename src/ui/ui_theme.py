"""DataOmni Tkinter 主题色板与本地偏好设置。"""
from __future__ import annotations

import json
import os
from pathlib import Path


# 保留旧配置键，升级后无需改写用户文件；显示名称与色板采用 1.13 规范。
# 每个主题提供：底色(canvas)/卡面(surface)/品牌色(brand)/强调色(accent)/边框/正文/弱化文字，
# 深色主题额外给出 elevated 表面层级(_raised)。亮色主题由混色生成 hover/pressed 等交互态。
THEME_SPECS = {
    "ibm_light": ("纸白青绿", "#F5F7F6", "#FFFFFF", "#087F6D", "#4263EB", "#D8E2DE", "#182923", "#52665D", None),
    "mist_blue": ("雾蓝办公", "#F3F6FA", "#FFFFFF", "#245FC5", "#147D92", "#D7E0EC", "#18263B", "#53657D", None),
    "warm_light": ("暖纸墨色", "#F6F3ED", "#FFFEFA", "#865A2A", "#397569", "#E1D8CA", "#302A23", "#6D6256", None),
    "iris_white": ("云白鸢尾", "#F6F5FA", "#FFFFFF", "#6950B5", "#247B82", "#E1DDED", "#292437", "#675E78", None),
    "ibm_dark": ("石墨青玉", "#151A1D", "#1D2529", "#59D5B3", "#8CB6FF", "#3B4A52", "#E8F0ED", "#A6B8B1", "#273238"),
    "warm_dark": ("午夜冰蓝", "#111827", "#192337", "#88B4FF", "#73D6DE", "#3B4D6B", "#EDF3FF", "#AABBD5", "#23314A"),
}


def _blend(first, second, ratio):
    """混色只用于控件状态，图表分类色不复用成功或失败语义。"""
    a = [int(first[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(second[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * (1 - ratio) + y * ratio):02X}" for x, y in zip(a, b))


THEMES = {}
for _key, (_label, _bg, _surface, _brand, _accent, _border, _ink, _muted, _raised) in THEME_SPECS.items():
    _dark = _raised is not None
    THEMES[_key] = dict(
        label=_label, canvas=_bg, surface=_surface, brand=_brand, accent=_accent,
        border=_border, ink=_ink, muted=_muted, dark=_dark,
        surface_alt=_raised or _blend(_surface, _brand, .08),
        hover=_blend(_brand, _ink, .12), pressed=_blend(_brand, _ink, .24),
        subtle=_muted, disabled=_border, selection_fg=_bg if _dark else "#FFFFFF",
        success="#73D9A6" if _dark else "#237849",
        warning="#F2C879" if _dark else "#8A5E13",
        error="#FF9DAB" if _dark else "#B33549",
        workspace=_blend(_bg, _surface, .25), toolbar=_surface, status=_blend(_bg, _brand, .04),
        table_header=_raised or _blend(_surface, _brand, .10), panel_border=_border,
        zebra=_blend(_surface, _brand, .025),
        chart_colors=("#6FA8F5", "#C49CE8", "#E4B971", "#79CED6", "#E99CC3", "#A3B4D9") if _dark else
                     ("#4263AB", "#8664B5", "#B38442", "#398D9C", "#B96A96", "#697DA8"),
    )

# Canonical hex casing matches Matplotlib's to_hex and existing theme consumers.
for _palette in THEMES.values():
    for _role, _value in tuple(_palette.items()):
        if isinstance(_value, str) and _value.startswith('#'):
            _palette[_role] = _value.lower()

DEFAULT_THEME = "ibm_light"
DEFAULT_DARK_THEME = "ibm_dark"

# 三套界面布局：A 分析功能区 / B 专注工作台 / C 分析项目台。布局与主题相互独立。
LAYOUTS = {"A": "分析功能区", "B": "专注工作台", "C": "分析项目台"}
DEFAULT_LAYOUT = "A"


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


def load_layout(path: str | Path | None = None) -> str:
    """读取已保存布局；缺失或非法值回退到默认布局 A。"""
    target = Path(path) if path is not None else preference_path()
    try:
        value = json.loads(target.read_text(encoding="utf-8")).get("layout")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_LAYOUT
    return value if isinstance(value, str) and value in LAYOUTS else DEFAULT_LAYOUT


def load_preferences(path=None):
    """旧配置缺字段时默认开启；坏类型不把字符串 false 当作真值。"""
    target = Path(path) if path is not None else preference_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    return {
        "theme": data.get("theme") if isinstance(data.get("theme"), str) and data.get("theme") in THEMES else DEFAULT_THEME,
        "layout": data.get("layout") if isinstance(data.get("layout"), str) and data.get("layout") in LAYOUTS else DEFAULT_LAYOUT,
        **{key: data.get(key) if isinstance(data.get(key), bool) else True
           for key in ("auto_check_updates", "notify_updates", "auto_restore")},
    }


def save_preferences(theme, *, auto_check_updates=True, notify_updates=True, auto_restore=None, layout=None, path=None):
    """原子合并配置，保留未知字段；旧主题保存接口不会重置更新开关。"""
    if theme not in THEMES:
        raise ValueError(f"未知主题：{theme}")
    if not all(isinstance(v, bool) for v in (auto_check_updates, notify_updates)):
        raise ValueError("更新开关必须是布尔值。")
    target = Path(path) if path is not None else preference_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data.update(theme=theme, auto_check_updates=auto_check_updates, notify_updates=notify_updates)
    if auto_restore is not None:
        if not isinstance(auto_restore, bool):
            raise ValueError('自动恢复开关必须是布尔值。')
        data['auto_restore'] = auto_restore
    if layout is not None:
        if layout not in LAYOUTS:
            raise ValueError("请选择有效布局。")
        data["layout"] = layout
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    return target


def save_theme(theme: str, path: str | Path | None = None, *, auto_check_updates=None, notify_updates=None, auto_restore=None, layout=None) -> Path:
    """原子保存主题设置，避免中断时留下半份配置。"""
    if theme not in THEMES:
        raise ValueError(f"未知主题：{theme}")
    preferences = load_preferences(path)
    return save_preferences(
        theme,
        auto_check_updates=preferences["auto_check_updates"] if auto_check_updates is None else auto_check_updates,
        notify_updates=preferences["notify_updates"] if notify_updates is None else notify_updates,
        auto_restore=preferences['auto_restore'] if auto_restore is None else auto_restore,
        layout=preferences["layout"] if layout is None else layout,
        path=path,
    )


def style_data_tables(style, colors, font, px):
    """表头分割、边框和横向留白统一使用主题 token，四主题即时同步。"""
    style.configure("Treeview", background=colors["canvas"], fieldbackground=colors["canvas"],
                    foreground=colors["ink"], rowheight=px(32), borderwidth=1, relief="solid",
                    bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"],
                    padding=(0, 0))
    style.layout("Treeview", [("Treeview.field", {"sticky": "nswe", "border": "1", "children": [
        ("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})]})])
    style.configure("Treeview.Heading", font=(font, -px(13), "bold"), background=colors["table_header"],
                    foreground=colors["ink"], padding=(px(14), px(9)), borderwidth=1, relief="flat",
                    bordercolor=colors["border"], lightcolor=colors["border"], darkcolor=colors["border"])
    style.map("Treeview.Heading", background=[("active", colors["surface_alt"])])
    style.map("Treeview", background=[("selected", colors["brand"])],
              foreground=[("selected", colors["selection_fg"])])


def style_modern_components(style, colors, px, root):
    """Nine-slice rounded skins are local Pillow images, scaled once in logical pixels."""
    from PIL import Image, ImageDraw, ImageTk
    cache=getattr(root,'_modern_skin_cache',{})
    root._modern_skin_cache=cache
    key=(colors['canvas'],px(100))
    if key not in cache:
        entries={};images=[]
        def skin(name,bg,border=None,radius=5):
            width,height=px(128),px(128 if name=='Panel' else 24);factor=3
            img=Image.new('RGBA',(width*factor,height*factor))
            d=ImageDraw.Draw(img)
            d.rounded_rectangle((0,0,width*factor-1,height*factor-1),radius=px(radius)*factor,fill=bg,outline=border,width=max(1,factor))
            photo=ImageTk.PhotoImage(img.resize((width,height),Image.Resampling.LANCZOS),master=root);images.append(photo);return photo
        for index,name in enumerate(('TButton','Secondary.TButton','Primary.TButton','Danger.TButton','Icon.TButton','Model.TButton','Model.Primary.TButton','Compact.TButton','Nav.TButton','NavSelected.TButton','Rail.TButton','RailSelected.TButton','Field.TButton')):
            primary=name in ('Primary.TButton','Model.Primary.TButton')
            selected=name in ('NavSelected.TButton','RailSelected.TButton')
            bg=colors['brand'] if primary else colors['surface_alt'] if selected else colors['surface']
            hover=colors['hover'] if primary else colors['surface_alt']
            normal=skin(name,bg,colors['border'] if name=='Field.TButton' else None)
            active=skin(name,hover);disabled=skin(name,colors['canvas']);focus=skin(name,bg,colors['brand'])
            element=f'Modern{len(cache)}_{index}.border'
            style.element_create(element,'image',normal,('disabled',disabled),('pressed',active),('active',active),('focus',focus),border=px(6),width=1,height=1,sticky='nswe')
            entries[name]=element
        panel=skin('Panel',colors['surface'],colors['border'],radius=8)
        element=f'Modern{len(cache)}.panel';style.element_create(element,'image',panel,border=px(9),width=1,height=1,sticky='nswe')
        entries['Panel.TFrame']=element
        cache[key]=(entries,images)
    entries,_=cache[key]
    for name,element in entries.items():
        if name!='Panel.TFrame':
            compact=name in ('Model.TButton','Model.Primary.TButton','Compact.TButton','Rail.TButton','RailSelected.TButton','Field.TButton')
            style.configure(name,padding=(px(6 if compact else 10),px(0 if compact else 2)))
        if name=='Panel.TFrame':style.layout(name,[(element,{'sticky':'nswe'})]);continue
        style.layout(name,[(element,{'sticky':'nswe','children':[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
