# DataOmni 界面深度现代化回归报告

日期：2026-12-11。项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。

## 改造结果

本次只修改界面布局、视觉呈现、DPI 与构建资源，继续使用 Tkinter/ttk，无新增依赖。现有数据导入/清洗/会话/训练/导出接口和回调调用保持原样。

- 根窗口、主操作表单、结果页和建模页改为 Grid，设置逐层行列权重。左栏固定 344 **逻辑像素**且不传播内容请求宽度；右栏分配所有剩余空间。固定左栏不能同时设置 3:7 伸展权重，否则它会随最大化变宽。
- 100% 时默认 1280×840、最低 1040×700。启动时、创建 Tk 前设置 Windows 系统 DPI 感知，按物理 DPI 计算像素字体、按钮/图标、行高、侧栏和窗口尺寸；125%/150% 最小物理尺寸分别为 1300×875、1560×1050。图表预览 DPI 也同步提高。
- 顶部打开/TXT/示例/设置，以及摘要右侧撤销/恢复/导出使用代码绘制的单色线图标，保留原 command。鼠标停留或键盘焦点均可显示中文 Tooltip，关闭窗口时取消提示的定时任务。左侧主操作保留文字。
- 按钮扁平，Notebook 移除虚线焦点边框并覆盖 clam 的选中状态默认边色/内边距，避免凸起和页签错位；保留键盘焦点颜色。滚动条、文本/列表、图表工具栏和四套主题同步换肤。
- 表格以标题及前 40 行内容测量初始列宽，设置上下限，列允许伸展；宽屏填满，窄屏仍可横向滚动。隔行颜色与主题同步。空状态显示导入或下一步提示。
- `DataOmni.ico` 包含 16、20、24、32、48、64、128、256 像素图标；主窗口加载 ICO，品牌源图为 PNG；PyInstaller 加入 `--icon` 和打包资源，NSIS 同步设置安装/卸载图标。
- 深色图表的左/右标题与饼图文字同步前景色；混淆矩阵 Y 刻度水平显示，避免窄画布叠字。这些调整仅影响图表呈现。

## 文件清单

| 完整绝对路径 | 内容 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\main_gui.py` | 提前启用 DPI、缩放字体和样式、Grid 工作台、图标/Tooltip、空状态、表格列宽和画布伸展 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\model_gui.py` | 建模页 Grid、固定特征列、结果表/图表伸展及导航栏布局；训练和导出逻辑不变 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\ui_widgets.py` | DPI 感知、图标绘制、Tooltip、单行/单列 Grid 辅助 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\DataOmni.ico` | 专属多尺寸软件图标 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\assets\DataOmni.png` | 图标原始 PNG，可编辑生成脚本重做 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\build.py` | EXE 图标和 ICO/PNG 资源打包 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\installer.nsi` | 安装/卸载图标 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\generate_icon.py` | 可重复生成图标，不联网 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\inspect_modern_ui.py` | 真实 Tk 窗口截图、尺寸/缩放/最大化与控件边界记录 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_modern_ui.py` | 新增 7 项布局、DPI、Tooltip、主题、图标测试 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\MERGED-DESIGN.md` | 更新布局/DPI/图标/字体设计契约 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\README.md` | 当前源码入口、操作工具栏、资源及验证说明 |

