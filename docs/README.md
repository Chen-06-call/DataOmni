# 智数全析 DataOmni

正式版本 **1.0.0**：数据导入、清洗、可视化、智能建模与辅助优化的 Python / Tkinter 桌面应用，支持 25 种图表、智能字段选择、三态表头汉化与 Word / Markdown 一键分析报告，整合高 DPI、自适应 Grid、图标工具栏与现代扁平设计。所有分析业务处理在本地完成；启动时另有后台更新检查，联网失败不影响操作。

当前源码与本地 release 均为 **1.0.0**，包含 **P3-1**（小提琴图、气泡图、自定义配色、本地词典汉化）、工程化目录、全视图设置、新手教程及分析报告。最新发布证据见 [1.0.0 交付记录](RELEASE_DELIVERY_1.0.0.md)，教程与 P3-1 的历史验证保留在相应报告中。本地 release 更新不代表已上传 GitHub。

## 工程目录

所有命令从项目根目录执行，说明文档统一位于 docs。历史交付报告中的旧绝对路径描述当时的目录；当前路径以本节为准。

```text
DataOmni/
  src/
    core/                 # 数据读写、清洗、图表、会话、建模、词典、更新
    ui/                   # 工作台、建模、主题、控件、设置与教程视图
    paths.py              # 源码/冻结资源路径
    version.py            # 唯一版本来源，当前为 1.0.0
  assets/
    DataOmni.ico
    DataOmni.png
    fonts/                # Noto Sans SC、OFL 授权与来源
    stardict.db            # 用户提供的词典，只读使用
    examples/             # 内置公开 Iris 数据与来源说明
  tests/                  # 单元/GUI/冻结自检
  docs/                   # README、CHANGELOG、历史及当前交付报告
  tools/                  # 截图、图标生成、Windows 产物验证工具
  release/                # 当前 1.0.0 四件套；旧版移入草稿回收站
  build.py
  installer.nsi
  start_dataomni.bat
  requirements*.txt
```

首选双击根目录 start_dataomni.bat；也支持 `python -m src.ui.main_gui`。所有模块使用 src.core / src.ui 的显式包导入。资源通过 src.paths 定位，既支持从其他工作目录启动，也支持 PyInstaller 解包目录；不会在源码旁创建新词典。

## 启动

Windows 64 位用户可直接运行 `release/DataOmni.exe`，无需安装 Python；或运行 `release/DataOmni-Setup.exe`，按向导安装至当前用户目录。安装包提供开始菜单、桌面快捷方式和卸载入口。程序不会自动保存当前数据会话，退出前请导出数据；卸载不删除主题配置或用户分析文件。

当前项目 `.venv` 已安装所需依赖。Windows 双击 `start_dataomni.bat`，或在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B src/ui/main_gui.py
```

PyCharm 选择现有解释器 `.venv\Scripts\python.exe`，运行 `src/ui/main_gui.py`。默认窗口 1280×840、最低 1040×700 均为 100% 缩放时的逻辑尺寸，Windows 高 DPI 下按系统倍率放大。左侧操作区固定宽度，可用滚轮或滚动条查看；右侧表格列和图表画布随窗口伸展。

本次深度现代化请从上述源码入口体验：图标工具栏、中文悬停/键盘焦点提示、扁平页签与表格、内容列宽和空状态、DPI 适配及专属软件图标均已接入。顶部图标依次是打开文件、TXT 转换、示例、设置、帮助、生成报告；数据摘要右侧依次是撤销、恢复、导出。左侧主操作保留文字。

0.1.0 曾将深度现代化界面打包至 `release/`；当前发布已升级为 1.0.0。界面设计过程和缩放截图见 [界面现代化报告](UI_MODERNIZATION_REPORT.md)，历史打包证据见 [0.1.0 交付报告](RELEASE_DELIVERY_0.1.0.md)。这些历史记录中的版本和路径仅描述当时状态。本地发布不代表 GitHub 已上传。

新机器需 Python 3.13（含 Tkinter），创建项目虚拟环境后安装依赖。`requirements-lock.txt` 包含本机验证过的 scikit-learn 及精确依赖版本；不要把另一台机器的 `.venv` 直接复制使用。

界面默认使用 IBM 蓝系浅色主题。点击顶部「设置」会切换到主窗口内的全屏设置页，可即时预览 IBM 浅色/深色、暖白浅色/深色四套主题；「取消更改」或未保存直接「返回工作台」回滚预览，「保存设置」写入用户配置并在下次启动继续使用。切页不会清空数据、图表或模型。左侧 Notebook 按数据导入、TXT 转换、数据清洗、可视化分组，右侧按数据预览、智能建模、辅助优化分组；窗口最低 1040×700，右侧表格和图表区随窗口伸缩。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -X utf8 -B src/ui/main_gui.py
```

## 全视图设置

点击工具栏「设置」后整个主窗口切换为 SettingsFrame，顶部可「返回工作台」。常规设置可预览四主题；关于显示当前版本（1.0.0）并可手动「检查更新」，检查在独立线程运行、结果在页面内提示，只有点击下载才打开浏览器。手动检查精确区分新版、同版、远端旧版和网络错误，启动检查失败仍静默。词典区显示 assets/stardict.db 的实际路径、大小和只读可用状态，不修改词典。

主题预览同时刷新工作台和设置页。取消或未保存返回时恢复进入设置前的主题；保存后返回工作台，下次启动读取该配置。WorkbenchFrame 与 SettingsFrame 位于根窗口同一网格，通过 tkraise() 切换，工作台只被覆盖、不被销毁。训练或更新结果仍通过原有主线程提交，不丢失会话。详细迁移和验收记录见 [目录与设置视图报告](STRUCTURE_SETTINGS_DELIVERY.md)。

## 新手教程与本地引导

