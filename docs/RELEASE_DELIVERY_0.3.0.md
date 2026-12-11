# DataOmni 0.3.0 可视化与交互升级交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-11（Asia/Hong_Kong）。源码及本地发布目标由 **0.2.0 → 0.3.0**。本轮更新清单使用实际日期 2026-12-11；历史 0.2.0 的 2026-12-12 是此前用户指定日期，保留历史记录。

## 1. 修改文件与范围

| 路径（相对项目根目录） | 改动 |
|---|---|
| src/core/chart_generator.py | 保留原调用参数，增加 features/aggregation 可选关键字，注册 24 图表，分派扩展绘图 |
| src/core/extended_charts.py | 新增比较、占比、趋势、分布、多维图，显式 Figure/Axes，无 pyplot 窗口及新增依赖 |
| src/core/data_session.py | 最初列名身份映射、三态表头、清洗/派生字段兼容及撤销 |
| src/ui/field_selectors.py | 可滚动 Checkbutton 特征列表、可逐项禁用的单字段 Radio 列表、中文 Tooltip |
| src/ui/chart_fields.py | 按图种声明字段角色与类型适配规则 |
| src/ui/main_gui.py | 动态图表参数、多变量复选、三态表头按钮/双击改名、预览对齐与列线、联动刷新 |
| src/ui/model_gui.py | 特征复选、全选/清空、目标列防泄露、回归/聚类数值过滤，不改训练接口 |
| src/ui/ui_theme.py、src/ui/ui_widgets.py | 主题表格样式、列线随滚动/拉伸重绘 |
| src/version.py | 唯一版本来源 0.3.0、说明、日期；下载 URL 自动对应 v0.3.0 |
| tests/test_v030.py、tests/frozen_smoke.py | 图表统计与输出、表头身份、真实 UI 置灰/复选、报告兼容和冻结包验收 |
| tools/capture_v030.py | 真实 1440×900 截图及 1040/1120/1440/1920 宽度检查 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用说明、参数口径、设计约定及发布入口 |

本轮不修改既有 `model_trainer.py`、`data_cleaner.py`、`report_exporter.py` 或用户 `stardict.db`，SHA-256 对比一致。不新增依赖，沿用现有 PyInstaller + NSIS、图标、资产路径和 `build.py --publish`。没有执行 Git 命令、提交、推送或访问 GitHub；原有未提交工作保留。

## 2. 图表与交互结果

共 **24 种**：饼图、环形、柱状、分组柱状、堆叠柱状、条形、折线、面积、阶梯、茎状、直方、箱线、小提琴、散点、气泡、密度、累积分布、抖动散点、蜂群、六边形密度、相关性热力图、散点矩阵、雷达、树状图 Treemap。

- 分类图 X、数值 Y、颜色分组、气泡大小、汇总方式、多变量特征按图种动态显示。分类图 Y 可留空按记录数，选择后支持 mean/sum/median/count；折线按 X 排序汇总重复 X。堆叠图正负值分别累加，面积图为透明叠加。
- 热力图 2–16 个数值字段，Pearson 完整有限行口径；常数字段无定义留白。散点矩阵 2–6 个字段，超过 1000 行固定抽样；雷达 3–16 个字段，逐字段 min–max 后按组取均值。蜂群超过 800 行固定抽样，均在图中说明。
- 树状图采用二分矩形布局，无额外依赖，面积严格正比于非负汇总值；分类新图限制前 15 类并明确说明未展示其余，不错误合并类别均值。
- 原七图接口保留；原饼图/柱图未传新汇总参数时保持频数与其余类别合并规则。新图复用配色、高清 PNG/JPG/SVG、剪贴板和 Word/Markdown 报告接口。
- 数值字段与文本字段全部可见，不适配项直接置灰且有中文原因。单字段使用 Radio 下拉列表，因为 ttk.Combobox 不支持逐项禁用；多变量与建模使用真正的 Checkbutton。切换图种/任务/目标立即刷新，打开的旧字段列表关闭以防使用旧状态。
- 建模目标 Y 在特征列表禁用并取消选择；全选也跳过。回归与聚类禁用未编码的文本/布尔特征，分类保留现有自动编码。核心五算法及指标/预测/图表导出不变。
- 三态表头组及双击改名同步 DataFrame。恢复原文只恢复字段身份，保留清洗数据，编码派生列保留自身名；重复/空名拒绝提交。改名清除过期图表/模型，可撤销、有日志。
- 表格数值右对齐、分类文本左对齐、表头居中加粗；稳定列宽/留白、隔行色、细列线和表头分割均同步四主题。列线是显示层，不写入 DataFrame。

## 3. 真实截图

截图位于 `草稿/release-0.3.0/screenshots`；主窗口截图均为 **1440×900** 客户区，来自真实 Tk 实例，数据为 sklearn 内置公开 Iris，仅调整字段和类别名称以演示，未写回原始文件。

| 证据 | 文件 |
|---|---|
| 清晰预览、对齐、列线及三态汉化组 | 01_preview_headers_1440x900.png |
| 建模复选、全选/清空、目标禁用 | 02_model_checkboxes_1440x900.png |
| 饼图参数和预览 | 03_disabled_fields_1440x900.png |
| 饼图真实单字段窗口，数值字段灰显 | 03_disabled_field_popup.png |
| 热力图与多变量复选 | 04_heatmap_1440x900.png |
| 散点矩阵与分类着色 | 05_pairplot_1440x900.png |
| Treemap | 06_treemap_1440x900.png |
| 雷达图 | 07_radar_1440x900.png |
| 深色 Treemap 与浅色矩形上的文字对比 | 08_treemap_dark_1440x900.png |
| 深色矩阵与独立图例换肤 | 09_pairplot_dark_1440x900.png |
| 实拍主窗口缩略联系表 | v030_contact_sheet.png |

