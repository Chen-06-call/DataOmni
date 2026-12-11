# DataOmni 设计契约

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
| 字体 | IBM Plex Sans，中文 fallback Microsoft YaHei UI / TkDefaultFont | source: primary/Typography fallback; project/derived(primary) 中文补字 |
| 字级（像素） | 12 caption、14 body-sm/button、16 body、20 subhead、24 card-title、32 headline | source: primary/Typography |
| 字重 | 400，选中强调 600；不使用 display | source: primary/Typography |

主题映射：默认 IBM 蓝系浅色；可选 IBM 蓝系深色、暖白浅色、暖白深色。统一品牌蓝 #0f62fe；浅色映射画布/表面/边框为 #ffffff / #f4f4f4 / #e0e0e0，正文/辅助为 #161616 / #525252；深色映射为 #161616 / #262626 / #525252，正文/辅助为 #f4f4f4 / #c6c6c6。暖白浅色使用 #fbf9f4 / #f2efe8 / #ddd7cb，暖白深色使用 #211f1b / #302d27 / #575147；两种暖白主题维持同一品牌蓝。深色错误、成功色映射为 #ff8389 / #42be65。配色来自 IBM `DESIGN.md` Colors；暖白中性色为项目映射层，低饱和地替换画布、表面和边界，不引入第二品牌色。主窗体、滚动字段区、原生文本/列表控件、Notebook、表格、状态栏及设置对话框都由同一主题 token 驱动。主题预览在设置窗口内即时生效，确认后保存到当前用户配置目录，取消则恢复进入设置前的主题。

Tkinter 负数字号表示像素。原规范 letter-spacing 0.16px、正文行高 1.5：Tk 原生控件不支持字距，记录此平台限制；树行高 32px 给中文留白。原规范相邻 14/12、16/14 比值低于量表 1.2，保留主规范层级并在审计中扣分。无安装字体操作，按已安装字体 fallback。无装饰动效，无 hover 位移。

交互状态：所有按钮/下拉/字段列表支持键盘焦点和 hover（ttk）；耗时业务在单工作线程执行，主线程轮询交付并禁用重复操作，状态栏显示处理中；异常时消息框明确原因、保留原数据；无数据时禁用清洗/导出/绘图，无图时禁用保存。TXT 预览后才可确认，参数变化后必须重新预览。撤销保留上一步，原始数据可恢复。字段列表不因鼠标离开丢失选择。

禁令：无渐变、无阴影、无 emoji、无营销 hero、无圆角卡片/胶囊、无伪造统计、无第二品牌色、无大写追踪标签。继承 IBM 全部 Don'ts；图表类别色仅为分析数据语义，非界面品牌。品牌色不用于背景大面积装饰。

自检：单一品牌色、4px 基座、零圆角、语义色全部来自主规范；无辅助映射，布局与产品流程一致。已通过 1440×900、1120×760、1040×700 三档 Tk 窗口视觉审计，截图记录在 `D:/Class/PythonDataAnalysisAndVisualization/DataOmni/草稿/screenshots/ui_refresh_wide.png`、`ui_refresh_narrow.png`、`ui_refresh_min.png`；主题设置另有即时预览、取消回滚和保存重读烟测。
