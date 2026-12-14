# DataOmni 1.10.0 交付记录

## 完成内容

1. **文件拖拽**：使用 Windows 原生 OLE `IDropTarget`，悬停显示释放提示，接收 `CF_HDROP` 的 Unicode 本地路径。单个 CSV 复用 read_file/load_path，Excel 复用工作表选择；多文件复用检查及合并配置。异常格式给出可读提示。没有增加拖拽依赖。
2. **表头排序与列显隐**：稳定排序基于当前完整数据计算位置序列，按升/降序显示，缺失值置后；不修改分析 DataFrame 顺序。列显隐不改变底层数据、完整导出或搜索范围。显示列映射用于右键、拖宽、双击改名，避免隐藏列后列偏移错误。表头双击仍可自定义改名。
3. **条件过滤**：可视化多条件 AND/OR，支持 >=、<=、>、<、between、等于、字面量文本包含、空/非空。生成当前分析子集，图表、建模、报告及数据导出均使用该子集；可清空恢复筛选前数据。再次筛选基于该全量快照；零行结果及无效条件不会覆盖当前数据。自定义列名同步到筛选前快照，恢复与撤销同时保留列身份和筛选状态。
4. **数据透视表**：行维度、列维度、指标、均值/求和/计数/最大/最小聚合，完整 CSV/Excel 导出，热力图复用现有图表保存与报告流程。设置结果规模保护，避免意外生成巨大交叉矩阵。
5. **长任务取消**：后台在隔离 DataSession 中提交，主线程仅接收未取消的成功结果。取消立即恢复 UI 并丢弃迟到结果/异常；不可中断的 Python/C 扩展计算在后台结束后释放，新后台计算串行等待，避免并发绘图。显示阶段、已用时间及不确定进度条，不伪造百分比。PCA、Apriori、词云、离线预测、批量合并均有取消回归；合并配置中的取消任务可直接操作。
6. **图表性能**：隐藏画布延迟栅格化，同图重复展示复用 Figure/Canvas。建模预览采用最多两项的 LRU，淘汰画布和工具栏并断开 Tk 引用，原 Figure 保留用于高清导出；同时释放 Matplotlib 加到根窗口的滚轮/销毁回调。退出前处理待释放的 Tk idle 命令。
7. **分页预览**：原预览范围作为每页行数，每页最大 1000 行，上一页/下一页/页码跳转可浏览全部数据。排序、搜索、隐藏列、手动列宽及全局对齐保留；搜索定位到命中页并高亮；复制和选中导出使用源位置，支持重复 DataFrame 索引。

保留自定义汉化、恢复原文、组合图、多子图、五算法、离线预测、报告、四主题、数据库/批量导入、静默更新。未新增依赖，build.py 的明确资源收集清单和 NSIS 当前用户安装/更新协议继续使用；所有新增源码由静态导入自动收集。

## 验证结果

- **完整回归：359 项通过，0 失败、0 错误**，含 335 项原有测试及 24 项新增测试。最终测试运行总耗时 299.913 秒，日志见 [regression-verbose.log](../草稿/release-1.10.0/regression-verbose.log)。
- 保留原有测试，仅更新与本轮明确交互变化冲突的断言：搜索窗口按每页行数定位、按钮组同排新增筛选控件、同图复用后显式失效时验证释放。没有降低异步功能或跳过测试。
- **冻结 EXE 自检通过**：从隔离目录/APPDATA、最小 PATH 启动，不依赖项目 Python。覆盖旧工作流，并新增原生 OLE 注册、超过 1000 行分页、排序/显隐、条件筛选、透视热力图和取消提交隔离。证据：[frozen-smoke.json](../草稿/release-1.10.0/frozen-smoke.json)。
- **最终 EXE 常规启动通过**：版本 1.10.0、默认最大化、窗口图标存在，WM_CLOSE 后退出码 0。证据：[normal-startup.json](../草稿/release-1.10.0/normal-startup.json)。
- 从最终 EXE 提取主入口、会话、任务管理、预览导航、表分析、懒画布的代码对象，与当前源码的执行字节和常量递归对比一致。证据：[frozen-source-parity.json](../草稿/release-1.10.0/frozen-source-parity.json)。
- 2,505 行数据成功翻到第 3 页，显示 505 行（源位置 2000 起）。跨页搜索/复制、重复索引下选中导出、隐藏列及完整数据导出通过。
- AND/OR 与数值/文本/空值筛选、筛选/清空撤销、字段改名/恢复以及筛选基表列重名保护通过；截图样例从 2,505 行筛到 836 行。
- 106 份 Python 文件编译通过；pip check 通过；`git -c core.whitespace=cr-at-eol diff --check` 通过，保留仓库原有换行格式。

