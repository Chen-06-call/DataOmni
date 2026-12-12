# DataOmni 0.9.0 多文件批量导入与合并交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。

## 1. 修改文件与范围

| 路径（相对项目根目录） | 修改 |
|---|---|
| src/core/file_converter.py | 新增路径/读取校验、inspect_batch_files、batch_import_and_merge；原单文件读取/转换/导出函数不改 |
| src/ui/batch_import_dialog.py | 新增轻量配置窗口，纵/横向、共有键/行位置、连接方式、替换确认与后台提交 |
| src/ui/main_gui.py | 数据导入页新增按钮，原后台队列支持成功摘要，生命周期关闭配置窗口；保留原单文件入口 |
| src/version.py | 唯一版本源升级 0.9.0，PE/安装包/清单由原流程同步 |
| tests/test_v090.py、tests/frozen_smoke.py | 新增 19 项测试，冻结环境实走配置与三种合并/日志/报告 |
| tools/capture_v090.py、docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 截图、使用方法、统计口径与发布说明 |

未新增依赖。原业务会话、清洗、图表、建模、报告、主题、更新、缺失诊断和资源接口保留；原始文件只读。源码/文档在原目录，过程记录在 `草稿/release-0.9.0`，正式四件套在 `release`。没有执行 Git 命令或远端操作，不覆盖任务前的其他工作。

## 2. 版本与合并口径

版本 **0.8.0 → 0.9.0**；唯一版本源 `src/version.py`。README、CHANGELOG、交付入口同步，历史版本/报告不改写为新版。

API `batch_import_and_merge(file_paths, merge_type, how='outer', *, on=None, use_index=False)` 返回完整 DataFrame，合并报告位于 `attrs['batch_import_report']`，不额外塞入来源数据列。至少两个不同文件，支持 CSV/XLSX/XLS，Excel 首张表。CSV 沿用原编码、分隔符和空白行解析，键不自动转型/去空格，前导零取决于原读取口径。

纵向使用 `pd.concat(..., ignore_index=True, join='outer')`，按文件顺序保留全部解析行与字段，不去重；不同表头自动对齐，报告精确包含「检测到表头不一致，已自动对齐并填充空值」。横向默认使用第一表第一列（需各表共有），API 可指定复合键，UI 可选单个共有字段。默认 outer 保留键全集；inner/left/right 是用户主动选择的筛选语义，多表按选择顺序逐次执行，界面明确提示可能不保留全部记录。outer 键排序由 Pandas 决定，不承诺源行顺序。

按行位置拼接必须显式选择，使用每表读取后的 RangeIndex；outer 保留最长表行数，不保证位置对应同一对象。非键同名列保留为 `原名__文件N`，若与原字段冲突再加下划线，报告记录每列来源。空键拒绝，避免空值相互匹配；找不到键、键类型不兼容或两侧都有重复键可能膨胀时报错并建议复合键/位置拼接。一对多/多对一允许，匹配记录可能重复展示，不做隐式汇总。两侧重复键检测是保守规则，可能拒绝并不相交的重复键集合，需要用户先整理业务键。

配置前后台检查全部文件，确认时重新读取并校验；若文件期间改变，按最新内容读取，但键失效/读取失败不提交部分结果。成功作为新数据集载入，原分析替换前在配置页勾选确认；取消/失败保留旧会话及画布/模型。导入不伪造清洗，也不提供撤销回旧数据集；清洗撤销继续正常。报告写入原 history/operation_records，可沿用日志 CSV/TXT 与 Word/Markdown 报告。

## 3. 构建产物

沿用 `.venv\Scripts\python.exe -X utf8 -B build.py --publish`，无打包脚本/依赖变更。先构建候选 EXE、隔离自检，通过后生成 NSIS 安装包、复算 SHA 并替换 release；旧目录移至草稿回收站。

最终 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅四文件、无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 349,472,927 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 343,373,066 |
| update.json | 345 |

EXE SHA-256：`b66a3fd2553e2a9f990f5a3bad2c85335fd6a16150479d3a7f3b035eda9e70ee`。

安装包 SHA-256：`0fb2589c3553627b66d8a035a5f8c775b82fa79889c6886f470f7582a0dd4769`。

构建日志 `草稿/release-0.9.0/build.log`，结果 `草稿/build/20261212-205634-333113/build-result.json`；独立四件套/PE/SHA 核验 `草稿/release-0.9.0/artifact-check.json`。两份 PE 文件版本为 0.9.0.0，sidecar 与复算一致，清单与唯一版本来源一致。

