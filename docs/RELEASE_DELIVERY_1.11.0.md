# DataOmni 1.11.0 工程化与体验打磨交付

日期：2026-12-14。基于本地 v1.10.1，版本唯一来源 `src/version.py` 更新为 **1.11.0**；保留原有业务流程、高 DPI、自定义汉化/恢复原文、多视图、组合图、建模、报告与静默更新。本次无新增依赖，沿用 Python/Tkinter、PyInstaller 单文件与 NSIS。本地四件套已更新，未上传远端。

## 1. 完成内容与修改文件

| 功能 | 实现与使用方式 |
|---|---|
| 清洗模板 | `src/core/workflow_templates.py`、`data_session.py`、`src/ui/engineering_tools.py`。清洗页可保存、命名、覆盖、查看、删除模板；支持去重、缺失/异常、多值拆分、分箱、交叉、脱敏、编码与改名。新数据逐步校验、全部成功后原子提交，日志列明每步，一步撤销整个重放。 |
| 图表样式 | 保存标题、轴名、配色/色盘、尺寸与 DPI；下拉一键套用，支持覆盖/删除。普通图、组合图与批量配置保留样式快照；预览随窗口拉伸，导出使用模板尺寸。 |
| 模型解释 | `model_trainer.py`、`model_gui.py`：线性系数自动随单模型训练生成；解释按钮后台计算置换重要性，选择 1–2 个数值特征可选 PDP。图表进入模型下拉、图片保存和分析报告。 |
| 抽样与切分导出 | `src/core/sampling.py`：随机/分层、比例/数量、种子；可独立导出或可撤销载入。训练/测试集按本次训练真实行位置分别导出 CSV/Excel，旁写 `.split.json` 记录文件名、比例、种子。 |
| 图表工具箱 | 图表区统一工具箱集中高清 PNG/JPG/SVG、复制、报告、样式、删除/清空视图及网页看板说明；移除左侧重复导出/复制入口和旧缓存栏的独立删除/清空按钮，功能均保留。 |
| 最近文件与恢复 | `src/core/user_workspace.py`：最近 15 个本地成功导入文件含路径/时间/工作表；后台原子快照与退出前保存，启动提示恢复/丢弃。恢复数据、原始/上一步、表头身份、日志、筛选基表与当前配置；设置可关闭并删除临时文件。 |
| 提示与诊断 | `src/ui/friendly_errors.py`：缺列、无数据、类型、文件占用、连接失败等给出下一步建议；技术异常仅写轮转诊断日志。 |
| 四主题弹窗 | `themed_dialogs.py`、`themed_files.py` 和统一主题遍历：确认/消息、文件/多选/保存/目录/颜色选择、菜单、模板、恢复、进度与配置窗使用四套主题。正式入口安装主题弹窗适配。 |
| 启动与体积 | `src/core/lazy_import.py` 延迟 Seaborn/模型模块；PCA/Plotly/词云/Apriori/SnowNLP 按需加载。`build.py` 与 `tools/build_hooks/` 精确收集推理资源。 |
| 验证与文档 | `tests/test_v1110.py` 新增 25 项；更新 `test_stage2.py` 的新系数图数量预期与 `tests/frozen_smoke.py`。README/CHANGELOG/版本/清单同步；截图、原版备份、测量和详细日志放在 `草稿/release-1.11.0/`。 |

用户目录默认 `%APPDATA%/DataOmni/`，包含 `templates.json`、`recent.json`、`preferences.json`、`session.recovery`、`recovery.key` 与 `diagnostics.log`。模板不保存数据；恢复配置不保存数据库密码。

## 2. 版本与最终四件套

版本 **1.10.1 → 1.11.0**。`release/update.json` 的 version、说明和 v1.11.0 下载地址已同步；EXE 与安装包属性由构建脚本统一写入。release 恰好包含以下四个文件，PE 标记、大小、SHA-256 侧车和清单校验通过：

| 文件 | 字节 | 大小 |
|---|---:|---:|
| DataOmni-Setup.exe | 142,605,680 | 136.00 MiB |
| DataOmni.exe | 143,898,494 | 137.23 MiB |
| DataOmni.exe.sha256 | 80 | 0.00 MiB |
| update.json | 372 | 0.00 MiB |

EXE SHA-256：

`4a963c7e637be332dcb72589674d40486c2f3153abb8757b6f5edba9373f3928`

安装包 SHA-256：

`9d6a5b6436a0a88f69b670e6029e52d8f7bbe05323d6537b962c90f29bb1572f`

完整机器可读证据：[delivery-evidence.json](../草稿/release-1.11.0/delivery-evidence.json)。

