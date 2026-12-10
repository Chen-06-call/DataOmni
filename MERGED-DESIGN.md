# DataOmni 设计契约

模式：IBM 单规范。候选 Airtable 的多色营销组件、Linear 的暗色布局不适合本项目表格工作台，均不采用，不引入辅助 token。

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

Tkinter 负数字号表示像素。原规范 letter-spacing 0.16px、正文行高 1.5：Tk 原生控件不支持字距，记录此平台限制；树行高 32px 给中文留白。原规范相邻 14/12、16/14 比值低于量表 1.2，保留主规范层级并在审计中扣分。无安装字体操作，按已安装字体 fallback。无装饰动效，无 hover 位移。

交互状态：所有按钮/下拉/字段列表支持键盘焦点和 hover（ttk）；耗时业务在单工作线程执行，主线程轮询交付并禁用重复操作，状态栏显示处理中；异常时消息框明确原因、保留原数据；无数据时禁用清洗/导出/绘图，无图时禁用保存。TXT 预览后才可确认，参数变化后必须重新预览。撤销保留上一步，原始数据可恢复。字段列表不因鼠标离开丢失选择。

禁令：无渐变、无阴影、无 emoji、无营销 hero、无圆角卡片/胶囊、无伪造统计、无第二品牌色、无大写追踪标签。继承 IBM 全部 Don'ts；图表类别色仅为分析数据语义，非界面品牌。品牌色不用于背景大面积装饰。

自检：单一品牌色、4px 基座、零圆角、语义色全部来自主规范；无辅助映射，布局与产品流程一致。视觉审计与截图在草稿目录记录。
