"""Standalone HTML needs Plotly.js/templates, not Jupyter widget/lab extensions."""
from PyInstaller.utils.hooks import collect_data_files,collect_submodules
datas=collect_data_files('plotly',includes=['package_data/plotly.min.js','package_data/templates/*.json','validators/**/*.json'])
hiddenimports=collect_submodules('plotly.validators')+['pandas','cmath']
