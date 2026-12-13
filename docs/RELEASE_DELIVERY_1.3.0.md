# DataOmni 1.3.0 分类频次与表格对齐交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-13（Asia/Hong_Kong）。本次从 1.2.0 升级为 1.3.0，完成本地构建与 release 更新。

## 1. 修改文件与范围

| 文件（相对项目根目录） | 改动 |
|---|---|
| src/ui/data_preview.py | 全局居中、靠左、靠右及恢复按列类型；重绘后保持对齐，不改变列宽与源行映射 |
| src/ui/main_gui.py | 数据预览对齐控件、可选 Y 频次说明、空 Y 保留与 Top 20 状态提示 |
| src/ui/field_selectors.py | 可选空值显示标签与实际空值分离，不把提示文字当作字段名 |
| src/core/chart_generator.py | 柱状、条形、饼、环形四图共享无 Y 分类频次统计；超过 50 类仅画前 20 类 |
| src/core/extended_charts.py | 分类着色时的无 Y 频次图采用同样的阈值与降序展示口径 |
| src/version.py | 唯一版本来源升级为 1.3.0；标题、设置、PE 版本、安装包和更新清单复用 |
| tests/test_v130.py | 11 项新增回归：频次、阈值、显式 Y 兼容、导出、对齐、刷新及四主题 |
| tests/frozen_smoke.py | 冻结 EXE 中操作对齐控件、生成四图、保存与 Top 20 状态检查 |
| tools/capture_v130.py | 真实 Tk 界面截图与教学样例证据 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用说明、版本记录、设计边界和当前交付入口 |

没有新增依赖，没有改变数据会话、清洗、建模、数据库结构或报告导出接口。保留后台任务、1000 行预览上限、列宽拖拽、搜索与右键复制/选中行导出。构建继续使用既有 build.py、PyInstaller onefile/noconsole 和 NSIS。

正式产物位于 release；测试日志、截图、过程图和隔离验证文件位于草稿/release-1.3.0，不混入正式产物目录。

## 2. 版本变化与使用口径

版本 1.2.0 → 1.3.0；历史发布记录保留原版本。src/version.py 为唯一版本来源，构建时同步生成 release/update.json，版本为 1.3.0、日期为 2026-12-13、下载地址指向 v1.3.0 安装包。本次未进行远端上传或公开发布。

数据预览上方的“表格对齐”可选全局居中、全局靠左、全局靠右，也可恢复“按列类型”（数值右对齐，文本/布尔左对齐）。只修改数据列 anchor，表头继续居中。刷新预览、搜索与主题切换后保留选择，不写入用户偏好文件。

在柱状图、条形图、饼图、环形图中选择 X 分类字段，Y 保持“（不选：自动统计频次）”，即可按非缺失记录计数并降序绘制。分类缺失记录不计入频次，图中说明略过数量；仍按既有规则将分类值转为字符串。选择实际 Y 字段时继续使用原有数值汇总接口。

分类数不超过 50 时展示全部；超过 50 时只展示频次最高的 20 类，图上与状态栏提示“分类过多，已仅展示 Top 20”。条形图最高频类别放在最上方。Top 20 饼图/环形图的百分比以展示的 20 类频次之和为分母，图中明确说明，不声称覆盖全部记录。

## 3. 构建产物

构建命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。

最终 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release 仅含以下四个文件，无子目录：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni.exe | 357,262,076 | 7444083ce3921d0a6a1255cc5b44879485150c7f5bf17fb3a292f6d618edfbd1 |
| DataOmni-Setup.exe | 351,199,500 | 01a247a269ff655aba893186879e1e8c6549a80a1d2af83250adb7e48068003d |
| DataOmni.exe.sha256 | 80 | 5003812224827ad047e527996225074dd1658a6bfdaf80baa91c01535c39a244 |
| update.json | 368 | f05c35bbe277981817c7a6b3eaaa8f869ee2cec1bcf1ef6af58102d12a470fdd |

EXE 与安装包的 Windows FileVersion/ProductVersion 均为 1.3.0。SHA-256 由构建流程生成后，再用 PowerShell Get-FileHash 独立复算，校验文件与 EXE 一致。

## 4. 验证结果与截图

- 全量回归 246 项通过（已有 235 项 + 新增 11 项），耗时 174.088 秒；结果为 OK。
- 四种频次图的数值、降序、缺失值口径、50/51 类阈值通过；显式 Y 的原汇总路径通过；分类着色的 Top 20 通过。
- 四种频次图的自定义颜色及 PNG/JPG/SVG 保存通过；原输入 DataFrame 未被修改。
- 三种全局对齐、恢复按类型、列宽与表头不变、刷新/搜索后保留通过；四套主题切换与 Top 20 状态保留通过。
- 既有后台导入/汉化、60000 行搜索、1000 行渲染限制、拖拽/复制/选中行导出、五种模型、报告、SQLite、词云与缺失诊断继续通过回归。
- Python 编译、语法和行尾空格检查通过。按任务发布规范未运行 Git 命令。
- 冻结 EXE 自检通过（frozen=true、status=ok、version=1.3.0），包含三种对齐、四种无 Y 频次图、60 类取前 20 类及图像保存。
- 最终 release EXE 在隔离 Python 路径和临时配置下正常启动：标题版本 1.3.0、Win32 IsZoomed 为真、窗口图标存在、正常关闭退出码 0。测试关闭自动联网，不覆盖真实用户偏好。

截图均为实际 Tk 窗口捕获，尺寸 1440×900，存于草稿/release-1.3.0/screenshots：

1. 01_center_alignment_1440x900.png：全局居中。
2. 02_right_alignment_1440x900.png：全局靠右。
3. 03_category_frequency_bar_1440x900.png：只选电影类型 X、不选 Y，绘制降序频次柱状图。
4. 04_category_top20_1440x900.png：60 类教学数据仅显示 Top 20，同时显示图内与状态栏提示。

截图的电影数据是人工构造的教学样例，30 条记录的频次为剧情 9、喜剧 7、动作 5、科幻 4、动画 3、纪录片 2，不是真实电影市场统计。

证据入口：草稿/release-1.3.0/regression.log、static-checks.json、ui-evidence.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。正式 EXE 默认最大化截图为 exe-startup/startup.png。

## 5. 未完成项与验证限制

本次要求的两项功能、截图、回归和本地发布均已完成。对齐为当前进程全局设置，未增加可选进阶的逐列对齐菜单或跨重启持久化。

验证环境是本机 Windows 与隔离配置/路径下的冻结程序，不是另一台物理新机器或全新虚拟机。安装包生成、PE 版本和哈希已验证，本次未执行实际安装/卸载。数据库回归不等于真实远端 MySQL 验收。没有访问 GitHub 或执行远端发布。

## 6. 回滚方式

旧 1.2.0 四件套已在新产物验证通过后整体备份至：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261213-155439-117534。回退时先另存当前 release，再整体恢复旧四件套，避免版本、校验文件与清单混用。

源码回退只处理第 1 节列出的本次改动，保留用户原有未提交内容。草稿/release-1.3.0/source-before 仅保存本次部分文件的修改前副本，并非完整源码基线，不可用于整库覆盖；source-delivered 保存交付时相关模块快照。需要回退源码时按文件核对新增对齐/频次分支及本次文档、测试，避免覆盖其他功能。

## 7. 手动 Git 建议

建议提交说明：发布 1.3.0：新增分类频次可视化与表格全局对齐。

建议标签：1.3.0-分类频次与表格对齐。

以上仅供用户手动操作，本次未执行任何 Git 命令、提交、推送或远端发布。