设置旁的问号图标打开主窗口内的 HelpFrame，不弹出教程窗口。五步卡片配有数据表、清洗前后、小提琴分布、回归和结果导出示意，覆盖现有操作入口；FAQ 说明图表字段要求、英文表头汉化和数据保留。四套主题即时同步，高 DPI 按原比例缩放，最低窗口下教程可滚动，返回与体验按钮固定可见。

「返回工作台」保留当前数据、图表、模型、页签、字段选择、清洗日志与撤销状态。「一键体验完整流程」自动返回工作台，通过现有异步接口读取本地鸢尾花，切至左侧「可视化」，预选分类 X / 数值 Y 的小提琴图，并在底部持续显示下一步操作。点击「生成图表」后，可到「智能建模」体验分类，再使用已有导出按钮保存结果；引导不会自动训练或写出文件。

已有数据时，体验按钮先在教程页内提示覆盖风险，选择「继续加载示例」才替换；「保留当前数据」或返回均不替换。示例导入失败保留原分析并恢复按钮。可点击「结束引导」收起提示，不清空数据。再次普通导入会自动收起旧指引。图标与图表导航按钮在悬停 0.5 秒后显示中文说明，也支持键盘焦点。

## 1.0.0 数据库直连导入

首个全功能正式版在原导入/批量入口下新增「连接数据库」，支持 SQLite 与 MySQL。点击后切换类型，填写参数，再点击「连接并获取表名」，从下拉框选择表并点击「读取选中表」。连接和读取在后台进行，成功后将完整非空表载入为新数据集；预览仍只展示前 10 行，摘要显示实际总行列数。已有分析需先导出重要结果，再勾选替换；取消、连接失败或空表均保留原数据/图表/模型。

- **SQLite**：选择现有 `.db` / `.sqlite` / `.sqlite3` 文件。不创建新库，以只读 URI 和 query_only 打开，列举用户表（不列系统 sqlite_ 表与视图），中文/空格/特殊符号名称由数据库引擎引用。
- **MySQL**：输入 Host（默认 127.0.0.1）、Port（默认 3306）、User、Password、Database。账户需具备该库元数据与目标表读取权限；密码可为空或包含特殊字符。连接超时默认 5 秒，网络读/写超时 15 秒。密码以遮罩输入，不保存到 preferences.json，不进入会话/日志/报告，关闭配置窗口清空；不自动保存连接方案。

修改任意连接参数后必须重新连接，防止用旧表名读取另一数据库。缺驱动、权限不足、认证失败、连接超时、无表、表已删除或空表均有可读提示；错误不显示驱动原始消息/连接 URL。每次列举和读取单独连接并关闭，不长期占用连接池。本功能只提供元数据和整表 SELECT，不提供 SQL 编辑、写入或跨表查询；读取顺序由数据库返回，不承诺稳定排序。所有记录读入内存，大表请先在数据库准备所需分析表。

SQLite 使用内置 sqlite3 + SQLAlchemy；MySQL 使用 SQLAlchemy + PyMySQL[rsa]，包含 MySQL 8 常见 RSA 密码认证依赖。版本锁文件记录本机验证值。没有打包数据库服务器，用户需已有可访问的 MySQL 服务；本轮 MySQL 驱动/参数/错误及 RSA 打包验证不等于已实测远端服务器。原始数据库内容不修改，原 SQLite 词典只读汉化功能不受影响。

独立 API：

```python
from src.core.db_connector import DatabaseConnector
local = DatabaseConnector("sqlite", path="sample.sqlite")
print(local.list_tables())
data = local.read_table("销售数据")
# MySQL 参数由调用方提供；不要把实际密码硬编码在源码或报告中。
# remote = DatabaseConnector("mysql", host=host, port=3306,
#                            user=user, password=password, database=database)
```

导入记录只保存数据库类型、表名及行列规模。之后可沿用清洗/撤销、缺失诊断、表头汉化、25 种图表、五算法/多模型/聚类画像、Word/Markdown 报告及数据/日志导出。数据库导入作为新会话，不提供撤销到旧数据集；载入后清洗仍可一步撤销。

## 0.9.0 多文件批量导入与合并

在「数据导入」点击「批量导入与合并」，多选至少两个 CSV/XLSX/XLS。后台检查全部文件后，配置窗口列出各文件行列数；Excel 使用首张工作表。已有分析时，先导出需要保留的结果，再勾选「替换当前分析」确认。取消与失败保留当前数据、图表和模型。

- **纵向追加（上下拼）**：按字段名对齐，按选择顺序追加全部记录，不去重；表头不一致使用字段全集并补空值，状态和日志明确提示。`how` 不会让纵向丢字段。
- **横向连接（左右拼）→ 使用共有列关联**：选择全部表共有的关联键，默认第一表的第一列（若共有）；默认 `outer` 保留全部键。`inner` 只保留匹配，`left/right` 按逐次连接的左/右表保留，可能减少记录；界面会提示。非键同名列保留为 `原字段__文件N`，必要时追加下划线消除已有名称冲突，原值不覆盖。
- **横向连接 → 按索引（行位置）拼接**：按各文件读取后的第 1、2…行并排，不代表这些行是同一业务对象。默认 `outer` 保留最长表全部行，较短表补空值；同名列同样保留后缀。不读取 Excel 显示行号为业务索引。

没有共有键时选择按行位置；键含空值、键类型不兼容、两侧均有重复键可能造成多对多膨胀时会停止并说明，不能悄悄改为其他方式。允许一对多/多对一，对应记录可能重复展示；不做隐式去重/汇总。读取沿用原 CSV 编码/分隔符和 Excel 解析口径（如完全空白 CSV 行沿用跳过规则），不自动更改键类型/前导零；需要精确文本标识时应先整理源数据。

确认时后台重新读取并校验，任何文件出错都不提交部分数据。成功作为新数据集载入完整 DataFrame，表格仍只预览前 10 行，摘要展示完整行列数。原清洗、图表、建模、汉化、缺失诊断均使用合并后字段；操作记录可沿用 CSV/TXT 导出及报告。批量导入属于载入新数据，不提供撤销到上一数据集；合并后清洗继续保留一步撤销。

