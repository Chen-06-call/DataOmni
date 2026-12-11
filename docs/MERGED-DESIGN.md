# DataOmni 设计契约

0.2.0 报告入口：顶部工具栏新增文档线图标与「生成报告」极简文字，沿用现有主题和 500ms 中文 Tooltip。空会话保留入口并提示导入，格式选择使用原生保存框；后台运行沿用状态栏、按钮禁用与不确定进度条。UI 只获取 DataSession / Figure / ModelResult 快照，报告排版与文件处理属于独立 ReportExporter。Word 用原生标题/表格/内嵌 PNG/题注/页码，Markdown 使用同级资源目录相对引用，不创建新的数据或建模导出路径。

新手教程（0.1.1）：HelpFrame 与工作台/设置在根窗口同一 Grid 单元堆叠，tkraise() 切换、不重建业务对象。沿用 IBM 主题、零圆角 Surface 卡片、4px 间距与中文字体，三列两行排列五个实际操作步骤和 FAQ；序号仅表达流程先后。示意图由 Canvas 按 DPI 和主题色绘制，无额外图片资源或依赖。1440×900 下全部内容可见，最低窗口下仅内容滚动，返回/体验操作固定。已有数据的体验确认留在页内；导入通过原异步接口，成功才替换数据，持续指引放在工作台底部。所有纯图标按钮以及两类 Matplotlib 导航栏统一为 500ms 中文 Tooltip，销毁/切页及时回收。

当前工程位置：业务代码在 src/core，界面在 src/ui，静态资源在 assets，测试在 tests，本文件及历史报告统一在 docs。下文旧阶段的截图路径保留作历史证据；当前目录和设置视图验收见 STRUCTURE_SETTINGS_DELIVERY.md。

本轮设置视图：根窗口同一 Grid 单元堆叠 WorkbenchFrame 与 SettingsFrame，使用 tkraise() 切换，覆盖工作台而不销毁。设置页采用标题/返回区、左侧四主题预览、右侧关于/手动检查更新/词典状态、底部取消与保存；颜色/字号/间距继续沿用现有四主题和 DPI。未保存返回等同取消并回滚，保存成功才写入现有偏好文件。切页保留会话、图表及模型实例。手动更新复用既有检查接口，在独立线程执行，结果在主线程呈现；无结果同时可能是网络不可用，界面不误报“已是最新版”。

模式：IBM 单规范。候选 Airtable 的多色营销组件、Linear 的暗色布局不适合本项目表格工作台，均不采用，不引入辅助 token。主题设置仅切换 IBM 语义色在不同明暗表面上的映射，不改变品牌强调色与组件层级。

主来源：`C:/Users/陈/.codex/skills/design-fusion/design-md/ibm/DESIGN.md` 的 Colors、Typography、Layout、Components、Do's and Don'ts。
约束来源：design-fusion/references/hard-bans.md。

用户任务：非编程学生导入异构表格、检查缺失、选择字段清洗、绘图导出。中高密度浅色 Tkinter 桌面；顶部导入、左侧字段/清洗、右侧预览/图表。签名元素为依据当前 DataFrame 实算的逐字段缺失概览及总缺失比例条；非营销数据，不设 hero。

| Token | 采用值 | 来源 |
|---|---|---|
| 品牌/焦点 | #0f62fe；hover #0050e6；pressed #002d9c | source: primary/Colors |
| 画布/表面/边框 | #ffffff / #f4f4f4 / #e0e0e0 | source: primary/Colors |
| 正文/辅助 | #161616 / #525252 | source: primary/Colors |
| 错误/成功 | #da1e28 / #24a148 | source: primary/Colors |
| 间距 | 4、8、12、16、24、32、48 | source: primary/Layout |
| 圆角 | 0 | source: primary/Shapes |
| 字体 | Microsoft YaHei UI / Microsoft YaHei 优先，IBM Plex Sans / TkDefaultFont 回退；保证中文工作台可读性 | project/derived(primary) 中文优先 |
| 字级（逻辑像素） | 12 辅助、14 正文/按钮、15 分区粗体、22 品牌标题；物理像素随 DPI 同比扩大 | project/derived(primary) 桌面密度映射 |
| 字重 | 400，选中强调 600；不使用 display | source: primary/Typography |

主题映射：默认 IBM 蓝系浅色；可选 IBM 蓝系深色、暖白浅色、暖白深色。统一品牌蓝 #0f62fe；浅色映射画布/表面/边框为 #ffffff / #f4f4f4 / #e0e0e0，正文/辅助为 #161616 / #525252；深色映射为 #161616 / #262626 / #525252，正文/辅助为 #f4f4f4 / #c6c6c6。暖白浅色使用 #fbf9f4 / #f2efe8 / #ddd7cb，暖白深色使用 #211f1b / #302d27 / #575147；两种暖白主题维持同一品牌蓝。深色错误、成功色映射为 #ff8389 / #42be65。配色来自 IBM `DESIGN.md` Colors；暖白中性色为项目映射层，低饱和地替换画布、表面和边界，不引入第二品牌色。主窗体、滚动字段区、原生文本/列表控件、Notebook、表格、状态栏及设置对话框都由同一主题 token 驱动。主题预览在设置窗口内即时生效，确认后保存到当前用户配置目录，取消则恢复进入设置前的主题。

