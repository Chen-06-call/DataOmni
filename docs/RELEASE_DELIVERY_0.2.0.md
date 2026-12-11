# DataOmni 0.2.0 本地交付记录

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。实施日期：2026-12-11。版本发布日期按用户指定为 **2026-12-12**；样例报告记录真实生成时间，不将未来发布日期作为分析时间。

## 1. 修改范围

- 新增 `src/core/report_exporter.py`：`ReportExporter` 接收 DataSession、清洗日志、显式 PNG 路径及模型指标/结果，导出原生 Word 标题、表格、插图和 Markdown。
- `src/ui/main_gui.py`：工具栏增加带文档图标与中文悬停说明的“生成报告”，使用现有异步作业机制导出，复用当前会话、清洗日志、当前基础图表及当前模型全部配套图表；完成后提示保存位置。无数据时提示“请先导入数据”。
- `src/ui/ui_widgets.py`、`src/ui/help_frame.py`：报告图标与教程说明。四套主题、DPI、设置/教程视图、现有导出入口保持原架构。README、DELIVERY 更新当前交付入口，历史记录保留。
- `src/version.py`、`docs/CHANGELOG.md`：唯一版本来源及变更记录更新为 0.2.0。
- `requirements.txt`、`requirements-lock.txt`：新增 python-docx；构建环境安装 python-docx 1.2.0、lxml 6.1.1、typing_extensions 4.16.0。`build.py` 收集 docx 默认模板，无新增 UI 框架。
- 新增 `tests/test_report_exporter.py`、`tests/test_report_gui.py`，扩展工具栏与冻结自检；新增 `tools/create_report_examples.py`、`tools/render_report_word.ps1`，并更新 README 和 MERGED-DESIGN。

既有核心业务模块及用户 stardict.db 均与本轮改动前 SHA-256 一致，证据位于 `草稿/report-0.2.0/source-validation.json`。未更改数据读写、清洗、会话、图表、建模、词典或更新接口；没有 Git 提交、推送或索引操作，保留此前未提交工作。

## 2. 报告行为与版本

当前源码由 0.1.1 升级到 **0.2.0**，此前 release 版本为 0.1.0。窗口、设置页、报告、Windows 文件属性、安装包和更新清单均读取同一版本来源。

报告包含软件名称、数据集、真实生成时间、总行列数、字段类型分布、逐字段缺失值、完整操作日志、图表和模型评估。分类额外展示混淆矩阵；回归/聚类沿用对应模型指标。无图/无模型时输出“暂无分析结果”占位；未导入数据时禁止导出。

导出取会话和结果快照，不改变当前 DataFrame、模型对象或屏幕图表。界面只收集当前分析的有效图表，不扫描工作区旧 PNG，避免混入其他数据集或过期结果。底层 API 可显式传入多张 PNG。单张缺失/损坏图片显示对应原因，其他内容继续生成。

Markdown 的图片写入同级独立资源目录并使用相对路径，分享时必须携带该目录。重复生成不会覆盖其他报告的图片。报告写入采用临时文件替换；保存失败时保留原目标文件，并恢复界面可操作状态。

更新清单按用户指定使用以下内容：

