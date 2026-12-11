# 智数全析 DataOmni

正式版本 **0.1.0**：数据导入、清洗、可视化、智能建模与辅助优化的 Python / Tkinter 桌面应用，整合高 DPI、自适应 Grid、图标工具栏与现代扁平设计。所有分析业务处理在本地完成；启动时另有后台更新检查，联网失败不影响操作。功能包含回归、分类、聚类、结果导出、质量对比、清洗撤销、操作日志和图表高清导出。

## 启动

Windows 64 位用户可直接运行 `release/DataOmni.exe`，无需安装 Python；或运行 `release/DataOmni-Setup.exe`，按向导安装至当前用户目录。安装包提供开始菜单、桌面快捷方式和卸载入口。程序不会自动保存当前数据会话，退出前请导出数据；卸载不删除主题配置或用户分析文件。

当前项目 `.venv` 已安装所需依赖。Windows 双击 `start_dataomni.bat`，或在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B main_gui.py
```

PyCharm 选择现有解释器 `.venv\Scripts\python.exe`，运行 `main_gui.py`。默认窗口 1280×840、最低 1040×700 均为 100% 缩放时的逻辑尺寸，Windows 高 DPI 下按系统倍率放大。左侧操作区固定宽度，可用滚轮或滚动条查看；右侧表格列和图表画布随窗口伸展。

本次深度现代化请从上述源码入口体验：图标工具栏、中文悬停/键盘焦点提示、扁平页签与表格、内容列宽和空状态、DPI 适配及专属软件图标均已接入。顶部图标依次是打开文件、TXT 转换、示例、设置；数据摘要右侧依次是撤销、恢复、导出。左侧主操作保留文字。

0.1.0 已将深度现代化界面重新打包至 `release/`，版本、EXE/安装包图标、SHA 与更新清单同步。界面设计过程和缩放截图见 [界面现代化报告](UI_MODERNIZATION_REPORT.md)；该报告中的“未替换正式版”描述仅适用于前一轮界面开发。当前产物与验证见 [0.1.0 交付报告](RELEASE_DELIVERY_0.1.0.md)。本地发布不代表 GitHub 已上传。

新机器需 Python 3.13（含 Tkinter），创建项目虚拟环境后安装依赖。`requirements-lock.txt` 包含本机验证过的 scikit-learn 及精确依赖版本；不要把另一台机器的 `.venv` 直接复制使用。

界面默认使用 IBM 蓝系浅色主题。点击顶部「设置」可即时预览 IBM 浅色/深色、暖白浅色/深色四套主题；「取消」回滚预览，「保存」写入用户配置并在下次启动继续使用。左侧 Notebook 按数据导入、TXT 转换、数据清洗、可视化分组，右侧按数据预览、智能建模、辅助优化分组；窗口最低 1040×700，右侧表格和图表区随窗口伸缩。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -X utf8 -B main_gui.py
```

## 零代码操作流程

1. 点击「体验鸢尾花示例」或「打开 CSV / Excel」。Excel 会先列出工作表，选择后导入；支持 CSV、XLSX、XLS。导入成功才替换当前数据。
2. 「数据预览」只展示前 10 行；「字段与缺失」展示所有字段的类型、缺失数、缺失率、唯一值数量。顶部总行数、字段数、缺失比例始终统计完整数据。
3. 左侧选择目标字段，可用 Ctrl/Shift 多选、「全选字段」或「仅选数值」。均值、中位数、异常值处理与归一化要求所选列均为数值，错误选择会说明原因并保留现有数据。
4. 选择缺失值处理策略后点击「处理缺失值」。自定义值在文本字段中保持文本，在数值字段中解析为有限数值；全部缺失列不能计算均值、中位数或众数，请改用自定义填充。
5. 异常值支持 3σ 原则、箱线图法；「识别异常值」只统计、不修改。「处理异常值」支持删除任意所选列异常的整行，或使用该列正常样本的中位数替换。缺失值不判为异常。
6. 「整行重复值一键去重」检查整行，与目标字段选择无关。归一化、独热编码、标签编码作用于所选字段。归一化映射到 [0,1]，常数列非缺失值变为 0；独热编码将缺失作为单独类别；标签编码按首次出现顺序从 0 编号、缺失为 -1，映射记录于「操作记录」。
7. 向下滚动左侧，选择图表类型及 X 字段，散点图额外选择 Y 字段，点击「生成图表」。分类饼图/柱状图按类别频数统计；直方图、箱线图、散点图要求数值字段。生成后可预览、缩放并保存 PNG、JPEG 或 SVG；可设置 72–1200 DPI，也可复制当前图表到 Windows 剪贴板。
8. 清洗后原图会失效，请重新绘图。「撤销上一步」仅保存一步；「恢复导入数据」恢复本次导入快照，也可以撤销。重新导入会重置历史。退出前用「导出当前数据」保存 CSV 或 XLSX；会话不自动持久化。

