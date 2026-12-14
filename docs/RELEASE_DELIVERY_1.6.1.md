# DataOmni 1.6.1 七类型组合图交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-14（Asia/Hong_Kong）。版本：1.6.0 → 1.6.1。

## 1. 修改文件

| 文件（项目根目录下） | 内容 |
|---|---|
| src/core/composite_charts.py | 七类型分派、Seaborn 分布层、稳定抖动、双轴图层与横向坐标统一 |
| src/ui/composite_dialog.py | 七项下拉、分布 X 分类约束、数值 Y 过滤、分布聚合禁用 |
| src/version.py | 1.6.1，2026-12-14，发布说明与清单复用 |
| tests/test_v161.py | 11 项新回归，包含 49 配对×同/双轴共 98 个场景 |
| tests/test_v160.py | 旧横向冲突断言仍保留，注释说明现已允许合法横向组合 |
| tests/frozen_smoke.py | 七选项、150 抖动点、箱线/小提琴/面积与同/双轴实际验证 |
| tools/capture_v161.py | 实际下拉弹出列表、Iris 箱线抖动和柱线双轴截图 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用、版本、统计边界与交付入口 |

不引入依赖，不更换绘图/UI/打包链，不改数据会话、清洗、训练、离线预测或原导出接口。主窗口沿用原 CompositeDialog 入口，不重复实现。正式四件套在 release；过程证据在草稿/release-1.6.1。

## 2. 功能与版本口径

组合主图、副图，以及拼图左右面板均支持散点、折线、柱状、条形、面积、箱线、小提琴七项。七种类型任意配对，测试覆盖 49 种顺序组合与同轴/双轴。

箱线/小提琴的 X 必须分类（非数值，布尔可作分类），Y 必须数值。UI 自动置灰数值 X，并选取可用分类列；Y 非数值仍置灰。分布聚合自动改为“不聚合”并禁用，API 同样强制保留有效原样本，避免用单个类别均值伪造分布。小提琴遇单点/常数分组，用原始点作为兜底。

箱线/小提琴与散点组合时，散点也保留原始有效观测，不受先前聚合选项影响。分类位置增加局部固定种子均匀抖动 ±0.17，不改变数值轴值，也不修改原 DataFrame 或全局随机状态。分布底层 zorder=1、alpha=0.6，散点 zorder=3；交换主/副图及双轴时按 Axes 层级保证散点仍在上层。图下注明抖动口径。

纵向双轴仍用 twinx，主图左 Y、副图右 Y；关闭双轴则两图共用主轴。含条形图的混合自动统一横向（分类 Y、数值 X），开启双数值轴时使用 twiny，下/上 X；图内与配置提示说明方向，参考均值线也改为竖线。这样允许条形与其他类型交叉组合，同时避免分类/数值坐标混放。数值 X 与文本 X 不能共享分类域，仍会友好提示。

面积图为折线加透明填充；分类标签 45 度；箱线/小提琴使用显式图例代理，合并图例不遗漏色块。原有聚合、Colorbar、均值线、图表标签和四主题路径保留。PNG/JPG/SVG 高清导出与 Word/Markdown 报告仍用原 Figure 快照接口。

唯一版本源 src/version.py 设为 1.6.1、日期 2026-12-14；README、CHANGELOG、标题/设置、PE、安装包和 build.py 自动生成的 update.json 同步。清单下载链接指向 v1.6.1，历史文档不改成新版本。本次仅本地发布，无远端上传。

## 3. 构建产物

命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。使用既有 PyInstaller onefile/noconsole、图标与 NSIS。先构建候选 EXE 并隔离自检，再生成安装包、校验及备份替换旧 release。

最终 release 仅包含以下四个文件，无子目录。EXE 与安装包的 Windows 文件版本均为 1.6.1。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 351,244,926 | 3b956d46f10665472aa71a23513f3d90639f682e96325ad2a9c48e3090188f93 |
| DataOmni.exe | 357,310,676 | 5404c68eb4c82f841f8d5926b36d78a6a34b116f7f384080b25081e6f298d9c0 |
| DataOmni.exe.sha256 | 80 | fdd3944154f7300cfb9e781d670e0c3c9cf8e36480dff577ae2ffcf5678efb61 |
| update.json | 369 | 6a507b9ff66c91fcf5a23836b53632ba4c62b3108773cff4994ae62f3a6bbda0 |