独立 API（不依赖 Tk）：

```python
from src.core.file_converter import batch_import_and_merge
combined = batch_import_and_merge(["a.csv", "b.xlsx"], "concat")
joined = batch_import_and_merge(["a.csv", "b.xlsx"], "merge", on="编号")
# Python API 也支持复合键 on=["编号", "日期"]
positioned = batch_import_and_merge(["a.csv", "b.xlsx"], "merge", use_index=True)
print(combined.attrs["batch_import_report"]["summary"])
```

报告字典包含文件来源、每表行数、连接策略、键、最终规模、对齐/后缀提示及横向列来源。原始文件不写入，无新增依赖。

## 0.8.0 分层主题、缺失诊断与启动通知

四套主题继续在设置页预览/取消/保存。工作台底层、左右卡片、顶部工具栏、状态栏及数据表头现在有独立明暗层级；保留原字体、响应式布局、表格对齐和常规 25 种图表。

「数据清洗 → 缺失值诊断」只诊断，不改数据；右侧「缺失诊断」显示缺失矩阵和按全量数据计算的推荐。图中有色块为有效值、浅块为缺失，最多保序均匀抽取 2000 行及前 60 列，图下注明实际预览范围；推荐不抽样。表格按缺失率降序显示，向下/向右滚动查看全部建议。

规则：缺失率严格 **>60%** 推荐删列；其余有缺失的数值列，**|偏度|>1** 推荐中位数，其他均值；不足 3 个有效样本或偏度不可可靠计算时保守推荐中位数。文本、类别、布尔推荐众数（并列时采用 Pandas 首项）；日期、非有限/复数或统计量溢出留作人工处理。没有缺失的列不处理。推荐是启发式规则，不保证数据无偏或模型效果提高。

先查看推荐，再点击「一键采纳全部推荐」：会在副本上完成所有可执行删列和填充，成功后一次提交到当前会话；人工项不改，失败不提交部分结果。如果全部字段都会删除，会明确拒绝，要求先手动保留字段。采纳后自动重诊断，原日志/质量对比、顶部单步撤销保持可用。数据导入、改名或清洗后旧诊断失效，需重做。「保存诊断图」支持 PNG/JPG/SVG（300 DPI），已有报告入口也会收集当前诊断图。

设置新增「启动时自动检查更新」「发现新版本时弹窗提醒」，默认都开启。保存到同一 preferences.json，兼容旧主题配置并保留未知键；取消不提交开关。自动检查开关用于下次启动，通知开关保存后即生效。加载工作台后延迟 2 秒后台检查一次，不周期轮询；失败/同版/远端较旧均静默。发现新版时，通知开启则显示非模态窗口，关闭则只显示底部新版提示和设置页下载入口。不会自动下载或打开浏览器；手动检查始终即时启动并明确反馈，不受两个开关限制。

本次经授权仅新增 missingno 0.5.2，使用现有 NumPy/Pandas/Matplotlib/Seaborn/SciPy；无其他依赖升级。版本按本轮要求直接从 0.6.0 升至 0.8.0，不虚构 0.7.0 发布。

## 0.6.0 聚类群体画像雷达图

在「智能建模」选择聚类、K-Means，勾选 3–16 个数值特征并完成建模，然后点击「生成群体画像雷达图」。无需重训，使用该模型已保存的原始特征与标签快照，后台生成多簇画像。结果下拉仍可切回聚类散点图、肘部图；画像预览区可向上滚动查看轮廓系数等指标。

统计先按簇计算原始数值特征均值，再逐特征对各簇均值做 `(均值-最小簇均值)/(最大簇均值-最小簇均值)`。跨簇相同的特征记 0；0/1 是本次簇均值中的相对最小/最大，不代表优劣或绝对差异。原始均值仍保存在 `result.cluster_profile.means`，归一化矩阵在 `.normalized`。同一簇若在多个特征上均为最小值，多边形可能退化为线或点，这是该归一化口径的正常表现。

均值忽略缺失和非有限值，不使用训练时填充值；若某字段在任一簇没有可用均值，整列从画像中忽略并说明。画像助手忽略文本、类别及布尔特征并提示；原 K-Means 训练仍仅接受数值，UI 继续将未编码文本置灰。需要至少两个有效簇、3–16 个有效数值特征，输入不足时说明原因并保留原建模结果。

「保存全部图表」继续支持 PNG/JPG/SVG；「生成报告」自动包含已生成的模型画像与统计说明，不增加重复出口。可独立调用 `src.core.model_trainer.compute_cluster_profile(result)` 或 `generate_cluster_profile(result)`；普通可视化雷达图的原统计口径不变。本轮无新增依赖。

## 0.5.0 中文词云与文本分析

在「可视化」的图表类型中选择「词云图 (Word Cloud)」，选择 object/string 文本字段、最大词数（1–1000）与背景颜色，再点击生成。X/Y、大小、数值汇总等不适用参数自动隐藏；没有文本列时词云类型保留可见但置灰，数值列在文本选择中也置灰。首次中文分词可能稍有等待，后台生成会显示处理中并禁用重复操作。

示例文件为 `assets/examples/text_reviews.csv`，可按普通 CSV 导入。它是本项目人工编写的 12 行教学文本，不是真实用户调查；来源说明在同名 `.source.json`。生成后右侧「词频分析」显示前 100 个词，左侧「导出词频 CSV / Excel」保存完整词表。词云图片继续使用原高清导出、复制和 Word/Markdown 报告入口。

分析逐行累计，不自动去重文本；空值、空白和非文本单元格忽略。默认过滤常用停用词、纯标点/纯数字及不足两字符的词，英文合并大小写；使用 jieba 的本地词典，HMM 关闭，随机种子 42 保证相同输入可复现。最多接收 200 万字符，超过上限明确提示先筛选，不悄悄截断。最大词数只限制图片显示，不截断导出的完整词频。词频大小不代表情感倾向、重要性或因果关系。