### 图表切页与内存验证

使用真实 Iris 的 PCA 2D、PCA 3D 和散点图，多轮切换后仍使用同一组 Figure。最多保留 **2 个 Tk 画布**，被淘汰画布可通过弱引用确认回收；根窗口事件回调数量有界。

不启用 tracemalloc 时，12 次切换平均 **116.03 ms**，最大 **133.50 ms**。另在启用 tracemalloc 的 36 次切换中，记录的 Python 内存分别为 [395547, 408873, 412700] 字节，最后一组增量 3827 字节（包含测量列表及缓存开销），未出现 Figure/Canvas 随次数线性保留。该短期测试用于验证对象生命周期，不将其等同于所有数据规模下的长期 RSS 保证。证据：[canvas-performance.json](../草稿/release-1.10.0/canvas-performance.json)。

## 1440×900 截图与示例产物

| 验证内容 | 截图 |
| --- | --- |
| 拖拽悬停提示 | [01_native_drag_hover](../草稿/release-1.10.0/01_native_drag_hover_1440x900.png) |
| 拖入后成功导入 2,505 行 | [02_dropped_data](../草稿/release-1.10.0/02_dropped_data_1440x900.png) |
| 表头升序与列显隐 | [03_sort_columns](../草稿/release-1.10.0/03_sort_columns_1440x900.png) |
| 多条件过滤配置 | [04_filter_conditions](../草稿/release-1.10.0/04_filter_conditions_1440x900.png) |
| 筛选后的分析子集 | [05_filtered_subset](../草稿/release-1.10.0/05_filtered_subset_1440x900.png) |
| 数据透视表 | [06_pivot_table](../草稿/release-1.10.0/06_pivot_table_1440x900.png) |
| 透视热力图 | [07_pivot_heatmap](../草稿/release-1.10.0/07_pivot_heatmap_1440x900.png) |
| 第 3 页 / 超过 1000 行浏览 | [08_page_3](../草稿/release-1.10.0/08_page_3_beyond_1000_1440x900.png) |
| 长任务进度与取消入口 | [09_task_progress_cancel](../草稿/release-1.10.0/09_task_progress_cancel_1440x900.png) |

截图来自真实 Tk 窗口；配置窗口也为实际窗口像素。拖拽通过 CF_HDROP IDataObject 原生回调夹具复现悬停/放下，验证了实际路径解析与异步导入，未声称已人工用资源管理器拖鼠标。取消截图是等待夹具，PCA 等真实函数的迟到结果隔离由集成测试验证。测试及截图使用临时偏好路径，不覆盖用户配置。

另保留 [SVG 热力图](../草稿/release-1.10.0/pivot_heatmap.svg)、[PNG 热力图](../草稿/release-1.10.0/pivot_heatmap.png)、[包含透视图的 Word 报告](../草稿/release-1.10.0/pivot_analysis_report.docx)。

## 最终发布产物

release 恰好包含：

| 文件 | 字节 |
| --- | ---: |
| DataOmni.exe | 181,260,600 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 180,522,542 |
| update.json | 330 |

EXE SHA-256：

```text
b547ffb29d50ca180c0d565f6dc9d9de1b8f0687a9b4d7053c621fbeac67ab71
```

与 v1.9.1 的 181,215,221 字节比较，EXE 增加 **45,379 字节（约 0.025%）**；安装包从 180,478,039 增至 180,522,542 字节。未新增运行依赖；包内审计确认仍不存在 stardict/header_translator/dict_mapping 残留。证据：[package-audit.json](../草稿/release-1.10.0/package-audit.json)。

构建命令：`.\.venv\Scripts\python.exe -X utf8 build.py --publish`。所有中间文件和早期候选保留在草稿，不进入 release。旧正式版备份及中间版本保留在草稿回收站。本次未执行安装覆盖或远端发布，交付的是已验证的本地源码、EXE、NSIS 安装包与更新清单。