```json
{
  "version": "0.2.0",
  "release_notes": "v0.2.0 重大更新：新增一键生成 Word/Markdown 数据分析报告功能，完美串联数据清洗、图表与建模结果。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.2.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

## 3. 真实报告与排版证据

- Word：`草稿/report-0.2.0/samples/DataOmni_Analysis_Report_20261211.docx`
- Markdown：`草稿/report-0.2.0/samples/DataOmni_Analysis_Report_20261211.md`，同目录保留其 `*_assets_*` 图片目录。
- 来源：仓库内公开 Iris 数据及 `assets/examples/iris.source.json`。为展示清洗，在副本中人为加入一个缺失单元格及一条重复记录，原始数据文件不变，日志和样例脚本注明该处理。
- 实际流程：151 行、1 个缺失值，经均值填充和整行去重后为 147 行、5 列、0 个缺失值。去重包含原样本已有重复记录。训练逻辑回归，测试集 30 条，准确率 0.933333；样例包含小提琴图、模型混淆矩阵图及评估表。
- 使用本机 Microsoft Word 只读打开、分页并导出 PDF，最终 **5 页全部检查**，无文字裁切、乱码或图片溢出，短表完整保留。未依赖项目外 LibreOffice。
- 每页排版图：`草稿/report-0.2.0/final-render/word_page_01.png` 至 `word_page_05.png`；第 3 页展示小提琴图，第 4 页展示模型插图及指标。`render-evidence.json` 保存每页文本与尺寸，`word-render.json` 记录 Word 渲染。

## 4. 验证

- 全量 `unittest discover -s tests -v`：**102 项通过**，包含 90 项原有测试和 12 项报告测试；日志 `草稿/report-0.2.0/regression.log`。
- 报告测试覆盖：Word 嵌图/日志/指标/混淆矩阵、Markdown 相对资源路径、会话快照、无数据提示、无图无模型占位、导出取消、错误格式、损坏图片、保存失败恢复和原状态保留。
- 原有回归包含导入、TXT、预览、清洗、图表、五算法、模型结果导出、辅助优化、汉化、四主题、DPI、设置/教程视图及更新逻辑。
- Python 源码编译检查和 `pip check` 均通过。源文件/词典保护校验通过。
- 候选构建及最终 release 冻结自检均通过，实测 docx 默认模板、PNG 嵌图、模型指标和 Markdown 相对资源；此前各阶段功能、词典、新图表、主题、设置和教程也通过冻结自检。
- 最终 EXE 从隔离目录启动，清除 PYTHONHOME/PYTHONPATH/VIRTUAL_ENV，PATH 限为 System32，使用独立 APPDATA 和 Matplotlib 配置。真实窗口标题显示 0.2.0，读取到窗口类图标，正常关闭退出码 **0**。
- EXE 启动截图：`草稿/report-0.2.0/windows-final/exe-startup/startup.png`，2240×1470 客户区（本机 175% 缩放）。已查看截图，报告入口清晰，未见工具栏重叠或文字裁切。此为真实系统缩放；125%/150% 的布局检查另由原有回归测试覆盖。
- `草稿/report-0.2.0/windows-final/windows-result.json` 保存冻结和正常启动结果；`artifact-check.json` 记录四文件、独立 SHA 复算、清单及两份 PE 的 0.2.0 版本。

## 5. 产物与发布边界

使用项目 `.venv` 执行 `build.py --publish`，PyInstaller 单文件无控制台构建，带现有 DataOmni.ico 和 stardict.db；NSIS 生成安装包。候选产物通过冻结自检后才替换 release，旧版整目录移至草稿回收站。

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅有以下四个文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 322,230,108 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 315,915,415 |
| update.json | 324 |

EXE SHA-256：`623d27866ac801d4eb5c1df852d535defd8977ff2ada4708691287336d94ad75`。

安装包 SHA-256：`24c31ca56a443beb4cd63f3517eb03a64bea4b54bc2ed78edb3d3ccf5cf2fc69`。

构建日志：`草稿/report-0.2.0/build.log`；构建结果：`草稿/build/20261211-213925-483315/build-result.json`。新版 SHA sidecar 与实际 EXE 一致，update.json 与指定内容逐字段一致。

本轮发布目标为本地 release，未创建 GitHub Release 或上传；下载 URL 需用户在远端上传同名资产后生效。隔离启动可验证对项目 Python/PATH 的独立性，不能替代真实新机器和所有 Windows 版本测试。本轮不执行安装/卸载，避免影响用户现有注册状态。文件对话框和成功/失败弹窗由真实 Tk 测试中替代返回值验证；未覆盖大规模数据的长时间压力测试，也未写入用户剪贴板。

## 6. 回滚

本轮修改前文件在 `草稿/report-0.2.0/before`。关闭软件后，按原文件位置恢复本次对应文件；不要覆盖本轮之前的其他未提交工作。旧 release 已备份至 `草稿/回收站/release-20261211-214316-778492`，恢复前先另存现 release。新增报告、样例和图片与旧业务数据独立，用户自行保留；不清理用户原始数据、主题配置或词典。

## 7. 提交建议

未执行 Git 操作。用户审阅后可使用中文提交说明“新增一键分析报告并发布 DataOmni 0.2.0”，建议标签 `v0.2.0`。