## TXT 转 CSV / Excel

点击「TXT 转换」→选择文件→设置编码、分隔符、表头行、数据起始行→「预览前 10 行」。预览成功后才可「转换并导出 CSV / XLSX」或「确认并导入完整数据」。转换导出后仍可直接确认进入清洗绘图。

- 自动编码支持 UTF-8 / UTF-8 BOM、UTF-16、GBK/GB18030，并使用 chardet 辅助判断。ANSI 不是唯一编码：中文 Windows 常用 GBK，西文常用 cp1252；自动判断有歧义时手动选择。
- 自动分隔符支持逗号、制表符、空格、分号、竖线，也支持手动填写单个字符；自定义 `\t` 表示制表符。空格按连续空白拆分，不适合带引号且值内含空格的复杂格式，请改用逗号/制表符。
- 行号按物理文本行，从 **1** 开始。例：第 1 行说明、第 2 行字段、第 3 行单位、第 4 行起数据，应设置表头行 2、数据起始行 4。
- 无表头时勾选「无表头」，并将数据起始行设为实际首行（通常 1）；自动生成 `字段_1` 等名称。
- 改参数或源文件变化后须重新预览。导出、确认会重新解析全部数据，不会只处理预览的 10 行。额外列或坏行会报错，缺少的单元格按缺失值读取。
- CSV 输出 UTF-8 BOM，便于 Excel 打开；XLSX 使用 openpyxl，XLS 只读不写。CSV 不携带原始类型元数据，重新打开时 Pandas 会重新推断类型。

## 模块与接口

| 文件 | 职责与主要接口 |
|---|---|
| `file_converter.py` | `read_file`、`read_text`、`convert_txt`、`export_data`、`excel_sheets`、`summarize_data` |
| `data_cleaner.py` | `handle_missing`、`detect_outliers`、`handle_outliers`、`remove_duplicates`、`normalize_data`、`one_hot_encode`、`label_encode` |
| `chart_generator.py` | `generate_chart` 返回 Matplotlib Figure，`save_chart` 保存图片 |
| `data_session.py` | 当前 DataFrame、原始快照、一步撤销、操作文字 |
| `model_trainer.py` | 独立的回归、分类、聚类训练，评估图表及结果导出 |
| `model_gui.py` | 智能建模控件、异步训练和结果预览/导出 |
| `main_gui.py` | Tkinter 布局、输入校验、按钮绑定、后台任务结果提交 |
| `version.py` | 唯一版本来源、发布日期、说明与下载地址 |
| `updater.py` | 标准库后台更新检查、清单校验、主线程结果通知 |
| `build.py` / `installer.nsi` | PyInstaller 单文件构建、NSIS 当前用户安装包及四件套校验 |
| `frozen_smoke.py` | 隔离环境下源码与 EXE 共用的离线功能验收 |
| `ui_widgets.py` | DPI 感知、图标、Tooltip 及 Grid 行列辅助，仅作用于界面 |
| `DataOmni.ico` / `assets/DataOmni.png` | 软件专属多尺寸图标及品牌源图 |
| `tools/generate_icon.py` / `tools/inspect_modern_ui.py` | 图标生成、真实 Tk 截图与缩放布局记录 |

清洗函数成功返回新 DataFrame，不修改输入；`label_encode` 返回 `(DataFrame, mapping)`；异常识别返回逐单元格布尔 DataFrame。业务函数不读取 GUI 状态、没有固定数据集字段，可由第二阶段建模模块直接复用。

```python
from file_converter import read_file, export_data
from data_cleaner import handle_missing, normalize_data
from chart_generator import generate_chart, save_chart

df = read_file("my_data.xlsx", sheet_name=0)
df = handle_missing(df, "median", columns=["收入"])
df = normalize_data(df, columns=["收入"])
fig = generate_chart(df, "hist", x="收入")
save_chart(fig, "收入分布.png")
export_data(df, "cleaned.xlsx")
```

