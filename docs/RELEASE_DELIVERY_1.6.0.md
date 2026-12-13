# DataOmni 1.6.0 组合叠加与双图对比交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-13（Asia/Hong_Kong）。版本：1.5.0 → 1.6.0。

## 1. 修改文件与范围

| 文件（项目根目录下） | 内容 |
|---|---|
| src/core/composite_charts.py | 统一聚合、两组数据准备、指定 Axes 绘制、组合双轴与 1×2 子图 |
| src/core/chart_generator.py | 注册 combo/subplots；新增可选配置参数，重导出聚合与组合接口，旧调用不受影响 |
| src/core/extended_charts.py | 普通图表原汇总增加 max/min |
| src/ui/composite_dialog.py | 两组独立字段/类型/聚合、分类/数值着色、双轴/均值或共享轴/柱状标签 |
| src/ui/main_gui.py | 下拉选项与配置入口、后台结果保护、主题下数据标签配色、窗口关闭清理 |
| src/version.py | 唯一版本 1.6.0，窗口/设置/PE/安装包/清单复用 |
| tests/test_v030.py | 继续逐项验证旧 24 图，新增多配置图由专门用例覆盖，原断言保留 |
| tests/test_v160.py、tests/frozen_smoke.py | 新增统计口径、图形结构、异步操作、导出报告和冻结验证 |
| tools/capture_v160.py | Iris 实际配置和绘图截图，输出高清图片与报告样例 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 用法、计算口径、设计与发布入口 |

不新增依赖，不更换 Tkinter、Matplotlib 或打包链；不改清洗、会话、训练、离线预测、数据库或原导出接口。正式四件套存于 release，测试截图/报告/日志存于草稿/release-1.6.0。

## 2. 版本与使用、统计口径

可视化下拉增加“组合叠加图”“双图对比拼图”，点击配置按钮或“生成图表”后打开两组参数。主图/副图或左图/右图分别选择图表类型、X、Y、聚合、分类分组；数值 Colorbar 仅在散点图启用，与分类着色互斥。组合支持散点、折线、柱状，拼图另外支持横向条形图。

组合模式可以同轴或 twinx 双 Y 轴，主图左、副图右；统一 X 坐标域，用户应选择可比较字段和单位。两层 X 均为文本时使用统一分类顺序；禁止数值/文本混合共享 X。合并图例包含图层、类别和参考线，数值颜色带在图右侧。开启均值线时，每层按其有效原始记录的 Y 计算总体均值，不以分组均值再平均；图中明确虚线口径。

拼图用 Figure.subplots(1, 2) 创建真实子图，不拼接位图、不依赖 pyplot 全局窗口。左右独立聚合，支持共享 X/Y、柱状数据标签；横纵方向不一致时禁止共享轴。共享分类坐标保持同一标签顺序。分类标签旋转 45 度、柱子数值标注留边，深色主题数据标签与轴文字同步配色。

aggregate_chart_data 按 X 与可选分类分组执行 mean/sum/max/min/median/count；支持中文选项，明确不聚合则保留原始行。无 Y 时按有效记录数；有 Y 的 count 统计非空 Y，区别于记录数。其它数值聚合仅使用所选 Y 有限值，X/分组缺失行略过。Colorbar 若与聚合同时启用，按同组颜色字段均值映射；同一字段可承担多个角色，内部角色列名不覆盖用户字段。

图内注明每层统计方式、有效/略过行数、数值颜色聚合方式。分类超过 50 类或着色分组超过 30 类时报错建议减少类别。原 DataFrame、索引和会话不修改。绘图在现有后台任务中进行，界面 Loading、忙碌禁用和错误恢复；关闭配置窗口不丢弃已完成结果。普通图表实时预览不能覆盖独立配置组合结果；明确生成普通图仍按旧逻辑执行。

图形保存 PNG/JPG/SVG 和 Word/Markdown 报告均复用原 Figure 快照流程，报告使用组合图专属标题。主界面配色与自定义多色传入组合参数；单色控件继续用于原单图。普通图表原有 mean/sum/median/count 汇总增加 max/min 与中文参数别名，没有全局改变分布图的原始采样口径。

版本真源 src/version.py 更新为 1.6.0，CHANGELOG、README、窗口/设置、PE 和安装包同步。release/update.json 由 build.py 生成，版本/链接指向 v1.6.0，日期 2026-12-13。本次是本地发布，没有远端上传。

## 3. 构建产物

构建命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。沿用 PyInstaller onefile/noconsole、DataOmni.ico 与 NSIS，候选冻结 EXE 自检后才备份替换旧 release。