## 3. 体积与启动耗时

| 指标 | v1.10.1 | v1.11.0 | 变化 |
|---|---:|---:|---:|
| EXE | 181,279,106 字节 | 143,898,494 字节 | 减少 37,380,612 字节，**20.62%** |
| 安装包 | 180,532,232 字节 | 142,605,680 字节 | 减少 37,926,552 字节，21.01% |
| 同机交替启动中位数 | 7.505 秒 | 5.971 秒 | 缩短 **20.44%** |
| 打包 Python 模块数 | 4,850 | 4,756 | 减少 94 |
| 数据资源未压缩字节 | 140,183,537 | 75,620,316 | 减少 64,563,221 |

启动对照在回归/构建结束后，同机交替执行旧→新三对：旧版 [7.69, 6.919, 7.505] 秒，新版 [6.036, 5.574, 5.971] 秒；各使用独立 APPDATA/MPLCONFIGDIR，移除 Python 环境变量，PATH 仅 System32。计时从创建进程至首次可见主窗口，包含单文件解包与系统缓存影响，并非硬件无关保证。旧版哈希已与升级前记录核对。

此前非交替初测：旧版中位数 5.496 秒，新版在后台回归运行时为 6.612 秒；这组存在负载差异，保留日志但不用于优化百分比。交替测量原始证据见 [startup-paired/result.json](../草稿/release-1.11.0/startup-paired/result.json)。

清理了 Plotly Jupyter widget/lab 资源、jieba 未使用的 LAC 资源、SnowNLP 训练语料和 Python 2 模型；保留离线 Plotly.js、jieba 词典、Python 3 分词/情感推理模型、字体/授权、图标和示例。打包仅保留冻结自检所需的 `tests.frozen_smoke`、`tests.update_fixtures`，未打包 `test_*.py` 回归脚本；审计见 [bundle-audit.json](../草稿/release-1.11.0/bundle-audit.json)。

## 4. 验证结果

- **35 个模块、397 项通过，0 失败、0 错误**；保留原 372 项，新增 25 项。全量按模块独立进程执行；修正后复跑 9 个受影响模块，最终汇总每模块最新通过结果。完整全量运行耗时 719.910 秒，受影响模块复跑 271.015 秒。初轮失败/中间候选日志保留，不冒充通过；最终依据为 [verified-regression/result.json](../草稿/release-1.11.0/verified-regression/result.json)。
- 7 类清洗步骤端到端重放、缺列/取消失败不提交、恢复原文、整条流水线撤销、模板覆盖/删除通过。
- 样式快照、导出尺寸、配色/图表/批量/报告兼容通过。真实生成 Word/Markdown 报告，Word 含 6 张插图（当前图及模型图），Markdown 图片采用相对目录。
- 随机/分层抽样可复现、精确样本数、稀有/缺失分层与边界检查通过；真实训练/测试位置无交集、CSV/Excel 行数完整、比例/种子元数据核对通过。
- 回归/分类系数、置换重要性和 PDP 通过；整数特征在计算副本转浮点，原始数据不变。
- **跨进程异常退出恢复通过**：测试进程用 `os._exit(23)` 跳过关闭清理，另一进程恢复 3 行数据、改名映射、日志、撤销状态与标题配置；退出保存、关闭恢复开关、校验篡改文件拒绝载入通过。见 [actual-recovery/result.json](../草稿/release-1.11.0/actual-recovery/result.json)。异常退出测试的 23 为有意模拟故障；正式 EXE 正常关闭退出码为 0。
- 四主题的 Toplevel、确认、文件/多选/保存、颜色选择、工具箱与设置开关通过；常见问题提示不含 traceback，诊断日志含技术细节。
- 冻结 EXE 自检 **status=ok、frozen=true、version=1.11.0，退出码 0**，涵盖新功能、原有分析、词云/中文字体、情感分析、离线 HTML、多视图、实际剪贴板和数据库依赖等。见 `草稿/build/20261214-232936-603955/isolated-smoke/frozen-smoke.json`。
- 最终发布 EXE 从隔离目录正常启动，**默认最大化、图标存在、版本标题正确、WM_CLOSE 退出码 0**；见 [startup-result.json](../草稿/release-1.11.0/startup-result.json)。
- 所有源码 AST 解析与 `pip check` 通过；没有新装依赖。安装包已构建校验，本轮未覆盖用户实际安装，也未执行真实远端升级。

## 5. 截图与样例

真实窗口截图均为 **1440×900**；弹窗图来自实际窗口捕获后按原坐标叠入主窗口，无模拟界面。

![清洗模板重放](../草稿/release-1.11.0/02_pipeline_replay_1440x900.png)