`ui_theme.py` 四套色板及偏好保存接口保持原样。业务保护文件：file_converter.py、data_cleaner.py、chart_generator.py、data_session.py、model_trainer.py、optimization_support.py、updater.py；7 个文件前后 SHA-256 均一致。证据：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\modern-ui\business-before.json`。

## 截图与缩放

截图均为真实 Tk 客户区，通过窗口句柄捕获，不是 HTML 或设计示意稿；每张 PNG 附有同名 JSON 布局记录。

| 完整绝对路径 | 实际像素/说明 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_1440x900.png` | 1440×900，散点图，左栏 344，画布宽度 1020 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_1920x1080.png` | 1920×1080 宽屏，画布宽度 1500 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_maximized.png` | 本机实际 175% 系统缩放；真实 `zoomed` 最大化，客户区 3072×1810，左栏 602、画布 2343×1117 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_dpi_125.png` | 125% 布局模拟，1600×1050；左栏 430 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_dpi_150.png` | 150% 布局模拟，1920×1260；左栏 516 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_table.png` | 字段/缺失表，伸展列和隔行色 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_dark.png` | 深色主题、图表及工具栏文字/图标对比度 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\screenshots\modern_model.png` | 实际分类训练完成后的指标表与混淆矩阵 |

1440×900 与 1920×1080 为 100% 布局测试；1920 截图没有伪称本机最大化。实际最大化单独记录。本机系统 DPI 为约 168（175%）；125%/150% 通过 Tk 缩放及同一逻辑像素计算模拟，**未更改 Windows 显示设置**。最小尺寸及两个模拟倍率都检查了建模控件、字段表、画布和按钮的边界。截图无重叠或严重错位。

## 回归验证

完整命令：`.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v`。

**54 项全部通过**：第一阶段 8、建模 13、第三阶段 3、真实 Tk GUI 8、主题 4、更新 6、既有发布 5、本轮现代化 7。

- CSV/Excel 导入、GBK/常见编码分隔符、TXT 完整转换与前 10 行预览。
- 缺失策略、异常值、去重、归一化/编码、会话撤销和历史状态。
- 饼图/柱状图/直方图/箱线图/散点图及 PNG/JPG/SVG 高清导出；旧 GUI 测试继续等待异步任务结束，无同步降级。
- 五种模型、二分类/多分类评估与 ROC、模型指标/预测结果和全部图表导出。
- 质量对比、单步撤销、CSV/TXT 日志、样式预览及非 Windows 剪贴板失败提示。
- 四主题与配置读取、更新后台线程/版本清单、设置对话框重复打开。
- 1040×700、1440×900、1920×1080 下左栏不变，表格/图表伸展；125%/150% 字体/图标/最小窗口按比例放大，建模按钮在窗口边界内。
- Tooltip 显示与取消、图标按钮 command 存在、斑马纹换肤、无数据提示和列宽伸展。

完整日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\modern-ui\regression-final.log`。25 个 Python 源文件编译检查、暂存/未暂存差异空白检查和 pip check 均通过。

## 打包验证与正式发布边界

本轮未更改版本（仍为 0.0.0），未上传或在线发布，**未替换现有 release 四件套**。源码入口 `start_dataomni.bat` 运行的是现代化界面。为验证图标和资源进行了一次完整候选构建，位于：

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-184234-198488\candidate`。

- DataOmni.exe：91,912,747 字节；SHA-256 `01f7e16db5f1637700cdc3e7dafe736075370ebb0d7625e0813d68f2fcc6c7dd`。
- DataOmni-Setup.exe：91,696,072 字节；SHA-256 `af30d487f267626660e6016e9cd1834aae77ed8bdcf5ea8baf9d64ab899c4e75`。
- 同目录附有 SHA sidecar 与 update.json；候选目录通过四件套完整性校验。
- PE 资源逐个比较确认 **ICO 的 8 帧均嵌入 EXE**。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\modern-ui\icon-resource-check.json`。
- 冻结 EXE 在移除 PYTHONHOME/PYTHONPATH/VIRTUAL_ENV、PATH 限制为 System32、独立 APPDATA 的环境下自检通过：示例资源、CSV/Excel/TXT、Tk/四主题、清洗/撤销/日志、五图、五算法与模型导出。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-184234-198488\isolated-smoke\frozen-smoke.json`。
- 候选 EXE 常规启动发现真实主窗口，等待启动更新检查后以 WM_CLOSE 正常退出，退出码 0。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\modern-ui\frozen-startup\result.json`。
- 安装包编译成功，本轮未重新运行安装/卸载；本轮未改动安装行为，仅加入图标。

本次未覆盖不同 DPI 显示器之间实时迁移、Windows 设置中实际切换至 125%/150%、独立新机器/虚拟机、屏幕阅读器或真实剪贴板内容写入。Matplotlib 导航栏内部图标换肤复用当前依赖版本的工具栏方法；更换 Matplotlib 大版本时应重跑本报告测试。

## 回滚

改造前界面、构建和说明文件备份在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\modern-ui\before`。只恢复本轮相应文件并撤下本轮新增的 UI 辅助/图标/工具/测试文件，保留业务文件及所有此前未提交改动；无需更改 release 或用户配置。本次无依赖安装、无配置迁移、无 Git 提交/推送或索引修改。
