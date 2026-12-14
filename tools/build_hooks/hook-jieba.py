"""Standard jieba segmentation uses dict/finalseg; LAC training assets are unused."""
from PyInstaller.utils.hooks import collect_data_files
datas=collect_data_files('jieba',includes=['dict.txt','analyse/idf.txt','finalseg/*','posseg/*'],excludes=['**/__pycache__/**','**/*.py','**/*.pyc'])