![模型置换重要性](../草稿/release-1.11.0/05_model_permutation_1440x900.png)

![四主题下的文件和颜色选择](../草稿/release-1.11.0/14_file_color_warm_dark_1440x900.png)

20 张截图完整列表：

- [01_pipeline_save_1440x900.png](../草稿/release-1.11.0/01_pipeline_save_1440x900.png)
- [02_pipeline_replay_1440x900.png](../草稿/release-1.11.0/02_pipeline_replay_1440x900.png)
- [03_chart_style_template_1440x900.png](../草稿/release-1.11.0/03_chart_style_template_1440x900.png)
- [04_chart_toolbox_1440x900.png](../草稿/release-1.11.0/04_chart_toolbox_1440x900.png)
- [05_model_permutation_1440x900.png](../草稿/release-1.11.0/05_model_permutation_1440x900.png)
- [06_model_coefficients_1440x900.png](../草稿/release-1.11.0/06_model_coefficients_1440x900.png)
- [07_model_pdp_1440x900.png](../草稿/release-1.11.0/07_model_pdp_1440x900.png)
- [08_sampling_split_export_1440x900.png](../草稿/release-1.11.0/08_sampling_split_export_1440x900.png)
- [09_recent_files_1440x900.png](../草稿/release-1.11.0/09_recent_files_1440x900.png)
- [10_recovery_prompt_1440x900.png](../草稿/release-1.11.0/10_recovery_prompt_1440x900.png)
- [11_dialog_ibm_light_1440x900.png](../草稿/release-1.11.0/11_dialog_ibm_light_1440x900.png)
- [11_dialog_ibm_dark_1440x900.png](../草稿/release-1.11.0/11_dialog_ibm_dark_1440x900.png)
- [11_dialog_warm_light_1440x900.png](../草稿/release-1.11.0/11_dialog_warm_light_1440x900.png)
- [11_dialog_warm_dark_1440x900.png](../草稿/release-1.11.0/11_dialog_warm_dark_1440x900.png)
- [14_file_color_ibm_light_1440x900.png](../草稿/release-1.11.0/14_file_color_ibm_light_1440x900.png)
- [14_file_color_ibm_dark_1440x900.png](../草稿/release-1.11.0/14_file_color_ibm_dark_1440x900.png)
- [14_file_color_warm_light_1440x900.png](../草稿/release-1.11.0/14_file_color_warm_light_1440x900.png)
- [14_file_color_warm_dark_1440x900.png](../草稿/release-1.11.0/14_file_color_warm_dark_1440x900.png)
- [12_friendly_error_dark_1440x900.png](../草稿/release-1.11.0/12_friendly_error_dark_1440x900.png)
- [13_recovery_setting_1440x900.png](../草稿/release-1.11.0/13_recovery_setting_1440x900.png)

跨进程重启提示：[真实新进程恢复截图](../草稿/release-1.11.0/actual-recovery/actual_relaunch_prompt_1440x900.png)。报告样例：[Word](../草稿/release-1.11.0/engineering_report.docx)、[Markdown](../草稿/release-1.11.0/engineering_report.md)。抽样/切分样例与旁车记录均在同一草稿目录。

## 6. 边界与回滚

本次请求的功能均已交付。恢复到最近一次完整快照；异常退出时尚未保存的最近修改不保证恢复。恢复文件是本机用户目录中的压缩快照并带校验，**未加密**；图表缓存与拟合模型不存入自动恢复，需要重新生成或显式保存模型/报告。模板在新数据上重新计算填充值、分箱和编码，不等同于已拟合的模型预处理器。模板管理不支持混入模型/筛选/抽样等非清洗步骤。

解释图仅解释当前模型/留出样本，不表示因果；PDP 多分类选第一个编码类别且图中标注，1–2 个所选特征分别显示独立曲线。网页 HTML 看板不使用静态图尺寸/DPI；静态拼图仍为高清图块，SVG 内嵌位图，独立图保留其矢量导出能力。第三方库存在弃用警告，未阻止本轮运行。

升级前 v1.10.1 四件套保存在 `草稿/回收站/release-20261214-232539-057607/`；升级前源文件/测试/文档和 build.py 备份位于 `草稿/release-1.11.0/before/`。回滚时只恢复本次对应修改，并把本次新增模块移出项目；不要覆盖其他用户修改。用户配置中的新模板/快照可先单独备份，旧版不会读取这些新功能文件。

## 7. 手动 Git 建议

建议提交信息：`发布1.11.0：清洗与图表模板、模型解释、会话恢复及启动优化`；建议标签：`v1.11.0`。本次不执行提交、推送或远端发布。