使用完整 Noto Sans SC 字体（SIL Open Font License 1.1），文件 `assets/fonts/NotoSansSC-Regular.ttf`；授权和来源/哈希同目录保留。不会复制 Windows 微软雅黑用于分发。字体基于 `src.paths` 的 `_MEIPASS` 资源根目录定位，不要求新机器安装该字体。jieba 词典、wordcloud 资源及字体随 EXE 收集；词云背景按用户参数，不随深浅主题强行覆盖。

独立 API：

```python
from src.core.text_analysis import analyze_text
from src.core.chart_generator import generate_wordcloud, save_chart
analysis = analyze_text(df["评论"])
frequencies = analysis.table()  # 词语、词频；完整结果
figure = generate_wordcloud(df["评论"], max_words=100, background_color="white", palette="viridis")
save_chart(figure, "wordcloud.png", dpi=300)
```

## 0.5.0 更新请求链路

手动及启动检查统一读取 `https://api.github.com/repos/Chen-06-call/DataOmni/releases/latest`，从正式 Release 的 tag_name、body 和 assets 提取版本、说明及下载地址，优先安装包，再用主程序资产；缺失资产、草稿、预发布或无效清单按失败处理。`release/update.json` 仍随四件套保留，供手工发布和其他兼容消费者使用，应用不再回落到 raw 域名。

显式读取 Windows 当前用户 Internet Settings 的 ProxyEnable/ProxyServer/ProxyOverride 静态 HTTP/HTTPS 配置，并保留 requests 的环境代理支持；不会修改注册表、代理或系统证书。PAC 自动配置脚本、SOCKS 与企业代理认证协商不在本次支持范围。网络/超时最多再试 2 次，429/临时服务错误有限重试，不做无限等待。

正常请求 `verify=True`。只有 SSLError 后按任务要求，在本次检查的剩余重试中使用 `verify=False`，下次检查恢复验证，不全局关闭 TLS 校验。该回退降低身份验证保证，可能受中间人影响；应用只展示更新提示并由用户主动打开浏览器，不下载或执行程序。失败仍明确提示检查网络，不误报最新版。

本机实测改前 raw 请求失败、API HTTP 200；改后请求 API 一次成功、TLS 正常，当前远端 0.4.0 低于本地 0.5.0，因此显示无需更新。该结果是测试当时的快照；本地打包不代表远端已发布 0.5.0。

## 0.4.0 多模型对比与更新检查（历史功能说明）

在「智能建模」顶部切换「单模型训练 / 多模型对比」。对比支持线性回归与随机森林回归，或逻辑回归与随机森林分类。选择任务后，其他任务的算法保留可见并置灰；至少勾选两个适配算法，再选择目标、特征与测试比例，点击「开始对比」。K-Means 暂无同任务的第二种算法，聚类自动使用单模型模式。

批量训练复制当前数据，复用原训练函数；同一批模型使用相同有效目标样本、测试集比例及随机种子 42，校验测试行号一致。预处理器各自只在训练集拟合，不混入测试数据。回归表展示 R²、RMSE、MAE 等，分类展示准确率、weighted 精确率/召回率/F1；完整指标、训练/测试样本数、目标与特征、口径说明可通过「导出评估结果」保存为 CSV/Excel。

右侧默认显示 R² 或准确率柱状图，下拉选择 RMSE 或 F1 辅助图；「保存全部图表」沿用 PNG/JPG/SVG 导出。主指标和辅助指标分图显示，避免把不同量纲混在同一坐标轴。常量目标的 R² 标为无定义，不能当作 0 分解释。对比仅反映这一次留出集，不是交叉验证或自动选出泛化最佳模型。

对比结果兼容已有报告：顶部「生成报告」包含各模型指标表及两张对比图，模型算法标识为「多模型对比」。批量预测表由同一结果保留并包含「模型」列，脚本可继续调用 export_predictions；界面切回单模型模式不会立即丢弃已生成结果，可用原预测导出入口保存，再点击开始建模才替换。数据清洗/表头变更/重新导入仍会清除过期分析。

常规窗口算法复选项为两列，窄窗口改单列并滚动，适配算法优先显示；小窗口右侧结果区独立滚动，表格仍可水平滚动。四主题、DPI 缩放和后台训练状态沿用原机制，训练失败恢复按钮并说明原因。

独立调用：

```python
from src.core.model_trainer import train_models, export_metrics, export_figures
result = train_models(df, target="目标", features=["特征A", "特征B"],
                      algorithms=["线性回归", "随机森林回归"], task="回归", test_size=.2)
comparison_table = result.metrics  # DataFrame，一行一个模型
export_metrics(result, "comparison.xlsx")
export_figures(result, "charts", ".png")
```

设置页手动检查现在使用明确状态：远端同版显示当前本地版本（如「当前已是最新版本 (v1.0.0)」），有新版显示版本与下载按钮，网络或无效清单显示「检查更新失败，请检查网络连接」。远端版本较旧时明确提示当前版本更高、无需更新。原启动接口仍只提示新版本，失败不打扰工作台；手动检查后台运行，不会自动打开浏览器，只有点击下载按钮才打开远端安装包链接。

## 0.3.0 可视化与智能字段选择

| 图表组 | 可用图表 | 参数与口径 |
|---|---|---|
| 比较与趋势 | 柱状、分组柱状、堆叠柱状、条形、折线、面积、阶梯、茎状 | 分类图 X 为分类、Y 可留空按记录数，选择 Y 后可 mean/sum/median/count；颜色分组可选。趋势图 X/Y 为数值，按 X 排序并对重复 X 汇总，面积为透明叠加 |
| 占比 | 饼图、环形图、树状图 Treemap | 分类标签 X，数值 Y 可选；非负且总和大于 0；按计数或汇总结果分配面积，自定义多色 |
| 分布 | 直方、箱线、小提琴、密度、累积分布、抖动散点、蜂群 | 数值分布或分类 X + 数值 Y；可用的颜色分组随图表显示 |
| 关系 | 散点、气泡、六边形密度 | 数值 X/Y；气泡需非负大小字段，颜色分组可选；六边形颜色表示样本密度 |
| 多变量 | 相关性热力图、散点矩阵、雷达 | 改为滚动复选框；热力图 2–16 个数值字段，矩阵 2–6 个，雷达 3–16 个；全选跳过灰色项 |