最终 release 仅包含以下四个文件，无子目录。EXE 与安装包的 Windows 文件版本均为 1.6.0。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 351,241,271 | 3d711642cd356da71172a7e325c3b5898f014d24a6679956c14545393414b523 |
| DataOmni.exe | 357,306,146 | 997004966ba9219461544d8175f44283bbd3036a658801ee5f04d4aef05b133b |
| DataOmni.exe.sha256 | 80 | eaa12d207a49c2463c29b853e0c2484c70c4b27be53a3103e3a68cc141afa0d8 |
| update.json | 375 | 6ab2cb7598cb0eae3783d975d32d39255510843284140ecd4c8d000cf4c210de |

## 4. 验证与截图

全量回归 293 项全部通过（原有 276 项 + 新增 17 项）；最终运行耗时见 regression-final.log。

- 定向验证聚合与 Pandas groupby 一致，中文方式、分类分组、缺失 Y 计数、颜色均值和输入不变通过。
- 组合图双轴/同轴、三个 Axes（含 Colorbar）、合并图例、原始记录加权均值虚线、指定字段通过。
- 真正 1×2 子图、分类数量和平均值、共享 X/Y、横向条形共享分类轴、六个柱状标签、45 度标签通过。
- 缺失字段、错误数值类型、无效图种/聚合、没有有效行、重复表头及共享轴冲突均有中文异常。
- 真实 Tk 两组配置、后台状态、错误后恢复、切换类型后的颜色控件、关闭窗口后任务完成、四主题和报告导出通过。
- 100%/125%/150% 模拟缩放下配置窗口两面板与生成按钮边界检查通过；源码编译/语法/行尾空格检查通过。

截图为实际 Tk 窗口，1440×900，位于草稿/release-1.6.0/screenshots：

1. 01_combo_configuration_1440x900.png：主/副图独立字段、数值映射、聚合、双轴与均值开关。
2. 02_combo_scatter_line_colorbar_1440x900.png：散点花瓣长度、折线按萼片长度汇总平均萼片宽度、花瓣宽度 Colorbar、双轴和两条均值虚线。
3. 03_subplots_configuration_1440x900.png：左右面板分别选择品种数量与平均花瓣长度，支持共享轴与标签。
4. 04_subplots_counts_means_labels_1440x900.png：左为三品种各 50 条，右为平均花瓣长度 1.464 / 4.260 / 5.552，柱顶均有标签。

使用项目内置公开 Iris 数据，不伪造电影评分或豆瓣数据。示例组合均值：花瓣长度 3.7586667、萼片宽度 3.054。截图只验证描述性可视化，不声称这些关系存在因果意义。

配置截图由实际主窗口和实际配置窗口 HWND 分别捕获、按真实屏幕坐标组合，未重绘控件文字；相邻 JSON 记录捕获方式。结果图直接捕获主窗口。高清样例为 iris_combo/iris_subplots.png、.jpg、.svg；配套 Word/Markdown 报告和相对图片资源目录在草稿/release-1.6.0。

冻结 EXE 自检通过：真实配置后台生成组合双轴、数值 Colorbar、均值线与 1×2 分类数量/均值子图，六个柱状标签、PNG/JPG/SVG 与 Word/Markdown 插图通过；既有离线预测等流程继续通过。最终正式 EXE 启动通过：标题版本 1.6.0、默认最大化、图标存在，正常关闭退出码 0。

证据：草稿/release-1.6.0/regression-final.log、static-checks.json、ui-evidence.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。

## 5. 未完成项与验证边界

新配置图支持散点、折线、柱状和横向条形，不在组合画布内开放饼图、PCA 或任意嵌套子图。双轴与共享轴由用户选择，软件保留字段标签以提示量纲，不自动判断业务单位。类别上限超出时提示筛选，不静默截断。

数值颜色与分类着色不可同时使用；Colorbar 聚合后表示组内均值，并非组内最大/总值。总体均值线表示原始有效 Y 均值，因此对于求和/计数图，其单位或数值含义与聚合柱值不同，用户应按场景决定是否开启。

验证为本机 Windows、实际 Tk 和隔离 Python 路径/配置下冻结程序，未在另一台物理机器或新虚拟机验收；未执行安装/卸载或真实远端 MySQL 测试。没有执行 Git 或远端上传。

## 6. 回滚

本次修改前文件存于 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-1.6.0\source-before，清单见 task-plan.json。只按清单恢复本次修改，保留其他文件和用户原有未提交内容；新增组合模块、配置模块、测试、截图工具和本报告可单独另存移出，不整库覆盖。

旧版 1.5.0 四件套完整备份位置：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261213-223332-006342。需要回退时先另存当前 release，再整体恢复备份四件套，避免 EXE、校验文件与清单混用。

## 7. 手动 Git 建议

建议提交说明：发布 1.6.0：新增组合叠加、双图对比与分组聚合。

建议标签：1.6.0-组合叠加与双图对比。

以上仅供用户手动操作，本次没有执行 Git 命令、提交、推送或远端发布。
