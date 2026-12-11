# DataOmni 工程目录与设置全视图交付报告

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-11。版本仍为 **0.1.0**；本轮不发布远端、不替换现有 release。

## 1. 目录与文件

根目录只保留构建/启动/依赖配置等项目入口；Python 应用代码、静态资源、测试和文档按要求整理：

```text
src/
  core/       数据读写、清洗、图表、建模、会话、日志、词典、更新
  ui/         main_gui、model_gui、settings_frame、ui_theme、ui_widgets
  paths.py    统一源码与冻结资源目录
  version.py  版本唯一来源
assets/
  DataOmni.ico
  DataOmni.png
  stardict.db
  examples/   公开 Iris 数据与来源说明
tests/        全部正式回归测试与 frozen_smoke
docs/         README、CHANGELOG、DELIVERY、设计及历史报告
tools/        图标/截图/Windows 产物验证工具
release/      原有 0.1.0 四件套，本轮保持不变
build.py
installer.nsi
start_dataomni.bat
requirements*.txt
```

关键入口完整路径：

| 完整绝对路径 | 改动 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\ui\main_gui.py` | 新包路径；直接运行与模块运行；工作台/设置堆叠切换；退出取消界面定时任务 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\ui\settings_frame.py` | 新的全视图设置：主题、关于、手动更新、词典状态、返回 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\ui\model_gui.py` | 迁移并更新 import；销毁前完成待处理重绘，训练/导出回调不变 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\ui\ui_theme.py` | 迁移，原四主题与用户配置格式不变 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\ui\ui_widgets.py` | 迁移，DPI/Tooltip/Grid 辅助保持原样 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\paths.py` | 统一 PROJECT_ROOT/RESOURCE_ROOT/ASSETS_DIR/EXAMPLES_DIR/DICTIONARY_PATH |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\version.py` | 从根目录迁移，仍是 0.1.0 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\assets\stardict.db` | 从根目录移动，不改库，不复制出第二份应用词典 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\assets\DataOmni.ico` | 从根目录移动，内容保持不变 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\build.py` | 入口改为 src/ui/main_gui.py、显式项目搜索路径、整体收集 assets |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\installer.nsi` | 安装/卸载图标路径改为 assets/DataOmni.ico |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\start_dataomni.bat` | 自动切换到项目根目录，用项目 .venv 运行 src/ui/main_gui.py |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\frozen_smoke.py` | 从根目录迁入 tests；包含设置切换与状态保留自检 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_structure.py` | 包导入、资源、文档、入口一致性与根目录无旧业务副本检查 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_settings_view.py` | 9 项设置视图与生命周期专项测试 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\capture_settings_views.py` | 两视图及深色预览的真实 1440×900 截图 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\docs\README.md` | 更新命令、模块/资源路径、工程结构与设置说明 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\docs\MERGED-DESIGN.md` | 增加设置视图设计与迁移说明 |

9 个业务模块全部在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\src\core`：file_converter.py、data_cleaner.py、chart_generator.py、model_trainer.py、updater.py、data_session.py、optimization_support.py、header_translator.py、stardict_dictionary.py。只调整 import 和词典路径常量；语法树对比确认其余代码完全相同。证据：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\core-ast.json`。

所有正式测试和工具的 import/mock 路径均更新为 src.core/src.ui，不保留根目录业务兼容副本。原有根目录临时 CSV 保存在 `草稿/structure-settings/root-local-files/`，未删除。已有草稿中的历史代码/测试快照不属于活动源码，保留原样。历史文档的旧绝对路径反映当时阶段，当前有效路径以 docs/README.md 为准。

## 2. 设置视图行为

- WorkbenchFrame 与 SettingsFrame 在主窗口同一 Grid 单元，通过 tkraise() 切换；没有 ThemeSettingsDialog 或 settings_window 弹窗，也不创建第二个设置 Toplevel。
- 点击顶部图标进入全屏设置，标题为“设置”，右上“返回工作台”；常规设置含四主题预览，关于显示 0.1.0 和检查更新按钮，词典区显示实际资源路径、大小和只读状态。
- 每次进入设置记录主题基线；重复进入不重置基线。预览作用于整个窗口和已有工作台图表；取消或未保存直接返回回滚，保存成功才调用原有 save_theme，返回后下次启动读回。
- 工作台不重建。数据会话、已生成 Figure/Canvas、模型结果、当前选中页签保持同一实例；返回后可继续分析或导出。
- 手动更新复用原有 check_for_update；后台线程只写 Queue，Tk 主线程轮询更新状态。检查中禁用按钮/显示进度，新版本只有用户点击才打开浏览器。无结果时注明可能网络不可用，不把失败误报为最新版。关闭应用取消轮询，后台线程不会访问已销毁 Tk。
- 词典状态检查使用原只读加载接口；未找到/结构异常给出可读状态，不修改数据库或重新创建词典。

## 3. 分阶段验证

遵守先目录后设置的顺序：