数值和分类字段同时出现在单字段列表中；不适配字段置灰，悬停 0.5 秒查看原因。饼图标签禁用数值列、数值 Y 禁用文本列；折线和散点只允许数值 X/Y。数值编码的类别如需作为饼图标签，请先将其转换为分类/文本类型（直接核心 API 保留旧数值频数统计兼容）。Y 留空按记录数，颜色分组留空不分组；不是所有图都需要 X/Y，热力图、矩阵、雷达以勾选字段为准。

建模特征也使用复选列表，可全选或清空；目标 Y 保持可见但禁用并取消勾选，防止泄露。回归及 K-Means 的文本/布尔字段禁用，可先在清洗页独热/标签编码后选择；分类特征保留现有自动编码处理。切换算法、任务或目标会立即刷新可用状态，不改变训练函数本身。

新图均支持当前主题、自定义单色/多色、PNG/JPG/SVG 保存、高清导出、复制以及报告嵌图。相关性采用完整有限样本行上的 Pearson 统计，常数字段无定义处留白；雷达按字段 min–max 后取组均值，图内注明口径。散点矩阵超过 1000 行、蜂群超过 800 行时固定随机种子抽样，图内说明；分类汇总新图只展示前 15 类并注明其余未显示，不把类别均值相加冒充“其他”。旧饼图/柱状图不传新汇总参数的独立调用仍保留原频数及其余合并规则。

独立扩展接口（原参数不变，仅新增关键字参数）：

```python
from src.core.chart_generator import generate_chart, save_chart
fig = generate_chart(df, "相关性热力图", "", features=["数值A", "数值B"], palette="coolwarm")
fig = generate_chart(df, "堆叠柱状图", "类别", "销售额", hue="区域", aggregation="sum")
save_chart(fig, "chart.svg", dpi=300)
```

## 三态表头与清晰预览

数据预览上方有「一键汉化」「自定义汉化」「恢复原文」。一键汉化只读使用用户 stardict.db；自定义可选择字段改名，也可双击数据表表头。空白和重复名称不提交；成功后全部字段控件同步使用新列名，并清除过期图表/模型以重新分析。恢复原文只恢复当前字段的最初名称，保留清洗结果；独热编码产生的新列保留自身名称。改名可单步撤销，操作留在日志。不会用导入快照覆盖清洗后的数据，也不修改源文件。

表格数值靠右、文本/分类靠左、表头居中加粗，增加最小列宽、内容留白、主题细列线与隔行底色。列线随横向滚动和拉伸重绘，四套主题同步。预览只显示前 10 行，报告和建模使用完整当前数据。

## 一键生成分析报告

导入并按需清洗、绘图或建模后，点击顶部「生成报告」，选择 Word (.docx) 或 Markdown (.md)，默认文件名为 `DataOmni_Analysis_Report_YYYYMMDD.docx`。保存对话框可选择格式与文件名；选择 Markdown 时请使用 `.md` 后缀。后台处理时显示进度并禁用重复操作，完成后提示保存路径，不会改动数据、撤销、图表或模型。

报告含数据集名称、实际生成时间、版本、当前行列数、字段类型分布、缺失概览、完整操作记录、当前图表和模型算法/指标/混淆矩阵/口径说明。未生成图或模型时写明「暂无分析结果」；单张 PNG 缺失或损坏会在对应位置说明，不中断其他内容。只使用当前会话仍有效的基础图和模型配套图，不扫描其他数据集、截图或旧目录。Word 中的图片直接嵌入文档，Markdown 图片复制到同级独立资源目录，链接为相对路径，分享时请一起复制该目录。

独立接口示例（不依赖 Tkinter）：

```python
from src.core.report_exporter import ReportExporter, ReportChart

report = ReportExporter(session, chart_paths=[ReportChart("收入分布", "chart.png")],
                        model_result=model_result)  # 图表与模型均可省略
report.export("analysis.docx")
report.export("analysis.md")
```

支持显式 `cleaning_logs`、`model_metrics` 与 `algorithm_name`，便于脚本集成。生成时复制会话与指标；导出采用临时文件再替换，保存失败保留原报告。重复导出 Markdown 创建新的图片资源目录，不删除旧图以免影响已分享的报告。新增运行依赖 `python-docx`，由项目 requirements 与依赖锁管理；打包收集其默认 DOCX 模板。真实样例和 Word 渲染证据见 0.2.0 交付记录。

## 零代码操作流程

1. 点击「体验鸢尾花示例」或「打开 CSV / Excel」。Excel 会先列出工作表，选择后导入；支持 CSV、XLSX、XLS。导入成功才替换当前数据。
2. 「数据预览」只展示前 10 行；「字段与缺失」展示所有字段的类型、缺失数、缺失率、唯一值数量。顶部总行数、字段数、缺失比例始终统计完整数据。
3. 左侧选择目标字段，可用 Ctrl/Shift 多选、「全选字段」或「仅选数值」。均值、中位数、异常值处理与归一化要求所选列均为数值，错误选择会说明原因并保留现有数据。
4. 选择缺失值处理策略后点击「处理缺失值」。自定义值在文本字段中保持文本，在数值字段中解析为有限数值；全部缺失列不能计算均值、中位数或众数，请改用自定义填充。
5. 异常值支持 3σ 原则、箱线图法；「识别异常值」只统计、不修改。「处理异常值」支持删除任意所选列异常的整行，或使用该列正常样本的中位数替换。缺失值不判为异常。
6. 「整行重复值一键去重」检查整行，与目标字段选择无关。归一化、独热编码、标签编码作用于所选字段。归一化映射到 [0,1]，常数列非缺失值变为 0；独热编码将缺失作为单独类别；标签编码按首次出现顺序从 0 编号、缺失为 -1，映射记录于「操作记录」。
7. 向下滚动左侧，选择图表类型及 X 字段，散点图额外选择 Y 字段，点击「生成图表」。分类饼图/柱状图的 Y 留空时按类别频数统计，选择 Y 时按所选方式汇总；直方图、箱线图、散点图要求数值字段。生成后可预览、缩放并保存 PNG、JPEG 或 SVG；可设置 72–1200 DPI，也可复制当前图表到 Windows 剪贴板。
8. 清洗后原图会失效，请重新绘图。「撤销上一步」仅保存一步；「恢复导入数据」恢复本次导入快照，也可以撤销。重新导入会重置历史。退出前用「导出当前数据」保存 CSV 或 XLSX；会话不自动持久化。

