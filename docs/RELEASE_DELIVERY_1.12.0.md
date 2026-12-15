# DataOmni 1.12.0 业务模板与报告增强交付

本地发布完成于 2026-12-15。RFM 客户分层、时间序列重采样、报告内容勾选与三套模板已接入现有后台任务和四主题界面。未新增依赖。源码版本、Windows 文件版本和更新清单均为 1.12.0。本次构建保存在本地，尚未上传 GitHub。

**功能与统计口径**

RFM 入口位于右侧「高级算法 → RFM 客户分层」。R 按日历天统计距最近消费的天数，F 按有效交易行数统计，M 按交易金额求和。基准日默认采用数据集最大有效日期，也可手动填写。评分采用平均名次分位区间，相同值同分，R 越小分数越高，F/M 越大分数越高。内置客户标签规则用于探索分层，实际业务应结合客户生命周期解释。无金额时按 RF 两项评分，总分 2–10，金额存在时总分 3–15。

日期无效、客户标识为空和基准日之后的交易会跳过并给出数量。金额列非数值会提示先清洗，也可不选择金额按 RF 分层。结果保留当前交易数据，分别展示客户汇总、客户明细和分层图，支持 CSV/Excel、PNG/JPG/SVG 以及加入报告。

时间序列入口位于「高级算法 → 时间序列」。支持日、周、月、季度、年及求和、均值、计数、最大/最小。周以周日、月/季度/年以期末日期标记。移动平均按所选粒度的期数计算。未选择数值列时按交易记录计数。无效日期会跳过并计数，数据变化会清理过期业务结果。

顶部「生成报告」先打开章节与内容配置，可独立选择日志、普通图、模型信息/指标/混淆矩阵/解释图、高级算法、业务汇总/明细/图表和情感分析。内容取消后不会写入报告，全部取消的状态再次打开及会话恢复后仍保留。配置预览不再复制活动 Figure，导出前才快照图表。Word 内嵌 PNG，Markdown 使用独立同级资源目录和相对引用。

三套模板分别限制每张报告表格最多展示 20、100、1000 行，并在界面预览和报告中说明。完整业务明细可单独导出 CSV/Excel。报告数字为显示精度，原始分析与数据导出的精度保持不变。

**验证结果**

| 检查内容 | 结果与证据 |
| --- | --- |
| 全量回归 | 411 项全部通过，含本版新增 14 项，耗时 363.703 秒。见 [完整日志](../草稿/v1120-regression-final.log) |
| 报告及关联功能复核 | 69 项通过，涵盖 PCA、组合图、多视图及新版报告流程。见 [针对性日志](../草稿/v1120-final-targeted.log) |
| RFM 异常场景 | 缺客户列、无法解析日期、无金额、空客户标识、非法金额、基准日之后交易、重复索引和同值评分均有测试 |
| 重采样异常场景 | 五种粒度、五种聚合、无金额计数、无效日期跳过、非数值忽略与移动窗口参数校验均通过 |
| 四主题 | 真实 Tk 页面、报告配置窗口与业务图表换肤通过，已保存四主题截图 |
| 冻结 EXE | 去除项目 Python 环境和 PATH 的隔离目录自检通过，包含真实 RFM/RF、时间序列、双图 Word/Markdown 和 Excel/CSV 导出 |
| 普通启动 | 最终 EXE 的正常启动、窗口图标和退出验证通过，退出码为 0。自检也验证默认最大化 |
| 报告实际排版 | 使用本机 Microsoft Word 打开并原生导出 PDF，逐页检查精简版 3 页、标准版 5 页、详细版 5 页；每份含两张图 |
| 资源与依赖 | 未新增依赖，按需导入检查通过。保留 Plotly.js、分词/情感模型、中文字体、图标、示例；无旧词典、无用训练文本及扩展资源 |

最终运行证据见 [Windows 验证结果](../草稿/release-1.12.0/windows-final/windows-result.json) 和 [交付核验 JSON](../草稿/release-1.12.0/delivery-evidence.json)。Word 的 COM 自动化在本机未能稳定打开文档，本次实际排版验收通过 Word 原生界面完成，PDF 和逐页 PNG 已保留。

