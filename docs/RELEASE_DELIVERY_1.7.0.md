# DataOmni 1.7.0 交互 HTML 看板与中文情感分析

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-14（Asia/Hong_Kong）。版本：1.6.1 → 1.7.0。

## 1. 修改文件与依赖

| 文件（相对项目根目录） | 内容 |
|---|---|
| src/core/chart_generator.py | generate_interactive_dashboard 公共入口，延迟导入看板模块 |
| src/core/interactive_dashboard.py | Express 图形 + make_subplots 2×2；本地内嵌 JS、统计口径、主题和浏览器打开 |
| src/core/data_cleaner.py | analyze_sentiment 纯函数：分数、阈值标签、输入与覆盖校验 |
| src/ui/main_gui.py | 显眼看板按钮、文本选择配置、后台情感分析、可撤销提交及比例图 |
| requirements.txt、requirements-lock.txt | 新增 Plotly 与 SnowNLP 的范围和实际安装版本 |
| build.py | 收集 Plotly 静态资源及 SnowNLP 模型数据、显式隐藏导入 |
| src/version.py | 唯一版本来源 1.7.0，日期与发布说明 |
| tests/test_v170.py、tests/frozen_smoke.py | 13 项新增回归、冻结程序实际按钮及模型资源自检 |
| tools/capture_v170.py | 实际 Tk 截图、教学样例、表格/图片/报告导出及撤销验证 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用、统计范围、设计和当前发布入口 |

用户已明确授权安装到项目 .venv，实际安装 Plotly 6.9.0、SnowNLP 0.12.3，未更改系统 Python。复用已安装 narwhals/packaging，未升级原核心框架或更换打包链。核心清洗、会话、训练、组合、PCA 与离线预测的既有接口保持不变。

正式产物在 release；截图、HTML、教学数据表/报告及验证日志在草稿/release-1.7.0。没有执行 Git 命令、GitHub/API 访问或远端上传。

## 2. 版本与功能说明

src/version.py 为唯一版本源，1.6.1 → 1.7.0，日期 2026-12-14。标题、设置、PE 版本、安装包与 build.py 自动生成的 update.json 复用，下载地址指向 v1.7.0。历史版本记录保留原事实。

可视化页点击“生成网页交互看板”，按当前表自动选择类别、数值与散点字段；2×2 包含类别频次、数值直方图、类别着色散点与趋势折线。默认趋势按原始行号，不把任意分类字段当成时间；API 可指定日期/数值时间并排序。仅有数值表时类别使用“全部记录”，仅一个数值字段时散点两轴复用；无数值或全无效数值给出中文错误。

看板由 Plotly Express 图形 traces 放入 make_subplots，使用 plotly_white/dark 跟随软件深浅主题。悬浮可见字段值与原始行号，拖拽缩放、双击复位、图例隐藏分类、工具栏重置均可用；四图各自交互，不宣称联动筛选。

HTML 自包含 Plotly.js，不加载 CDN，默认保存系统临时目录再用 webbrowser.open 打开；状态栏给出路径，并保留 dashboard_path。浏览器打开失败仍保留 HTML 并提示手动打开。需长期分享可复制 HTML，文件内包含所展示的数据，因此应按用户自身数据保密要求分享。

频次按全表取 Top 20，分布按全部有限值；散点/趋势各最多 10,000 点均匀抽样，图上说明全量/显示数。散点最多 12 个主要颜色分类，其余合并着色，但 hover 保留原类别。字段和类别文字经转义，不能作为 HTML 标签执行。内部角色表兼容 x/y/值字段复用及源表内部同名字段，不写入原表。

清洗页“文本情感分析”选择文本列，以 SnowNLP 逐行得到 0–1 分数，严格 >0.6 正向、<0.4 负向，0.4/0.6 均为中性。缺失/空白/非文本单元格分数为空、标签中性，图中说明该口径。存在 Sentiment_Score 或 Sentiment_Label 时阻止覆盖，要求先重命名。数值字段不能作为文本分析输入，损坏/无效模型分数会提示错误，不部分提交。

新增两列作为一次 session.commit 清洗操作，带字段/阈值日志，可单步撤销。分析、Figure 生成、快照/质量统计在后台，主线程只刷新控件与显示结果；图表显示数量和比例标签，保留 PNG/JPG/SVG、剪贴板、Word/Markdown 报告路径。防抖普通预览不会覆盖情感图。

## 3. 构建产物

命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。沿用 PyInstaller onefile/noconsole、图标与 NSIS。先隔离自检候选 EXE，再生成安装包并备份替换旧 release。

最终 release 仅包含以下四个文件，无子目录。EXE 与安装包的 Windows 文件版本均为 1.7.0。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 398,439,940 | 931aa7f7676dd2b3b5701db8033bb622c67b056573462408f500769e4e1e024e |
| DataOmni.exe | 405,276,807 | 707c00ddc18481f06151fd7a4b194ee0e8618d37bbd7a7c160f8e78c5b820139 |
| DataOmni.exe.sha256 | 80 | d735ecf8ba553f6e62487fcadeea6495c0fbe8b49528a42c7fc24bad2da7b15d |
| update.json | 362 | d0c12b70c2434808ed1001610f9fe143430df023fe376a65f977f3115ce07f53 |