## 4. 验证与截图

全量回归 304 项全部通过（原有 293 项 + 新增 11 项）；最终运行耗时见 regression-delivered.log。

- 11 项新增定向测试通过；其中遍历 49 种七类型配对×同/双轴，共 98 次实际绘制。
- 箱线/小提琴和散点两种顺序、同/双轴，原始样本数、抖动范围、数值不变、可重复性、全局随机状态不变、alpha/zorder、合并图例通过。
- 分类/数值字段约束、小提琴单点兜底、分组分布、面积、横向坐标共享与参考线通过。
- 每种新类型与条形组合的 PNG/JPG/SVG 保存，真实子图分布图、实际 Tk 异步、错误提示、四主题、旧柱线双轴通过。
- Python 编译、语法与空格检查通过，原 293 项回归继续覆盖普通图表、报告、数据处理、模型、PCA 与离线预测。

实际 1440×900 截图位于草稿/release-1.6.1/screenshots：

1. 01_seven_types_dropdown_1440x900.png：实际 ttk 下拉完整七项，包含面积/箱线/小提琴。
2. 02_box_scatter_jitter_1440x900.png：Iris 三品种箱体为底层，150 个花瓣长度原始观测点抖动叠加在上，图例与图下说明完整。
3. 03_bar_line_dual_y_1440x900.png：按品种平均花瓣长度柱状与平均萼片宽度折线，左右双 Y。

使用项目内置公开 Iris，不伪造豆瓣电影数据。截图捕获实际工作台/配置/下拉 HWND，在实际屏幕位置合成下拉图，未重绘选项或结果文字；纯结果图直接捕获主窗口。高清 PNG/JPG/SVG 与 DOCX/MD 样例在同一草稿目录，iris_box_jitter、iris_bar_line 前缀。

冻结 EXE 自检通过：七类型配置、150 原始点箱线/小提琴抖动叠加、面积图、同轴与双轴及高清图片通过，原有组合与报告流程继续通过；既有离线预测等流程继续通过。最终正式 EXE 启动通过：标题版本 1.6.1、默认最大化、图标存在，正常关闭退出码 0。

证据：草稿/release-1.6.1/regression-delivered.log、static-checks.json、ui-evidence.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。

## 5. 限制与未运行范围

遵循本次明确列出的七种二维图，未加入饼图、3D、热力图等不适合共用坐标轴的组合。分布图和其叠加散点使用原始样本，不能改为组均值；图内明确说明。高基数分类/颜色仍沿用 50/30 上限，超出要求用户筛选，不静默截断。

横向双轴是上下数值 X，不宣称仍是左右数值 Y；纵向双轴按要求维持左右 Y。双轴允许不同 Y，但是否具有业务比较意义由用户判断。

本机 Windows 实际 Tk/冻结程序与隔离路径配置验证，不等同另一台物理新机器或全新虚拟机。本次未实际安装/卸载、连接真实远端 MySQL 或远端上传，也未运行 Git 命令。

## 6. 回滚

修改前文件备份：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-1.6.1\source-before，清单在 task-plan.json。仅按该清单回退本次修改，保留用户原有未提交内容；新增测试、截图脚本与本报告可单独另存移出，不整库覆盖。

旧版 1.6.0 四件套完整备份位置：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261214-095405-559184。需要回退时先另存当前 release，再整体恢复备份四件套，避免 EXE、校验文件与清单混用。

## 7. 手动 Git 建议

建议提交说明：发布 1.6.1：扩充七类型组合图与分布散点抖动叠加。

建议标签：1.6.1-七类型组合图。

仅供用户手动操作，本次没有执行 Git 命令、提交、推送或远端发布。