1. **目录迁移独立阶段**：69 项既有测试全部通过；另 3 项结构测试通过；新路径源码自检、17 个包模块导入通过。迁移候选 EXE 自检和 NSIS 安装包构建成功后，才开始设置视图代码修改。
2. **设置阶段**：10 项设置专项测试通过，检查无弹窗/数据与图表及真实回归模型保留、四主题取消/返回/保存重启、保存失败、后台更新/浏览器点击、词典状态及 100%/125%/150% 最小窗口边界、退出取消轮询、销毁画布前完成延迟重绘。
3. **完整回归**：**82 项全部通过**（既有 69 + 结构 3 + 设置 10），覆盖五算法、前三级功能、P3-1 两图/自定义颜色/StarDict、所有导出、辅助优化、四主题、高 DPI 及异步响应。
4. 旧更新提示测试因新增隐藏的同名按钮误选控件，已限定到真正的更新提示窗口；没有删断言或改同步导出凑测试。
5. 最终日志额外排查并消除了快速销毁画布后的 idle_draw 警告：主/模型画布在释放前完成待重绘任务，新增队列检查。
6. 18 个 src 包模块导入、38 个 Python 源文件编译和 pip check 通过。用户数据库 SHA-256 与原 release 全部四件套哈希均已复核一致，核心业务语法树对比也再次通过。

日志：

- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\migration-tests.log`
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\migration-build.log`
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\settings-tests.log`
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\clean-tests.log`

主题保存测试使用草稿内临时配置路径，没有覆盖真实用户 preferences.json。

## 4. 启动与构建

从项目根目录运行：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B src\ui\main_gui.py
.\.venv\Scripts\python.exe -X utf8 -B -m src.ui.main_gui
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 -B build.py
```

双击根目录 start_dataomni.bat 同样可用。批处理已从独立工作目录实际启动主窗口，版本标题和窗口图标正常，WM_CLOSE 退出码 0；记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\bat-startup-final\result.json`。

打包保持 PyInstaller onefile/noconsole + NSIS，不新增依赖。src.paths 在源码模式定位项目 assets，在冻结模式定位 `_MEIPASS/assets`；图标、PNG、用户词典和公开示例整目录收集，避免依赖当前工作目录。词典仍为 851,288,064 字节，只读使用，不做数据库迁移。

目录迁移阶段验证件：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-203352-126132\candidate`。

最终设置版本验证件：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-205326-765822\candidate`。EXE/安装包及校验、清单四件套完整性校验通过：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni.exe | 318,139,240 | f2f314a3a11765c5a9ca3b4285571f392b7293d8fdacfc0e8e897129da01ce0d |
| DataOmni-Setup.exe | 311,832,809 | e7644a0032b84ced6dfc3b4f8ee20a71e912542baf3f76538e31e87a00cfff77 |

EXE 冻结自检已通过，包含内置 StarDict、CSV/Excel/TXT、七类基础/进阶图表、颜色 PNG/JPG/SVG、五算法、主题、清洗/撤销/日志，以及全视图设置的主题回滚和数据/画布保留。记录：该构建目录 isolated-smoke/frozen-smoke.json；哈希、大小与输出位置在 build-result.json。

最终 EXE 也从隔离目录实际启动并正常关闭，版本标题 0.1.0、窗口图标存在，退出码 0，记录及截图在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\clean-exe-startup`。

## 5. 截图

均为真实 Tk 1440×900 客户区，无模拟 HTML：

- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\refactor_workbench_1440x900.png`：正常工作台、真实 Iris 气泡图及原操作区。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\refactor_settings_1440x900.png`：点击设置后主窗口全视图页，四主题/关于/词典状态/返回/保存取消。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\refactor_settings_dark_1440x900.png`：设置页深色实时预览。

截图脚本返回工作台后验证原 DataFrame/Figure/Canvas 仍为同一对象，并验证未保存主题回滚。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\screenshots.json`。

## 6. 范围与限制

本轮只重构与验证，不递增版本或替换 release，不上传 GitHub，不提交/修改 Git 索引。历史正式 0.1.0 包仍在 release；体验新目录/设置请用源码或草稿中的候选 EXE。无新增依赖，无数据处理/模型训练/导出规则变动，无用户配置格式变化。

手动检查更新使用模拟响应验证成功、空结果及点击下载，不把它表述为真实远端新版本已发布。安装包已编译，本轮不重复执行安装/卸载；没有独立新物理机器、跨显示器实时 DPI 或屏幕阅读器验收。数据库很大，单文件首次解包耗时仍存在。

## 7. 回滚

改前源码、工具、测试、文档和批处理备份在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\structure-settings\before`；完整移动映射在该任务目录的 moves.json。仅按清单恢复本轮文件和对应布局/导入改动，并将 assets 中的图标/词典/示例及 docs 文档移回原位；保留用户数据库、release、配置和此前未提交修改，不使用全库重置。新增 settings_frame/paths/结构及设置测试可随本轮撤回。

建议用户审阅后手动提交：「工程化整理目录并将设置改为全视图」。版本保持 0.1.0，本轮不新建发布标签。
