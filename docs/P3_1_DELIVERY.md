# DataOmni P3-1 交付报告

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-11。

## 已完成功能

- 新增小提琴图：分类 X + 数值 Y；Seaborn 核密度与内嵌箱线统计，常数/样本不足分组显示原始点，最多 30 类。
- 新增气泡图：数值 X/Y/Size，可选类别着色；负大小和全零大小有提示，数值缺失/无穷行跳过并标注。面积相对映射 40–600，图例注明大小和分类源字段。
- 自定义单色、分类色盘及预设色带。颜色设置中「选择颜色…」调用 `tkinter.colorchooser.askcolor()`；可输入颜色名/#RRGGBB，应用后提交、取消不改变当前配色，预览自动更新。PNG/JPG/SVG 保留颜色与图表背景，修正深色主题导出强制白底导致浅色标签不可见的问题。
- 一键表头汉化只读使用**用户提供的 stardict.db**。本轮生成的 dict_mapping.json 已删除，无内置英文词表或 JSON 回退。按完整词/短语、规范化索引、组成词全匹配的顺序查询，保留单位；已有中文、数字或未命中列不变，重名加后缀。汉化沿用会话提交、一步撤销和日志，不修改数据值或原始文件，刷新清洗/绘图/建模字段并使旧结果失效。
- 保留既有五图、五算法、高 DPI/Grid、四套主题、辅助优化及原导出接口；无新增依赖。

## 源码与资源

| 完整绝对路径 | 内容 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\chart_generator.py` | 两种新图、color/colors/size/hue 可选参数与颜色校验；旧参数兼容 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\main_gui.py` | 动态气泡参数、颜色设置对话框、汉化入口与字段同步 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\data_session.py` | 汉化提交、撤销及日志；无匹配不覆盖撤销状态 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\header_translator.py` | 字段映射和重名保护；默认词典为 StarDict |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\stardict_dictionary.py` | SQLite 只读连接、按需索引查词及中文义项提取 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\stardict.db` | 用户原始词典，只读使用，不写入、不整库加载、不创建索引 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\build.py` | 收集 stardict.db，显式加入 SVG/PDF 后端 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\frozen_smoke.py` | 新增冻结词典汉化、双图和三格式颜色导出验证 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_p3_1.py` | 新增 15 项 P3-1 独立/真实 Tk 测试 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\capture_p3_1.py` | 公开 Iris 数据的四场景真实 Tk 截图 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\README.md` | 操作、接口、数据库与打包说明 |

用户数据库：851,288,064 字节（约 812 MiB），表为 stardict，使用 word/sw/translation 列及现有索引。SHA-256：`2b5b40c2bdba04da0a51c8672e090f166987d5d895f32eb3fbfc5a516455fc75`。与接入前相比，数据库 SHA-256 和修改时间均未变化。

实际例子：age → 年龄，user_name → 用户名，monthly_charges → 每月费用，sepal length (cm) → 萼片长度(cm)。译名来自词条首个中文义项，复合修饰词优先用形容词义；通用词典不能保证领域多义词都符合业务语义，例如 species 的首义为“种”。可以撤销，不编造一份业务别名词表代替数据库。

## 截图（全部 1440×900）

| 完整绝对路径 | 场景 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\p3_1_headers_1440x900.png` | 使用 StarDict 后的中文表头，单位及单元格数据保留 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\p3_1_bubble_1440x900.png` | 气泡 X/Y/Size/分类字段、色盘设置与实际图表 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\p3_1_colors_1440x900.png` | 颜色设置、十六进制输入与色块预览 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\p3_1_violin_1440x900.png` | 三类小提琴图及自定义色盘 |

截图使用 Scikit-learn 本地公开 Iris 150 行，来自实际 Tk 窗口；颜色设置图由工作台和实际对话框按窗口坐标合成，非系统原生选色窗截图。`askcolor` 的调用、返回值、取消和应用由 GUI 测试模拟交互验证。每张 PNG 有同名 JSON 场景记录。

## 回归结果

完整命令：`.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v`。

**69 项全部通过**（原有 54 + P3-1 15）。覆盖：

- 五算法、辅助优化、会话/撤销、四主题、原五图、导入/TXT/预览和异步导出。
- 小提琴密度体、气泡面积及分类颜色；单色/多色与 PNG/JPG/SVG 实际文件内容；深色 PNG 背景像素。
- 无效颜色、负/全零大小、无效字段、类型错误、缺失/无穷与稀疏分组。
- 完整词/规范化/复合字段、单位、未命中/中文/数字列、冲突保护、数据库格式/只读错误提示。
- 汉化无匹配时保留撤销状态，原始快照不变；所有控件字段同步，汉化后的公开 Iris 可运行五算法。
- 真实系统选色回调的调用路径、取消/应用、颜色预览、四主题和异步三格式导出。
- 气泡动态参数行与配色行无重叠，保持原现代化布局及高 DPI 机制。

日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\p3-1\stardict-regression.log`。

29 个 Python 源文件编译检查与 pip check 均通过；用户数据库的哈希、修改时间、JSON 词典缺失状态及四张截图尺寸/实际 StarDict 译名均已最终复核。

保护文件 file_converter.py、data_cleaner.py、model_trainer.py、model_gui.py、optimization_support.py、ui_theme.py、ui_widgets.py、updater.py、version.py 共 9 个文件的哈希与本轮前一致。原 release 的 0.1.0 EXE 哈希仍为 `9501de35d9cddb64c3bc67ab51d297e7949aa311bf388dc2b57894b299b74c06`。

## 冻结构建

版本保持 0.1.0，本轮**不覆盖 release、不上传 GitHub**；从源码入口体验 P3-1。候选构建输出在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-194448-060611\candidate`，完整日志为 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\p3-1\stardict-build.log`。

**冻结自检与安装包构建均已通过。** 验证 EXE 为 318,128,846 字节（约 303 MiB），安装包为 311,823,930 字节；同目录有校验文件和 update.json，未移入正式 release。EXE SHA-256：`1c1f3a42c6d7d93ddde660a5cd3a011975dc13b8c34680a80783bb5e20091199`。

冻结包已实际读取内置 StarDict，完成表头汉化、双图自定义色盘、PNG/JPG/SVG 导出以及原五图、五算法和辅助流程。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-194448-060611\isolated-smoke\frozen-smoke.json`；构建清单在该构建目录的 build-result.json。

验证 EXE 从隔离目录常规启动成功，真实窗口出现并正常关闭，退出码 0。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\p3-1\stardict-startup\result.json`。

本轮构建实际包含完整 StarDict，单文件体积和首次解包时间会随数据库增大。源码运行必须保留根目录 stardict.db，缺失时明确提示，不静默使用其他词表。

首次新图三格式冻结自检发现 SVG 后端动态收集遗漏，已在构建中加入 backend_svg/backend_pdf；不会把源码通过误报为冻结包通过。原版本发布历史保持不变。

## 回滚与范围

改造前文件备份：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\p3-1\before`。只回退本轮源码/构建/说明和新增测试、辅助模块，保留用户 stardict.db、现有 release、用户配置和此前未提交改动。用户已明确要求删除本轮生成的 JSON 词典，因此回滚不会恢复它。

本轮无依赖安装，无 Git 提交/推送或索引修改。未执行真实剪贴板内容覆盖、原生颜色窗的纯人工操作和新物理机器验收。建议手动提交说明：「完成 P3-1：进阶图表、自定义色盘与 StarDict 表头汉化」。