```json
{
  "version": "0.9.0",
  "release_notes": "v0.9.0 新增多文件批量导入与合并，支持纵向自动对齐、关联键横向连接与按行位置拼接，保留合并报告和操作记录。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.9.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

## 4. 验证与截图

- 改前原 **172 项通过**。新增 **19 项**，首轮专项全部通过；首轮全量 **191 项通过**。最终日志 `草稿/release-0.9.0/regression-final.log`。
- 新测试逐值验证同表头追加、不同表头全集与空值、唯一键 outer、显式复合键/三文件、位置/长短表、inner/left/right、一对多；检查空键/多对多/类型/坏文件、后缀冲突、首工作表、空表头表、输入文件字节不变、XLS 委托原 reader。XLS 未新增真实二进制样本，保持既有 xlrd 实现与原测试范围。
- 真实 Tk 覆盖多选取消、配置取消、替换确认、异步禁用/恢复、日志导出、状态摘要、预览行数、后续模型/图表字段刷新、文件变化后失败保留/重试、四主题、关闭生命周期。默认 file picker 在测试中替换为明确路径，后续配置、按钮、任务和数据加载为真实 Tk 流程。
- 截图脚本使用人工编写的教学客户表，不是真实客户资料。CSV 8 行＋Excel 8 行，纵向结果 **16 行×4 列**，编号 1–16 全部保留；横向 outer **12 行×5 列**，编号 1–12 和两侧非键原数值保留；位置拼接 **8 行×6 列**。原文件字节校验一致。
- 真实截图：`screenshots/01_batch_import_button_1440x900.png`（新增按钮）、`02_concat_configuration.png`（纵向配置）、`03_concat_preview_1440x900.png`（16 行摘要与第二文件的第9/10条预览）、`04_merge_operation_log_1440x900.png`（报告）、`05_key_configuration.png`（横向配置）、`06_key_outer_preview_1440x900.png`（outer 结果）、`07_key_preview_dark_1440x900.png`（深色）。已查看配置和纵向预览，尺寸/数据在 `screenshots.json`。
- 截图过程检查最小逻辑窗口 1040×700 下 100%/125%/150% 配置控件界内；主题即时切换，不写真实用户偏好。
- 源码完整离线自检覆盖旧图表/五算法/对比/画像/词云/缺失诊断/通知，以及新 CSV/XLSX 配置按钮、纵向/键/位置、日志/报告。模拟新版使用 0.10.0，避免与本地 0.9.0 同版混淆；不表示远端发布状态。

- 最终全量 **191 项全部通过**（103.437 秒，原 172＋新增 19）。**64** 份 Python 文件编译通过，`pip check` 通过。原 file_converter 全部函数 AST 对照一致，主界面 import_file/load_path/_choose_sheet/_loaded 方法 AST 一致；受保护核心模块、主题、依赖、build.py、词典和字体哈希均与改前一致。见 `source-validation.json`。
- 源码完整自检结果 status=ok、version=0.9.0、frozen=false，批量结果 16×4 / 12×5 / 8×6、全键范围保留与原文件不改验证通过；见 `source-smoke/frozen-smoke.json`。

- **冻结 EXE 完整隔离自检通过**：status=ok、version=0.9.0、frozen=true；移除项目 Python/虚拟环境变量、PATH 仅含 System32，独立 APPDATA/Matplotlib/jieba 缓存。真实 CSV/XLSX 经按钮、配置、确认/后台流程完成纵向 16×4、键 outer 12×5、位置 8×6；编号全集、指定原值、输入文件字节、日志 CSV、合并数据导出与 Markdown 报告均已断言。
- 冻结记录 `草稿/build/20261212-205634-333113/isolated-smoke/frozen-smoke.json`；图片 `batch-config.png`、`batch-concat-ui.png`、`batch-key-ui.png`，实际导出 `batch-concat.xlsx`、`batch-key.csv`、`batch-operations.csv`、`batch-report.md`。已查看 EXE 高 DPI 配置和纵向预览，文字/按钮/行列数正常。
- 原五算法、多模型、聚类画像、词云、缺失诊断、四主题、通知、导入/TXT/清洗/辅助优化/报告等同时通过冻结自检；没有只检查新模块能否导入。

- 最终 release EXE 正常隔离启动通过：标题「智数全析 DataOmni 0.9.0 | 数据分析工作台」，窗口类图标存在，正常关闭退出码 **0**。已查看 2240×1470 高 DPI 启动截图，新增入口与原布局正常。记录 `草稿/release-0.9.0/windows-final/normal-startup.json` 和 `startup.png`。

## 5. 限制

这是本地发布，未上传 GitHub。隔离 PATH/APPDATA 自检证明不依赖项目 Python/用户偏好，不等于真实新机器、跨 Windows、安装/卸载或大数据压力验收。全部文件读入内存，检查与确认各读取一次；大文件需留足内存，耗时期间显示状态和禁用按钮。列名相同不代表业务含义相同，请先确认键与连接方式。多对多被保守拒绝；UI 单键选择，复合键可通过 Python API 使用。自动类型推断、Excel 首张表沿用旧口径。成功批量导入是新会话，原未保存分析需先导出；不会改原文件。

## 6. 回滚

关闭程序后，仅恢复 `草稿/release-0.9.0/before` 中本轮修改的对应文件，新增配置模块/测试/截图工具可另存；不要覆盖任务前其他工作。旧 0.8.0 release 保存在 `草稿/回收站/release-20261212-210055-181918`。恢复旧版前先另存当前版。无数据/配置/数据库迁移，依赖未变。

## 7. 手动 Git 建议

中文提交建议：“新增多文件批量导入与合并，发布 DataOmni 0.9.0”；标签建议 `v0.9.0`。仅供手动使用，本轮未提交、推送或远端发布。