## TXT 转 CSV / Excel

点击「TXT 转换」→选择文件→设置编码、分隔符、表头行、数据起始行→「预览前 10 行」。预览成功后才可「转换并导出 CSV / XLSX」或「确认并导入完整数据」。转换导出后仍可直接确认进入清洗绘图。

- 自动编码支持 UTF-8 / UTF-8 BOM、UTF-16、GBK/GB18030，并使用 chardet 辅助判断。ANSI 不是唯一编码：中文 Windows 常用 GBK，西文常用 cp1252；自动判断有歧义时手动选择。
- 自动分隔符支持逗号、制表符、空格、分号、竖线，也支持手动填写单个字符；自定义 `\t` 表示制表符。空格按连续空白拆分，不适合带引号且值内含空格的复杂格式，请改用逗号/制表符。
- 行号按物理文本行，从 **1** 开始。例：第 1 行说明、第 2 行字段、第 3 行单位、第 4 行起数据，应设置表头行 2、数据起始行 4。
- 无表头时勾选「无表头」，并将数据起始行设为实际首行（通常 1）；自动生成 `字段_1` 等名称。
- 改参数或源文件变化后须重新预览。导出、确认会重新解析全部数据，不会只处理预览的 10 行。额外列或坏行会报错，缺少的单元格按缺失值读取。
- CSV 输出 UTF-8 BOM，便于 Excel 打开；XLSX 使用 openpyxl，XLS 只读不写。CSV 不携带原始类型元数据，重新打开时 Pandas 会重新推断类型。

## P3-1：进阶图表、颜色与表头汉化

1. 在「可视化」选择「小提琴图」，X 选分类字段、Y 选数值字段。图形展示各组核密度，内嵌箱线统计；样本不足或常数分组用原始点呈现，不伪造密度。每张图最多 30 类。
2. 选择「气泡图」后出现大小字段与可选分类着色字段。X、Y、大小必须为数值；负大小报错，全零报错，至少需要一个正值。有效数据按相对大小映射至 40–600 的标记面积，图例说明源字段。数值缺失/无穷行跳过并标注，缺失分类显示「（缺失）」。不选择分类时使用统一颜色。
3. 配色可选预设分类色盘/渐变色带（Blues、viridis、plasma、coolwarm、tab10 等），或点击「自定义颜色…」。单色用于柱状、直方、箱线、散点、无分类气泡及统一色小提琴；饼图、分类气泡与多色小提琴使用分类色盘。对话框内「选择颜色…」调用系统颜色选择器，也可输入颜色名称或 #RRGGBB；应用才生效，取消不改变原图。分类色不足时循环使用，取消勾选恢复预设方案。预览随参数更新，PNG/JPG/SVG 导出保留颜色与当前图表背景。
4. 导入英文表头数据后，点击右侧顶部「一键汉化表头」。应用只读使用用户提供的 `assets/stardict.db`（`stardict` 表的 word/sw/translation 列），不再使用生成的 JSON 英文词典。先按完整词/短语查词（不区分大小写），再规范化大小写、空格和符号并查询现有索引；无完整短语时，只有组成词全部命中才组合中文，括号单位原样保留。规范化有歧义时不随意挑词，未知字段及已有中文/数字列名保留；冲突追加 `_2`、`_3` 等后缀。译名取本地词条的首个中文义项，复合修饰词优先取形容词义，不能保证领域多义词都符合业务含义，可撤销后调整。
5. 汉化不改数据值、行数、索引、原始快照或源文件。清洗/绘图/建模字段与表格同步更新，旧模型及图表失效；保留一次撤销并记录表头映射日志。无匹配时不覆盖已有撤销状态。只有表头被汉化，单元格英文内容仍保留。

独立调用保持原有参数兼容，新增参数全部为可选关键字：

```python
from src.core.chart_generator import generate_chart, save_chart
from src.core.data_session import DataSession

session = DataSession()
session.load(df, "my_data.csv")
mapping = session.translate_headers()  # 默认读取本地词典，可撤销
fig = generate_chart(session.current, "bubble", x="年龄", y="收入",
                     size="人口", hue="种类", colors=["#0f62fe", "#ff832b"])
save_chart(fig, "bubble.svg")
```

绘图函数仍通用，不绑定以上示例字段。`color` 控制单色，`colors` 是分类颜色列表，`palette` 为预设色盘名；分类图优先使用 `colors`，单色图优先使用 `color`。

## 模块与接口

