# 新手教程与引导交付记录

日期：2026-12-11。项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。

## 1. 修改文件与实现

| 文件（相对于项目根） | 本轮改动 |
|---|---|
| src/ui/help_frame.py | 新增 HelpFrame：五步卡片、主题化矢量示意、FAQ、固定返回/体验区、滚动内容及页面内示例确认 |
| src/ui/main_gui.py | 帮助图标、第三个堆叠视图、保留状态切页、异步示例引导、底部持续提示、Tooltip 生命周期管理 |
| src/ui/ui_widgets.py | 问号线图标、500ms 提示；保留命令的 Matplotlib 中文导航栏 |
| src/ui/model_gui.py | 建模动作说明及模型图表导航栏中文提示，训练和导出接口不变 |
| src/version.py | 唯一版本来源递增并更新发布说明 |
| tests/test_help_view.py | 新增 8 项真实 Tk 测试 |
| tests/test_modern_ui.py | 原 7 按钮数量断言扩展为 8 个明确键名，保留原验证 |
| tests/frozen_smoke.py | 冻结自检扩展教程切换、原分析保留、示例确认、引导及可绘图 |
| tools/capture_help_tutorial.py | 可重复生成真实教程、四主题及引导工作台截图 |
| docs/README.md、docs/CHANGELOG.md、docs/MERGED-DESIGN.md | 新入口、操作和设计约束说明 |

教程与设置、工作台在根窗口同一 Grid 单元，通过 tkraise() 切换。普通切页不重建 DataSession、DataFrame、图表、模型、字段和页签，也不改变清洗撤销/日志。五步说明对应实际功能：导入、清洗、可视化、建模、导出。不存在新增的报告格式或业务导出路径。

首次空会话点击「一键体验完整流程」直接返回工作台，使用原 read_file / run_job / _loaded 链路加载本地鸢尾花，预选小提琴图及合适字段，底部给出生成图表和后续分类入口。用户仍自行点击生成图表、训练和导出；按钮不会自动写文件。已有数据先在教程页内确认，只有继续才替换。加载失败保留原分析，恢复按钮并沿用原异常提示。

所有主工具栏图标及基础/模型图表的 Matplotlib 导航图标均有 500ms 中文提示，兼顾键盘焦点。替换英文提示时仅关闭库自带 Tooltip 注册，导航 command 保留。销毁图表时取消提示计时并回收引用。

## 2. 版本

当前源码由 0.1.0 递增为 **0.1.1**；运行标题、关于页、更新比较和构建元数据均读取 src/version.py，CHANGELOG 与 README 已同步。遵循沿用的任务发布规范做本地候选构建；既有 release 四文件仍为原 0.1.0，未替换、未上传，也未改远程更新配置。

## 3. 构建产物

本轮候选构建使用现有 build.py，不新增运行依赖、不修改打包链或资源规则。最终产物与 SHA-256 记录见本报告末尾「候选构建证据」。

## 4. 验证结果

- 完整回归 **90 / 90** 通过（原有 82 + 新增 8），日志：草稿/help-tutorial/regression.log。
- 保留第一至三阶段：导入、TXT、预览、清洗、五种基础图、五模型与导出、质量对比/撤销/日志/图表保存；同时覆盖 P3-1、四主题、设置预览回滚。
- 新测试验证实际 DataFrame / Figure / Canvas / 模型对象保持不变，页签、字段选择、原始快照、撤销和日志保持。
- 新示例测试实际读取内置 150×5 数据并生成小提琴图；覆盖已有数据确认、拒绝替换、成功替换及读取异常。
- 100% / 125% / 150% 布局倍率下最低 1040×700 逻辑窗口，返回、体验及信息均在边界内，内容可滚动到底。
- 41 个 Python 文件编译、19 个包模块导入及 pip check 通过。未执行 Git 命令，采用源码空白检查；结果：草稿/help-tutorial/source-check.json。
- 全部 src/core 文件、用户 stardict.db 及原 release 四文件 SHA-256 与本轮前一致；没有业务逻辑或用户数据库改动。
- 测试和截图未写入真实主题配置；临时配置位于草稿/help-tutorial/tests。
- 第三方 Seaborn / Matplotlib 与 Python copy 仍有既有弃用警告；无测试失败、Tk 回调错误或 invalid command 残留。

实际 1440×900 截图（非设计稿）：

- 草稿/screenshots/help_tutorial_1440x900.png
- 草稿/screenshots/help_tutorial_ibm_dark_1440x900.png
- 草稿/screenshots/help_tutorial_warm_light_1440x900.png
- 草稿/screenshots/help_tutorial_warm_dark_1440x900.png
- 草稿/screenshots/help_guided_workbench_1440x900.png

截图脚本断言教程五步骤和 FAQ 完整可见；IBM 浅/深色和引导工作台已逐张实际查看。截图结构化证据：草稿/help-tutorial/screenshots.json。

## 5. 验证边界

本轮不做在线更新请求、不操作 Git/GitHub、不上传候选、不安装/卸载程序。125%/150% 是 Tk 布局倍率模拟，未更改系统显示设置；未在独立物理机器、跨显示器 DPI 或屏幕阅读器上验证。既有程序不自动保存会话，退出前仍需导出。图示均为教程示意，不作为真实模型评估结果。

## 6. 回滚（仅本轮）

本轮前文件备份位于草稿/help-tutorial/before，按相对路径恢复即可，不回滚其他既有改动。新文件为 src/ui/help_frame.py、tests/test_help_view.py、tools/capture_help_tutorial.py 和本报告；恢复旧调用方后可保留或由用户移动至草稿。受保护文件基线见草稿/help-tutorial/protected-before.json。未修改 Git 索引或正式 release，无需恢复其内容。

## 7. 手动 Git 建议

提交说明建议：「新增全视图新手教程与本地示例引导，完善中文悬停提示」。标签建议：「新手教程-0.1.1」。仅为建议，未执行提交、标签或推送。

## 候选构建证据

构建成功，退出码 0。候选目录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-211333-403372\candidate`。

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 311,849,358 | `64702b9079c9cda95af3a484653958303e6fbbf8e551b633fc7bd139521c51ea` |
| DataOmni.exe | 318,157,218 | `36106fc4a4dbb4b5c877c86472537d8a83fd189bf0369d05630f6517b5bfbde6` |
| DataOmni.exe.sha256 | 80 | `8982cfd9e8194de60d9db9a31fec5531f13f0217d8d8b50a1298701261e7513c` |
| update.json | 375 | `a6a10ab791fae81ea41a99f058156c04870233451818fd9047469341d0c85613` |

四件套内容、0.1.1 版本、MZ 文件头及 SHA sidecar 均通过 build.validate_release，所有文件 SHA-256 已重新计算与 build-result.json 一致。

冻结 EXE 从隔离目录运行 --self-test：清除 Python / 虚拟环境相关变量，仅保留系统 PATH，并使用独立 APPDATA / Matplotlib 配置目录，结果 frozen=true、status=ok、version=0.1.1。覆盖原有 6 组功能自检及新增教程、状态保留、页内示例确认、异步引导、可绘制小提琴与中文 500ms Tooltip。

构建日志：`草稿/help-tutorial/build.log`。结构化产物记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-211333-403372\build-result.json`。冻结自检：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-211333-403372\isolated-smoke\frozen-smoke.json`。

本轮仅生成 NSIS 安装包并验证文件，未实际安装/卸载或覆盖正式 release；没有额外的普通联网启动测试。结束前再次逐项核对核心代码、词典和正式四件套的哈希均未变化。
