# DataOmni 0.4.0 多模型对比与精准更新交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。版本 **0.3.0 → 0.4.0**。

## 1. 修改文件

| 文件（相对项目根目录） | 修改 |
|---|---|
| src/core/updater.py | 新增 UpdateCheckResult/check_update_status；原 check_for_update 保持仅提示新版本、失败静默的启动契约 |
| src/ui/settings_frame.py | 根据状态精确显示同版、新版、错误；旧远端单独提示，后台检查及下载点击机制不变 |
| src/core/model_trainer.py | 新增 ModelComparisonResult 和 train_models，复用单模型训练函数并生成指标对比表与主/辅助柱状图 |
| src/ui/model_gui.py | 模式切换、按任务置灰算法复选、对比表/图、复用导出、局部结果滚动与四主题换肤 |
| src/ui/field_selectors.py | 复选组件支持配置列数，默认单列不变，算法区随宽度一/两列排列 |
| src/version.py | 唯一版本来源、日期及更新说明变为指定 0.4.0 内容，URL 随版本生成 |
| tests/test_v040.py、tests/test_settings_view.py、tests/frozen_smoke.py | 新功能、UI 与离线冻结验收；旧手动更新测试改为断言明确状态文案 |
| tools/capture_v040.py | 实拍设置、分类/回归对比、深色、最小窗口截图；模拟清单不联网 |
| docs/CHANGELOG.md、README.md、MERGED-DESIGN.md、DELIVERY.md | 版本记录、操作/统计口径、设计说明及当前交付入口 |

既有清洗、图表、会话、报告模块和 stardict.db 的 SHA-256 与改前一致；既有单模型训练函数正文保留，不改数据格式、主题配置或词典结构。无新增依赖，沿用 PyInstaller + NSIS 和现有图标/资源收集。未执行 Git、提交、推送或远端发布；保留任务前未提交工作。

## 2. 版本与实现

### 精准更新

- `update_available`：发现新版本，展示说明与下载按钮；只有用户点击才打开浏览器。
- `latest`：仅远端与本地相等时显示 **当前已是最新版本 (v0.4.0)**。
- `error`：网络、超时、解码、清单验证失败统一显示 **检查更新失败，请检查网络连接**，不冒称已是最新。
- `remote_older`：远端低于本地时明确提示当前版本更高、无需更新，不混入同版或网络错误。
- 启动继续调用兼容包装 check_for_update，仅交付新版信息，失败仍静默；手动后台检查保留按钮禁用、进度条及关闭取消轮询。

### 多模型效果对比

`train_models(frame, target, features, algorithms, task="回归", test_size=.2, random_state=42)` 接受至少两个适配算法，支持回归（线性/随机森林）和分类（逻辑/随机森林）。聚类仍使用单模型 K-Means。重复算法、混合任务、空选择、目标泄露和无效数据拒绝训练；训练中失败不返回部分对比。

每个算法复用原训练函数，对同一输入快照、目标有效行和随机种子进行相同划分，并校验测试行号逐一一致。预处理各自只在训练集拟合。`result.metrics` 是每模型一行的 DataFrame，`result.models` 保存各自完整结果，预测表加“模型”列。对比表/预测/图通过既有 export_metrics、export_predictions、export_figures 导出；报告接口也可直接消费同一结果，无重复导出实现。

回归默认展示 R²，另可切换 RMSE；分类默认准确率，另可切换 weighted F1。两指标独立图形，标题明确高/低方向，常量目标的 R² 显示无定义。结果只反映固定留出集，不是交叉验证或泛化最优结论。

UI 顶部切换单/多模型模式。算法复选适配项优先、其他任务灰显并带中文原因；切任务默认选中适配算法，普通 busy 状态同步不会重选用户已清空的算法。窄窗口算法单列滚动，小窗口结果区局部滚动，保留完整图表高度和两模型指标。原单模型预测导出入口保留；切回单模型不重新训练时仍可导出此前对比预测，开始新训练才替换结果。数据更新仍清除过期模型。

## 3. 构建产物

发布命令沿用 `.venv\Scripts\python.exe -X utf8 -B build.py --publish`。候选 EXE 通过离线自检后再生成 NSIS 安装包、SHA 与清单，成功后以四件套替换 release；旧目录移至草稿回收站，不永久删除。

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅有以下四文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 322,333,429 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 316,025,100 |
| update.json | 240 |

EXE SHA-256：`c644aeff57a3e23d13bab05aee75297bfc3ee8bab3f377db7033575a98919ae6`。

安装包 SHA-256：`158d27b7e39f731d1b6e51b8f1908ebc3063b29f425338fd89d99cb574ab7d02`。

构建日志：`草稿/release-0.4.0/build.log`；结果：`草稿/build/20261212-134448-853984/build-result.json`。旧 0.3.0 四件套备份至 `草稿/回收站/release-20261212-134951-636621`。新 EXE sidecar 独立复算一致，EXE/安装包 PE 版本均为 0.4.0，清单逐字段匹配指定内容；证据 `草稿/release-0.4.0/artifact-check.json`。