## 4. 验证与截图

全量回归 317 项全部通过（原有 304 项 + 新增 13 项），耗时 238.830 秒；详见 regression-final.log。

- 初版定向测试揭示频次索引命名错误、Plotly Unicode 转义断言和旧 patch 路径；已修复并重跑，没有降低产品验收。扩展定向 13 项全部通过。
- 离线四图、深色配置、同一数值字段复用、有限值/缺失、字段不足、高基数/大数据上限、HTML 转义、没有远程 script src、浏览器失败保留文件通过。
- SnowNLP 真实评分、标签计数、0.4/0.6 阈值、非文本空值、列冲突、错误原子性、输入不变通过。
- 实际 Tk 看板后台按钮、情感配置后台提交、错误恢复、撤销及数据状态保持通过；原有 UI/数据/模型/图表/报告回归继续通过。
- 浏览器实际打开 Iris HTML：四子图可见，悬浮显示 Iris-setosa、萼片长度 5.7、萼片宽度 4.4、原始行号 16；拖拽后坐标刻度改变，Reset axes 后恢复，保存悬浮截图。
- 没有操作用户当前 Edge 页面的业务内容：遇到用户活动/最小化后停止该窗口输入，改用独立测试浏览器查看本地文件。测试用 127.0.0.1 临时静态服务仅为浏览器工具访问，不是产品运行依赖。
- Python 编译、语法与行尾空格检查通过。

截图与样例位于草稿/release-1.7.0：

1. screenshots/01_dashboard_hover.jpg：浏览器真实四图看板与悬浮字段提示。
2. screenshots/02_sentiment_distribution_1440x900.png：情感条形图，显示数量与比例。
3. screenshots/03_sentiment_columns_1440x900.png：预览中新增 Sentiment_Score 与 Sentiment_Label。
4. iris_dashboard.html、iris_dashboard_dark.html：可离线打开的浅/深看板。
5. sentiment_results.xlsx、sentiment_distribution.png、sentiment_report.docx/.md 与图片资源目录：实际导出样例。
6. screenshots/04_frozen_dashboard.jpg：实际冻结 EXE 按钮生成的 HTML，在独立浏览器中打开后保存；四子图与中文标签显示正常。

看板使用项目内置公开 Iris。中文评论为人工编写的 12 条教学文本，不是真实调查；模型结果正向 5、中性 2、负向 5，即 41.7%/16.7%/41.7%，仅用于功能演示，不能推断总体用户情感。

冻结 EXE 自检通过：Plotly 内嵌 JS 离线看板生成、实际按钮打开系统浏览器、SnowNLP 本地模型、情感结果列与撤销通过，原有组合与报告流程继续通过；既有离线预测等流程继续通过。冻结 EXE 生成的 HTML 已另用独立浏览器确认四图及中文标签正常。最终正式 EXE 启动通过：标题版本 1.7.0、默认最大化、图标存在，正常关闭退出码 0。临时静态验证服务和测试标签页已关闭。

证据：草稿/release-1.7.0/regression-final.log、static-checks.json、ui-evidence.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。

## 5. 限制

SnowNLP 是通用预训练情感模型，不保证领域、反讽、极短文本准确性；未作真实业务语料精度评估。空白/非文本归中性会影响比例，图中明确标注，分数为空便于用户筛选。当前逐行后台执行，不是 GPU 或并行批处理模型。

HTML 为自包含数据副本，不与后续工作台更新同步；浏览器看板不作为动态图嵌入 Word，情感 Matplotlib 图可沿用原报告入口。默认临时目录由系统管理，长期保存应复制文件。看板只需本地浏览器和生成文件，不需要联网或独立服务器。

验证为本机 Windows 的 Tk、真实浏览器与隔离 Python 路径/临时配置下冻结程序，不等同另一台物理机器/全新虚拟机；未实际安装/卸载或验收真实远端 MySQL。

## 6. 回滚

本次 source-before 在实现中途创建，只有部分文件的阶段快照，不是完整原始 1.6.1 基线，不可整目录覆盖回滚。源码应只按本次列出的函数、入口、依赖和测试变更逐项回退，保留其他用户未提交内容；source-delivered 与 static-checks.json 可核对交付源码。不得删除原始用户数据。

旧版 1.6.1 四件套完整备份位置：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261214-115312-598137。需要回退时先另存当前 release，再整体恢复备份四件套，避免 EXE、校验文件与清单混用。

## 7. 手动 Git 建议

建议提交说明：发布 1.7.0：新增离线交互看板与中文情感分析。

建议标签：1.7.0-交互看板与情感分析。

仅供用户手动操作，本次没有执行 Git 命令、提交、推送或远端发布。
