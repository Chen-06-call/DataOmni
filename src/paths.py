"""统一源码与 PyInstaller 单文件资源路径，不依赖调用时的工作目录。"""
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
ASSETS_DIR = RESOURCE_ROOT / "assets"
EXAMPLES_DIR = ASSETS_DIR / "examples"
DICTIONARY_PATH = ASSETS_DIR / "stardict.db"
WORDCLOUD_FONT = ASSETS_DIR / "fonts" / "NotoSansSC-Regular.ttf"