字段列表有独立窗口句柄，主窗口截图不会把它合成进去，因此单独保存 `03_disabled_field_popup.png` 原始客户区截图（340×330），未伪造拼接。联系表仅是主窗口截图缩略排版，原始图片完整保留。截图均已查看；修正过复选按钮裁切、矩阵图例遮挡以及热力图空白问题。

## 4. 验证

- 完整回归 **115 项全部通过**：原有 102 项 + 新增 13 项，日志 `草稿/release-0.3.0/regression-final.log`。50 份 Python 文件编译检查通过、`pip check` 通过，无新增依赖；保护文件 SHA 对比全部一致，`source-validation.json` 记录结果。
- 测试包括全部 24 图渲染与输入不变性、分组/堆叠精确值、负值堆叠基线、Treemap 面积比例、相关系数、字段数量限制、PNG/JPG/SVG、抽样说明、新图 Word/Markdown 嵌图、表头身份/撤销/派生列、空名重名拒绝、UI 复选与禁用/忙碌恢复、四主题。
- 旧测试继续覆盖数据导入/TXT、清洗、五算法、建模/报告导出、辅助优化、设置/教程、DPI 125%/150% 模拟布局及更新逻辑。
- 源码完整离线自检通过，包含 24 图表、建模、汉化/恢复/撤销、四主题、设置/教程及报告；证据 `草稿/release-0.3.0/source-smoke/frozen-smoke.json`。首次候选冻结验收暴露的是新增自检脚本变量初始化顺序问题，随后同时固定预览防抖与视图保留断言的等待顺序；只调整测试脚本，已先跑通源码端后重新构建。
- 1040×700、1120×760、1440×900、1920×1080 四档宽度检查通过；按钮组、左侧操作和右侧表格不越界。主窗口截图 1440×900，深浅主题均已查看。
- 最终候选 **冻结 EXE 自检通过**，版本 0.3.0、frozen=true，实际绘制全部 24 图、读取包内词典、运行五算法并导出指标/预测、生成 Word/Markdown 报告；设置、教程、四主题、表头恢复/撤销均通过。证据：`草稿/build/20261211-224332-691598/isolated-smoke/frozen-smoke.json`。先前失败候选未替换 release。
- 最终 `release/DataOmni.exe` 正常启动通过：清除项目 Python/PATH/虚拟环境变量，使用独立 APPDATA/Matplotlib 配置，标题显示 0.3.0，窗口类图标存在，关闭退出码 **0**。证据 `草稿/release-0.3.0/windows-final/normal-startup.json`；启动截图 `windows-final/startup.png` 为本机实际 175% 缩放下的 2240×1470 客户区，已查看，无明显重叠。
- `草稿/release-0.3.0/artifact-check.json` 独立复算最终四文件 SHA、验证清单、EXE/安装包 PE 版本为 0.3.0，并确认最终 EXE 与通过冻结自检的候选逐字节哈希一致。

## 5. 构建产物与边界

沿用 `build.py --publish`：先构建候选单文件无控制台 EXE、离线冻结自检、NSIS 安装包与 SHA，再可恢复地替换 release。旧 release 整目录移至草稿回收站，不永久删除。最终仅保留 EXE、SHA sidecar、Setup 和 update.json。

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 现仅包含四文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 322,268,166 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 315,953,220 |
| update.json | 360 |

EXE SHA-256：`da0a9fb8339c0232080ed00e44b85d6c99bcd7406873ea6f417e1ef858fe28f4`。

安装包 SHA-256：`7dbdd41dd71171ae34f84c6e03817d555d20db120522b00709773c3f251e3703`。

构建日志：`草稿/release-0.3.0/build-final.log`；结果：`草稿/build/20261211-224332-691598/build-result.json`。SHA sidecar 与 EXE 复算一致。更新清单如下：

```json
{
  "version": "0.3.0",
  "release_notes": "v0.3.0 可视化与交互升级：24 种图表、复选特征选择、智能字段置灰、三态表头汉化与清晰表格，保留分析报告和全部原有功能。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.3.0/DataOmni-Setup.exe",
  "update_time": "2026-12-11"
}
```

本轮只发布本地 release，未创建远端 GitHub Release，清单中的下载 URL 需远端上传同名资产后生效。未执行安装/卸载或跨机器、跨系统版本验收，隔离配置/PATH 启动不能替代真实新机器。未覆盖超大数据的长时间性能测试；绘图继续使用既有 Tk 预览机制，多变量图通过字段数/样本上限控制交互成本。数据分布退化（如每组全为常数）不适合核密度估计，应使用直方图或原始散点查看。

## 6. 回滚

本轮修改前源码和文档备份位于 `草稿/release-0.3.0/before`，保护基线为 `protected-before.json`。关闭软件后只恢复本轮修改的对应文件；新模块可另存，勿覆盖此前未提交改动。旧 0.2.0 release 已完整移至 `草稿/回收站/release-20261211-224754-085042`，恢复前先另存现 release。原始数据、词典和用户设置不需要迁移。

## 7. 用户手动提交建议

中文提交说明：“扩展可视化与智能字段交互，发布 DataOmni 0.3.0”；标签建议 `v0.3.0`。本轮未执行 Git 操作。
