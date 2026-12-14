"""Python 3 inference resources only; do not ship training corpora or Python 2 models."""
from PyInstaller.utils.hooks import collect_data_files
datas=collect_data_files('snownlp',includes=['**/*.marshal.3','normal/*.txt'])