`read_text`/`convert_txt` 的关键参数：`delimiter=None` 自动、`encoding=None` 自动、`header_row=1`、`data_start_row=None` 紧随表头、`nrows=None` 完整读取。

## 示例与验证

`examples/iris.csv` 是 [UCI Iris 官方公开数据](https://archive.ics.uci.edu/dataset/53/iris)，150 行、5 列，作者 R. A. Fisher；仅将表头翻译成中文并转为 UTF-8 BOM CSV。来源、下载日期、原始 SHA-256 见 `examples/iris.source.json`。课程演示使用请保留来源与 CC BY 4.0 署名。

```powershell
# 完整离线验收（含真实 Tk 窗口）；生成文件均在草稿/release-validation/
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
# 只运行独立建模测试，不弹出 Tk 窗口
.\.venv\Scripts\python.exe -X utf8 -B tests\test_stage2.py
```

### 智能建模

1. 先在「数据预览」页导入或清洗数据，再切换到「智能建模」。建模直接使用会话中的当前 DataFrame；再次导入或执行清洗后，旧结果会清除。
2. 回归选择数值目标字段及特征，算法可选线性回归或随机森林回归；分类可选逻辑回归或随机森林分类。训练/测试比例指测试集百分比，允许 5%–50%。数值和类别特征会分别填补缺失、缩放或独热编码，预处理只在训练集拟合。
3. 分类目标按首次出现顺序自动编码；二分类 ROC 以编码 1 为正类，具体标签写在说明中。精确率、召回率和 F1 使用 weighted 平均；多分类 ROC 使用 OvR 曲线并展示有正负样本类别的宏平均 AUC，测试集类别不足时会在备注中解释无法计算的指标。
4. 聚类选择数值特征并设置 K；全部特征缺失的行会跳过，其余缺失值用中位数填补并标准化。支持二维特征直接展示或多特征 PCA 降维，提供轮廓系数、各簇样本数及肘部法则图。轮廓系数最多使用固定种子抽样 2000 行；抽样未覆盖足够簇时标记不可计算，聚类标签仍有效。
5. 运行后可切换预览配套图表；「导出评估结果」和「导出预测 / 聚类结果」支持 CSV/XLSX。先选择 PNG/JPG/SVG 格式，再点「保存全部图表」选择目录。监督预测仅包括留出的测试集行；导出含任务、算法、当前行号及指标说明。

模型接口可脱离 GUI 使用：`train_regression`、`train_classification`、`train_clustering` 均接收 DataFrame 和字段名，返回 `ModelResult`；`export_metrics`、`export_predictions`、`export_figures` 可独立导出。

### 辅助优化

1. 清洗或编码后切换到「辅助优化」页，可查看当前数据与导入快照的行数、列数、缺失值、缺失行、重复值和完整率对比。
2. 每次清洗提交前会保存一份快照；点击顶部「撤销上一步」只恢复最近一步。没有可撤销快照时会提示，不会修改数据。
3. 操作记录包含时间、操作类型、字段、参数及清洗前后关键指标，可在辅助优化页导出 CSV 或 TXT。建模评估结果沿用「导出评估结果」接口，避免产生第二套格式。
4. 生成基础图表后，可设置标题、X/Y 轴名称、配色方案；输入变化会自动刷新预览。设置导出 DPI（72–1200）后，可将当前单图保存为 PNG、JPG 或 SVG。
5. 「复制图表到剪贴板」在 Windows 上写入位图剪贴板；其他平台会给出明确失败提示，不影响图表保存。

基础回归包含 8 项第一阶段业务测试、13 项独立建模测试、3 项第三阶段辅助函数测试、8 项真实 Tk GUI 测试；另有主题、更新和发布测试。使用 Scikit-learn 内置公开 Iris、Diabetes、Breast Cancer 数据，离线覆盖五种算法、二分类/多分类 ROC、混合类别特征、缺失数据、训练集预处理隔离、质量对比、撤销、日志 CSV/TXT、450 DPI PNG/JPG/SVG 及错误提示。测试源码现统一位于 `tests/`，输出位于 `草稿/release-validation/`；不向 release 写测试文件。GUI 文件对话框由自动化替换返回值；宽屏、窄屏、最小尺寸界面截图保留在 `草稿/screenshots/ui_refresh_*.png`。

## 打包与更新

当前产物、哈希与启动验证见 [0.1.0 交付报告](RELEASE_DELIVERY_0.1.0.md)。历史安装/卸载验证保留在 [0.0.0 交付报告](RELEASE_DELIVERY_0.0.0.md)。

`version.py` 是唯一运行版本来源。下次发版时更新其中的版本、日期与说明，并同步 `CHANGELOG.md`；构建脚本会自动写入 EXE/安装包 Windows 文件属性、SHA-256 和更新清单。

构建环境为 Python 3.13、项目 `.venv`、`requirements-lock.txt` 运行依赖、`requirements-build.txt` 构建依赖及已安装的 NSIS。PyInstaller 仅用于构建，程序运行不需要它。脚本不自动联网安装工具；首次安装构建依赖需经授权。

PyInstaller 使用 `--icon DataOmni.ico`，并将 ICO 与 assets 目录放入单文件资源；安装包同步使用该图标。修改图标后可用 `tools/generate_icon.py` 重生成，无需新增图形依赖（Pillow 已由现有绘图依赖提供）。

```powershell
# 先运行 tests 中的全部回归，再构建。编译器不在 PATH 时显式指定路径。
.\.venv\Scripts\python.exe -X utf8 -B build.py --makensis "D:\Language\C++\w64devkit\bin\makensis.exe" --publish
# 仅检查最终四件套并从隔离工作目录运行 EXE 自检
.\.venv\Scripts\python.exe -X utf8 -B build.py --verify-only
```

不加 `--publish` 时产物仅写入 `草稿/build/<时间>/candidate/`。加上该参数后，EXE 自检和安装包编译、校验全部成功才将旧 release 移入 `草稿/回收站/release-<时间>/` 并替换。失败不会先清空旧目录。release 最终只有 `DataOmni.exe`、`DataOmni.exe.sha256`、`DataOmni-Setup.exe`、`update.json`；日志、自检输出和构建记录都在草稿中。

更新地址：`https://raw.githubusercontent.com/Chen-06-call/DataOmni/main/release/update.json`。启动 1.5 秒后在后台检查一次，单次网络操作超时 5 秒；同版、旧版、网络和格式错误均静默。仅接受三段数字正式版本及本项目 HTTPS GitHub Release 地址。发现新版本时显示说明，点击「前往下载新版本」才打开系统浏览器，不下载或运行安装包。

本地构建不代表远端已发布。请手动将 `release/update.json` 提交至 GitHub `main` 分支，创建 `v0.1.0` Release 并上传 `DataOmni.exe`、`DataOmni.exe.sha256` 和 `DataOmni-Setup.exe`，使清单中的下载地址真实可用。后续版本需使用对应标签和下载链接。

`.gitignore` 按目录忽略虚拟环境、缓存、草稿、构建和验证输出，保留 `examples/iris.csv`、文档图片与四个发布文件。已经跟踪的生成文件需要一次性取消跟踪；本轮这些索引变更保留待用户审阅、提交，不自动提交或推送，也不会抹去原有源码改动。

## 原型边界

- 当前发布目标为 Windows 64 位；已建立 `version.py`、PyInstaller 单文件和 NSIS 安装包流程。尚未进行独立物理新机器、Windows Sandbox 或其他操作系统验收。
- 图表渲染和数据概览更新仍在主线程，超大数据会有等待；全量读取与三份数据快照需要内存，不是大数据引擎。未做百万行基准测试。
- 分类图默认最多展示 15 类，尾部合并，不丢失频数；类别缺失不参与占比。数值图会跳过缺失与无穷值，并标注跳过行数。独热编码每字段最多 200 类，防止误选连续数值产生过多列。
- Excel 公式由读取引擎读取已缓存值，不运行 Excel 计算；加密/损坏文件、特殊复杂工作簿不保证支持。Excel 写出受到其自身行列数上限限制，失败保留原目标文件。
- Tkinter 不能精确实现字距，中文字体按本机可用字体回退。已在真实 Tk 窗口验证 1440×900、1120×760、1040×700 三档布局及建模控件边界，并保存对应截图；纯人工鼠标/键盘、屏幕阅读器与其他机器验收仍未覆盖。
- 当前 Seaborn/Matplotlib 箱线图、Pandas/xlrd 会发出上游弃用警告，本机功能验证通过；不代表未来大版本继续兼容，建议使用锁定依赖。

本阶段未包含 PDF/Word 分析报告、自动调参和跨平台安装包。大样本建模会占用本机 CPU/内存；当前随机森林固定 200 棵树，未完成超大数据压力测试。剪贴板复制当前只实现 Windows CF_DIB，Linux/macOS 需要使用图片文件导出。