指定清单由版本真源生成：

```json
{
  "version": "0.4.0",
  "release_notes": "v0.4.0 新增多模型对比与精准更新检查",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.4.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

## 4. 验证与截图

- 新增测试覆盖同版/新版/旧远端/网络/无效清单、相同测试集、精确指标、输入快照、无效选择/泄露、第二模型失败、R² 无定义、CSV/Excel/图片导出、Word/Markdown 兼容、模式/置灰/忙碌恢复及 DPI/尺寸。
- 源码完整离线自检已通过，包含 24 图、五算法、多模型对比与导出、设置精准同版提示、教程/主题和报告；记录 `草稿/release-0.4.0/source-smoke/frozen-smoke.json`。该检查不请求远端，更新 HTTP 返回值替换为本地清单字节，再经过真实解析和 UI 轮询。
- 全量回归 **129 项全部通过**：保留原 115 项测试覆盖并新增 14 项，日志 `草稿/release-0.4.0/regression-final.log`。设置页原测试仅将不明确文案断言更新为精准状态，并继续验证后台执行、重复点击抑制、关闭取消轮询及手动下载。
- 原有模型模块全部函数（验证、预处理、五算法、指标/预测/图导出）AST 对比一致，批量训练仅旁路新增；证据 `source-validation.json`。冻结 EXE 与最终启动结果见构建完成记录。
- 候选冻结 EXE 自检 **通过**，version=0.4.0、frozen=true，实际跑通多模型表/图、相同测试行校验、XLSX/CSV/SVG 导出和设置页精准最新状态，原 24 图、词典、五算法、主题/教程/设置与报告全部通过。证据 `草稿/build/20261212-134448-853984/isolated-smoke/frozen-smoke.json`。
- 最终 release EXE 隔离启动 **通过**：移除项目 Python/虚拟环境变量、PATH 限 System32，使用独立 APPDATA 和 Matplotlib 配置。真实窗口标题含 0.4.0，窗口类图标存在，正常关闭退出码 **0**；证据 `草稿/release-0.4.0/windows-final/normal-startup.json`，截图 `windows-final/startup.png` 为本机实际 175% 缩放下的 2240×1470 客户区，已查看无明显重叠。
- Python 52 份源码编译通过，`pip check` 通过；保护文件/词典哈希一致。证据 `草稿/release-0.4.0/source-validation.json`。

真实截图位于 `草稿/release-0.4.0/screenshots`：

| 截图 | 内容 |
|---|---|
| 01_update_latest_1440x900.png | 设置页明确同版提示；本地模拟 HTTP 清单，真实版本比较与后台回调，不代表远端已部署 |
| 02_comparison_classification_1440x900.png | 公开 sklearn Iris，分类算法复选/置灰、对比表、准确率柱图 |
| 03_comparison_dark_1440x900.png | 同一结果深色主题，柱顶数值随主题变为浅色 |
| 04_comparison_regression_1440x900.png | 公开 sklearn Diabetes，线性与森林回归、R²/误差表与柱图 |
| 05_comparison_minimum_1040x700.png | 最低尺寸，适配算法优先单列、表格与结果滚动入口 |
| 06_comparison_minimum_chart_1040x700.png | 最低尺寸结果滚动到图表，完整标题、柱体、标值、坐标和工具栏 |

分类截图使用全部 150 行 Iris 和四特征，两个模型准确率均为 0.933333；回归截图使用 442 行 Diabetes、10 特征，线性 R² 约 0.4526、森林约 0.4402，均为默认 20% 留出集、种子 42 的真实训练结果。原始数据未写回。

## 5. 限制与发布边界

本次仅交付本地 release，未上传 GitHub。下载 URL 需远端同名资产发布后生效；设置“已是最新”截图是可复现的离线模拟检查，不是对 GitHub 当前版本的声明。未执行真实新机器安装/卸载、跨 Windows 版本验收或超大数据长期压力测试。文件对话框在 UI 测试中返回临时路径，未写用户真实配置或剪贴板。

仅有两种同任务算法，聚类对比明确不可用，不把监督与无监督指标混在一起。批量训练按顺序后台运行，状态栏显示处理中并禁用重复操作；没有训练中取消功能。最小窗口使用滚动查看完整结果，不强行同时压入所有内容。小尺寸快速拖拽过程 Matplotlib 可能产生暂态布局警告，已查看稳定后截图，未见重叠。

## 6. 回滚

本轮改前文件备份于 `草稿/release-0.4.0/before`，只恢复本次对应文件，保留任务前其他改动。旧 release 实际备份为 `草稿/回收站/release-20261212-134951-636621`，恢复前先另存当前版本。用户数据、词典和设置不需要迁移。

## 7. 手动提交建议

中文提交说明：“新增多模型效果对比与精准更新检查，发布 DataOmni 0.4.0”；标签建议 `v0.4.0`。本轮未执行 Git 操作。