| 文件 | 职责与主要接口 |
|---|---|
| `src/core/file_converter.py` | `read_file`、`read_text`、`convert_txt`、`export_data`、`excel_sheets`、`summarize_data` |
| `src/core/data_cleaner.py` | `handle_missing`、`detect_outliers`、`handle_outliers`、`remove_duplicates`、`normalize_data`、`one_hot_encode`、`label_encode` |
| `src/core/chart_generator.py` | `generate_chart` 返回 Matplotlib Figure，`save_chart` 保存图片 |
| `src/core/data_session.py` | 当前 DataFrame、原始快照、一步撤销、操作文字 |
| `src/core/header_translator.py` / `src/core/stardict_dictionary.py` / `assets/stardict.db` | 只读、按需查询用户本地 StarDict 词典，提取译义并安全重命名 |
| `src/core/model_trainer.py` | 独立的回归、分类、聚类训练，评估图表及结果导出 |
| `src/ui/model_gui.py` | 智能建模控件、异步训练和结果预览/导出 |
| `src/ui/main_gui.py` | Tkinter 布局、输入校验、按钮绑定、后台任务结果提交 |
| `src/version.py` | 唯一版本来源、发布日期、说明与下载地址 |
| `src/core/updater.py` | 标准库后台更新检查、清单校验、主线程结果通知 |
| `build.py` / `installer.nsi` | PyInstaller 单文件构建、NSIS 当前用户安装包及四件套校验 |
| `tests/frozen_smoke.py` | 隔离环境下源码与 EXE 共用的离线功能验收 |
| `src/ui/ui_widgets.py` | DPI 感知、图标、Tooltip 及 Grid 行列辅助，仅作用于界面 |
| `src/ui/settings_frame.py` | 主窗口设置视图、主题事务、手动后台更新及词典状态 |
| `src/paths.py` | 统一源码与单文件冻结资源路径 |
| `assets/DataOmni.ico` / `assets/DataOmni.png` | 软件专属多尺寸图标及品牌源图 |
| `tools/generate_icon.py` / `tools/inspect_modern_ui.py` | 图标生成、真实 Tk 截图与缩放布局记录 |

清洗函数成功返回新 DataFrame，不修改输入；`label_encode` 返回 `(DataFrame, mapping)`；异常识别返回逐单元格布尔 DataFrame。业务函数不读取 GUI 状态、没有固定数据集字段，可由第二阶段建模模块直接复用。

```python
from src.core.file_converter import read_file, export_data
from src.core.data_cleaner import handle_missing, normalize_data
from src.core.chart_generator import generate_chart, save_chart

df = read_file("my_data.xlsx", sheet_name=0)
df = handle_missing(df, "median", columns=["收入"])
df = normalize_data(df, columns=["收入"])
fig = generate_chart(df, "hist", x="收入")
save_chart(fig, "收入分布.png")
export_data(df, "cleaned.xlsx")
```

`read_text`/`convert_txt` 的关键参数：`delimiter=None` 自动、`encoding=None` 自动、`header_row=1`、`data_start_row=None` 紧随表头、`nrows=None` 完整读取。

## 示例与验证