Tkinter 负数字号表示物理像素。本次在创建 Tk 前设置 Windows 系统 DPI 感知，再从 Tk 物理 DPI 推导倍率，统一计算字体、行高、侧栏、按钮图标和最小窗口。默认窗口 1280×840、最低 1040×700 均指 100% 缩放的逻辑尺寸；表格行高为 36 逻辑像素。Tk 原生控件不支持精确字距，字体按本机回退；无字体安装、装饰动效或 hover 位移。

2026-12-11 深度现代化：根窗口、主工作区、操作表单、结果区与建模区统一为 Grid。左栏固定为 344 逻辑像素（weight=0，不传播内容请求宽度），右栏 weight=1 分配剩余空间。固定列和可伸缩列不能同时采用 3:7 扩展权重，否则左栏会随最大化变宽；本实现优先落实“固定左栏、伸展右栏”。所有主界面根子项均使用 Grid；TXT/设置等独立对话框内部保留原布局，Matplotlib 导航栏内部由库管理。

工具栏采用代码绘制的单色线性图标，保留原 command；悬停或键盘焦点显示中文 Tooltip，左栏主操作保留文字。按钮扁平、无 3D 浮雕，Notebook 去掉虚线焦点框并覆盖 clam 选中状态的默认凸起/边色映射，仍保留主题蓝焦点文字。表格按标题与前 40 行内容测量列宽，限制初始宽度且 stretch=True；窗口拉大时填满，窄屏时保留横向滚动。隔行颜色与空状态提示同步四套主题。无数据时表格显示“请导入数据以开始分析”，无模型/图表时显示下一步操作说明。

DataOmni.ico 为代码生成的多尺寸数据柱图标（16–256 像素），源图在 assets/DataOmni.png；主窗口加载 ICO，PyInstaller 同时写入 PE 图标并携带 ICO/PNG 资源。图形轮廓仅用于软件图标，不改变工作台零圆角的组件规范。

交互状态：所有按钮/下拉/字段列表支持键盘焦点和 hover（ttk）；耗时业务在单工作线程执行，主线程轮询交付并禁用重复操作，状态栏显示处理中；异常时消息框明确原因、保留原数据；无数据时禁用清洗/导出/绘图，无图时禁用保存。TXT 预览后才可确认，参数变化后必须重新预览。撤销保留上一步，原始数据可恢复。字段列表不因鼠标离开丢失选择。

禁令：无渐变、无阴影、无 emoji、无营销 hero、无圆角卡片/胶囊、无伪造统计、无第二品牌色、无大写追踪标签。继承 IBM 全部 Don'ts；图表类别色仅为分析数据语义，非界面品牌。品牌色不用于背景大面积装饰。

自检：单一品牌色、4px 基座、零圆角、语义色全部来自主规范；无辅助映射，布局与产品流程一致。已通过 1440×900、1120×760、1040×700 三档 Tk 窗口视觉审计，截图记录在 `D:/Class/PythonDataAnalysisAndVisualization/DataOmni/草稿/screenshots/ui_refresh_wide.png`、`ui_refresh_narrow.png`、`ui_refresh_min.png`；主题设置另有即时预览、取消回滚和保存重读烟测。

本轮新增验证：`modern_1440x900.png`、`modern_1920x1080.png`、`modern_maximized.png`、`modern_dpi_125.png`、`modern_dpi_150.png`、`modern_table.png`、`modern_dark.png`、`modern_model.png`。125%/150% 为 Tk 布局倍率模拟，不更改 Windows 设置；175% 为本机实际系统缩放，最大化客户区为 3072×1810。布局记录和自动化验证位于草稿/modern-ui；完整边界见 UI_MODERNIZATION_REPORT.md。


## 0.3.0 可视化交互约定

- 延续四套主题、DPI 与固定左栏/伸缩结果区，新增功能复用原工作台分区和图表工具栏。
- 特征复选控件 CheckFieldList 使用 Canvas + ttk.Checkbutton，并提供滚动、全选/清空、逐字段禁用和 Tooltip；建模标签/按钮分两行避免挤占右侧结果区。
- 单字段 FieldPicker 使用可禁用 Radio 列表代替不支持逐项禁用的 Combobox；仍绑定原 StringVar，全部字段可见，禁止项灰显。业务 API 保留独立输入校验。
- 可视化参数按图种显示：分类/数值 X/Y、大小、颜色分组、汇总方式、多变量勾选。隐藏参数不传给无关图表，避免遗留值污染图形。
- 三态表头组放在预览说明下方，双击表头可改名；变更后保留数据/日志/撤销，刷新全部字段并清除过期分析。
- 表格使用居中加粗表头、数值右对齐/文本左对齐、留白和浅色列线；列线独立显示层，不改变 DataFrame 值。颜色取当前主题 token。
- 散点矩阵图例放在子图外，热力图按可用画布伸展，避免图例遮挡和固定方形造成大面积空白。