**界面截图与示例**

以下界面截图均为真实程序窗口，尺寸为 1440×900。

| 画面 | 文件 |
| --- | --- |
| RFM 汇总及分层图 | [截图](../草稿/release-1.12.0/01_rfm_summary_1440x900.png) |
| RFM 客户明细 | [截图](../草稿/release-1.12.0/02_rfm_detail_1440x900.png) |
| 时间序列汇总与移动平均 | [截图](../草稿/release-1.12.0/03_timeseries_1440x900.png) |
| 报告章节、具体内容及模板预览 | [截图](../草稿/release-1.12.0/04_report_config_1440x900.png) |
| IBM 浅色 | [截图](../草稿/release-1.12.0/05_report_theme_ibm_light_1440x900.png) |
| IBM 深色 | [截图](../草稿/release-1.12.0/05_report_theme_ibm_dark_1440x900.png) |
| 暖白浅色 | [截图](../草稿/release-1.12.0/05_report_theme_warm_light_1440x900.png) |
| 暖白深色 | [截图](../草稿/release-1.12.0/05_report_theme_warm_dark_1440x900.png) |

![功能截图总览](../草稿/release-1.12.0/overview_1440x900.png)

示例包含 531 笔记录，其中一笔日期无效，分析得到 60 位客户和 10 个月度时间点。明细数据及图表位于 [示例目录](../草稿/release-1.12.0)。

| 模板 | Word | Markdown | Word 原生排版 PDF |
| --- | --- | --- | --- |
| 精简版 | [DOCX](../草稿/release-1.12.0/DataOmni业务分析_精简版.docx) | [MD](../草稿/release-1.12.0/DataOmni业务分析_精简版.md) | [3 页 PDF](../草稿/release-1.12.0/DataOmni业务分析_精简版.pdf) |
| 标准版 | [DOCX](../草稿/release-1.12.0/DataOmni业务分析_标准版.docx) | [MD](../草稿/release-1.12.0/DataOmni业务分析_标准版.md) | [5 页 PDF](../草稿/release-1.12.0/DataOmni业务分析_标准版.pdf) |
| 详细版 | [DOCX](../草稿/release-1.12.0/DataOmni业务分析_详细版.docx) | [MD](../草稿/release-1.12.0/DataOmni业务分析_详细版.md) | [5 页 PDF](../草稿/release-1.12.0/DataOmni业务分析_详细版.pdf) |

![Word 中的客户明细与分层汇总](../草稿/release-1.12.0/word-compact-final/page-2.png)

![Word 中的时间趋势及业务插图](../草稿/release-1.12.0/word-compact-final/page-3.png)

**最终 release 仅包含四个文件**

| 文件 | 当前字节数 | 相比 1.11.0 |
| --- | ---: | ---: |
| DataOmni.exe | 143,939,974 | +41,480，约 +0.029% |
| DataOmni-Setup.exe | 142,646,250 | +40,570，约 +0.028% |
| DataOmni.exe.sha256 | 80 | 无变化 |
| update.json | 341 | 版本和下载地址已指向 v1.12.0 |

DataOmni.exe 的 SHA-256 为

```text
6a546d7f9d8fbbcd269eef4b0d4a5639a7b47e1753e6df68253bca14d85bafac
```

DataOmni-Setup.exe 的 SHA-256 为

```text
914827f5c394f5c1bff6f5afab536dd4cc09d1de2809db303d8c4e25799cc374
```

旧 release 已由 build.py 移至项目「草稿/回收站」，可按需回退。打包和核验命令如下，均从项目根目录执行。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p 'test*.py'
.\.venv\Scripts\python.exe -X utf8 build.py --publish
.\.venv\Scripts\python.exe -X utf8 tools\verify_windows_release.py --capture --output 草稿\release-1.12.0\windows-final
.\.venv\Scripts\python.exe -X utf8 tools\verify_v1120_delivery.py
```