`assets/examples/iris.csv` 是 [UCI Iris 官方公开数据](https://archive.ics.uci.edu/dataset/53/iris)，150 行、5 列，作者 R. A. Fisher；仅将表头翻译成中文并转为 UTF-8 BOM CSV。来源、下载日期、原始 SHA-256 见 `assets/examples/iris.source.json`。课程演示使用请保留来源与 CC BY 4.0 署名。

```powershell
# 完整离线验收（含真实 Tk 窗口）；生成文件均在草稿/release-validation/
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
# 只运行独立建模测试，不弹出 Tk 窗口
.\.venv\Scripts\python.exe -X utf8 -B tests\test_stage2.py
```

### 智能建模

1. 先在「数据预览」页导入或清洗数据，再切换到「智能建模」。建模直接使用会话中的当前 DataFrame；再次导入或执行清洗后，旧结果会清除。
2. 回归选择数值目标字段及特征，算法可选线性回归或随机森林回归；分类可选逻辑回归或随机森林分类。训练/测试比例指测试集百分比，允许 5%–50%。数值和类别特征会分别填补缺失、缩放或独热编码，预处理只在训练集拟合。
3. 分类目标按首次出现顺序自动编码；二分类 ROC 以编码 1 为正类，具体标签写在说明中。精确率、召回率和 F1 使用 weighted 平均；多分类 ROC 使用 OvR 曲线并展示有正负样本类别的宏平均 AUC，测试集类别不足时会在备注中解释无法计算的指标。
4. 聚类选择数值特征并设置 K；全部特征缺失的行会跳过，其余缺失值用中位数填补并标准化。支持二维特征直接展示或多特征 PCA 降维，提供轮廓系数、各簇样本数及肘部法则图。轮廓系数最多使用固定种子抽样 2000 行；抽样未覆盖足够簇时标记不可计算，聚类标签仍有效。
5. 运行后可切换预览配套图表；「导出评估结果」和「导出预测 / 聚类结果」支持 CSV/XLSX。先选择 PNG/JPG/SVG 格式，再点「保存全部图表」选择目录。监督预测仅包括留出的测试集行；导出含任务、算法、当前行号及指标说明。

模型接口可脱离 GUI 使用：`train_regression`、`train_classification`、`train_clustering` 均接收 DataFrame 和字段名，返回 `ModelResult`；`export_metrics`、`export_predictions`、`export_figures` 可独立导出。

### 辅助优化

1. 清洗或编码后切换到「辅助优化」页，可查看当前数据与导入快照的行数、列数、缺失值、缺失行、重复值和完整率对比。
2. 每次清洗提交前会保存一份快照；点击顶部「撤销上一步」只恢复最近一步。没有可撤销快照时会提示，不会修改数据。
3. 操作记录包含时间、操作类型、字段、参数及清洗前后关键指标，可在辅助优化页导出 CSV 或 TXT。建模评估结果沿用「导出评估结果」接口，避免产生第二套格式。
4. 生成基础图表后，可设置标题、X/Y 轴名称、配色方案；输入变化会自动刷新预览。设置导出 DPI（72–1200）后，可将当前单图保存为 PNG、JPG 或 SVG。
5. 「复制图表到剪贴板」在 Windows 上写入位图剪贴板；其他平台会给出明确失败提示，不影响图表保存。

基础回归包含 8 项第一阶段业务测试、13 项独立建模测试、3 项第三阶段辅助函数测试、8 项真实 Tk GUI 测试；另有主题、更新和发布测试。使用 Scikit-learn 内置公开 Iris、Diabetes、Breast Cancer 数据，离线覆盖五种算法、二分类/多分类 ROC、混合类别特征、缺失数据、训练集预处理隔离、质量对比、撤销、日志 CSV/TXT、450 DPI PNG/JPG/SVG 及错误提示。测试源码现统一位于 `tests/`，输出位于 `草稿/release-validation/`；不向 release 写测试文件。GUI 文件对话框由自动化替换返回值；宽屏、窄屏、最小尺寸界面截图保留在 `草稿/screenshots/ui_refresh_*.png`。

## 打包与更新

当前产物、哈希与冻结启动验证见 [0.2.0 交付报告](RELEASE_DELIVERY_0.2.0.md)。历史安装/卸载验证保留在 [0.0.0 交付报告](RELEASE_DELIVERY_0.0.0.md)。

`src/version.py` 是唯一运行版本来源。下次发版时更新其中的版本、日期与说明，并同步 `CHANGELOG.md`；构建脚本会自动写入 EXE/安装包 Windows 文件属性、SHA-256 和更新清单。

构建环境为 Python 3.13、项目 `.venv`、`requirements-lock.txt` 运行依赖、`requirements-build.txt` 构建依赖及已安装的 NSIS。PyInstaller 仅用于构建，程序运行不需要它。脚本不自动联网安装工具；首次安装构建依赖需经授权。

PyInstaller 使用 `--icon assets/DataOmni.ico`，并将 ICO 与 assets 目录放入单文件资源；安装包同步使用该图标。修改图标后可用 `tools/generate_icon.py` 重生成，无需新增图形依赖（Pillow 已由现有绘图依赖提供）。

P3-1 构建收集用户提供的 `assets/stardict.db`，并显式包含 SVG/PDF 导出后端，避免冻结后动态加载遗漏。冻结自检新增词典汉化、小提琴/气泡自定义色盘和 PNG/JPG/SVG 导出。该数据库为 851,288,064 字节（约 812 MiB），不整库加载、不写入或创建索引；单文件包将包含它，体积与首次解包耗时相应增加。源码运行需保留数据库在 assets 目录；缺失/格式不符会提示，绝不回退到另一份英文词表。

```powershell
# 先运行 tests 中的全部回归，再构建。编译器不在 PATH 时显式指定路径。
.\.venv\Scripts\python.exe -X utf8 -B build.py --makensis "D:\Language\C++\w64devkit\bin\makensis.exe" --publish
# 仅检查最终四件套并从隔离工作目录运行 EXE 自检
.\.venv\Scripts\python.exe -X utf8 -B build.py --verify-only
```

不加 `--publish` 时产物仅写入 `草稿/build/<时间>/candidate/`。加上该参数后，EXE 自检和安装包编译、校验全部成功才将旧 release 移入 `草稿/回收站/release-<时间>/` 并替换。失败不会先清空旧目录。release 最终只有 `DataOmni.exe`、`DataOmni.exe.sha256`、`DataOmni-Setup.exe`、`update.json`；日志、自检输出和构建记录都在草稿中。

更新地址：`https://raw.githubusercontent.com/Chen-06-call/DataOmni/main/release/update.json`。启动 1.5 秒后在后台检查一次，单次网络操作超时 5 秒；同版、旧版、网络和格式错误均静默。仅接受三段数字正式版本及本项目 HTTPS GitHub Release 地址。发现新版本时显示说明，点击「前往下载新版本」才打开系统浏览器，不下载或运行安装包。

本地构建不代表远端已发布。请手动将 `release/update.json` 提交至 GitHub `main` 分支，创建 `v0.2.0` Release 并上传 `DataOmni.exe`、`DataOmni.exe.sha256` 和 `DataOmni-Setup.exe`，使清单中的下载地址真实可用。后续版本需使用对应标签和下载链接。

`.gitignore` 按目录忽略虚拟环境、缓存、草稿、构建和验证输出，保留 `assets/examples/iris.csv`、文档图片与四个发布文件。已经跟踪的生成文件需要一次性取消跟踪；本轮这些索引变更保留待用户审阅、提交，不自动提交或推送，也不会抹去原有源码改动。

## 原型边界

- 当前发布目标为 Windows 64 位；已建立 `src/version.py`、PyInstaller 单文件和 NSIS 安装包流程。尚未进行独立物理新机器、Windows Sandbox 或其他操作系统验收。
- 图表渲染和数据概览更新仍在主线程，超大数据会有等待；全量读取与三份数据快照需要内存，不是大数据引擎。未做百万行基准测试。
- 分类图默认最多展示 15 类，尾部合并，不丢失频数；类别缺失不参与占比。数值图会跳过缺失与无穷值，并标注跳过行数。独热编码每字段最多 200 类，防止误选连续数值产生过多列。
- Excel 公式由读取引擎读取已缓存值，不运行 Excel 计算；加密/损坏文件、特殊复杂工作簿不保证支持。Excel 写出受到其自身行列数上限限制，失败保留原目标文件。
- Tkinter 不能精确实现字距，中文字体按本机可用字体回退。已在真实 Tk 窗口验证 1440×900、1120×760、1040×700 三档布局及建模控件边界，并保存对应截图；纯人工鼠标/键盘、屏幕阅读器与其他机器验收仍未覆盖。
- 当前 Seaborn/Matplotlib 箱线图、Pandas/xlrd 会发出上游弃用警告，本机功能验证通过；不代表未来大版本继续兼容，建议使用锁定依赖。

本阶段未包含 PDF/Word 分析报告、自动调参和跨平台安装包。大样本建模会占用本机 CPU/内存；当前随机森林固定 200 棵树，未完成超大数据压力测试。剪贴板复制当前只实现 Windows CF_DIB，Linux/macOS 需要使用图片文件导出。
