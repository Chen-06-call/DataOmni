# DataOmni 0.6.0 聚类群体画像交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。

## 1. 修改文件

| 路径（相对项目根目录） | 内容 |
|---|---|
| src/core/model_trainer.py | 新增 ClusterProfile、compute_cluster_profile、generate_cluster_profile；原训练、评估、对比及导出函数未改 |
| src/core/chart_generator.py | 共享雷达绘制组件与多簇画像图，保留均值/归一化快照 |
| src/core/extended_charts.py | 普通雷达绘图复用组件，保留原统计顺序 |
| src/ui/model_gui.py | 聚类画像按钮、后台任务、图表选择、可滚动预览及忽略字段提示 |
| src/version.py | 唯一版本来源升级，清单与 PE 文件版本由现有打包流程生成 |
| tests/test_v060.py、tests/frozen_smoke.py | 新增 11 项独立/GUI 测试及冻结画像验证 |
| tools/capture_v060.py | 真实 Tk 截图、均值/归一化证据，不写真实主题配置 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用方法、统计口径、布局与发布入口 |

源码与文档在原目录；截图、日志、统计 CSV 和验证 JSON 位于 `草稿/release-0.6.0`。无新增依赖。未改用户原数据、数据库结构或配置。没有执行 Git/GitHub 操作。

## 2. 版本与画像口径

版本 **0.5.0 → 0.6.0**。`src/version.py` 统一控制界面、关于、EXE/安装包版本和清单；历史 CHANGELOG、旧交付报告保留当时版本。

从本次 K-Means 结果的 `特征：...` 原始快照与标签按位置计算，重复原始索引不会错配。先求各簇原始均值，再对每一特征的簇均值做 Min-Max；不是先标准化样本再平均。均值忽略缺失/非有限值，不沿用训练填充值；任一簇没有可用均值的特征整列忽略，文本/类别/布尔也忽略并提示。跨簇常量记 0。

需要至少两个簇、3–16 个有效数值特征；不满足时清楚报错并保留原图、模型和结果。原 K-Means 训练仍仅接受数值，沿用已有字段置灰规则；独立画像助手可处理外部含文本的结果。0/1 只表示本次簇均值中的相对最小/最大，不是优劣；多边形可能退化为线/点，应结合原始均值理解。群体编号与簇标签仅是展示，不代表真实人群类别。

画像复用原模型 `figures` 容器、保存全部图表和报告接口；不新增导出路径或持久化格式。可切回原散点/肘部图，轮廓系数不变。

## 3. 构建产物

构建命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。候选冻结自检通过后才生成安装包、校验并替换 release；旧版移入草稿回收站。

最终 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅四个文件、无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 349,422,373 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 343,322,264 |
| update.json | 307 |

EXE SHA-256：`e8e556c5ef9c3fe5b16fb8bab1f4bf860e14a2f980db3ef912d2a9a7cf53eb07`。

安装包 SHA-256：`4c21e20b79da53cd3dc3c3cce2878fd5465df07f3c4ee6f2bb2231ad3d7cdb2a`。

最终构建日志 `草稿/release-0.6.0/build-final.log`，结果 `草稿/build/20261212-185231-432274/build-result.json`。独立复算记录 `草稿/release-0.6.0/artifact-check.json`：sidecar 与 EXE 匹配，两个 PE 版本均为 0.6.0.0，清单与版本来源一致。最终替换前的中间构建备份在 `草稿/回收站/release-20261212-185638-083142`。

```json
{
  "version": "0.6.0",
  "release_notes": "v0.6.0 新增聚类群体画像雷达图，支持簇均值 Min-Max 归一化、多簇对比与图片/报告导出。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.6.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

仅本地交付，未上传远端 Release。

## 4. 验证结果

- 原 143 项 + 新增 11 项，共 **154 项**；最终日志 `草稿/release-0.6.0/regression-final.log`。
- 新增测试覆盖均值优先的精确数值、量纲差异、常量、缺失/非有限、类别/布尔过滤、重复索引、无效结果、少特征失败保留、闭合轮廓/图例、自定义色盘、三格式导出、报告、真实 K-Means 与四主题。
- 源码 **58** 份 Python 编译通过，`pip check` 通过。清洗、会话、更新、文本分析、报告、词典、字体、依赖清单与打包脚本哈希均与改前一致。原全部 17 个模型函数 AST 对照一致，含五算法训练和导出。见 `source-validation.json`。
- 源码完整离线自检通过，覆盖前阶段导入/TXT/清洗/撤销/日志/24 图/词云/五算法/多模型/报告/设置/帮助，以及新增画像、原均值、三条闭合线、PNG/JPG/SVG 与 Word/Markdown。见 `source-smoke/frozen-smoke.json`。
- 真实 Iris 数据 150 行，3 簇样本数 **53、50、47**，四个数值特征；原轮廓系数约 **0.4590**，新增画像不改变原结果。原始均值与归一化 CSV 在证据目录。
- 已查看三张 **1440×900** 真实截图：`01_clustering_button_1440x900.png`（原散点/指标与按钮）、`02_cluster_profile_1440x900.png`（浅色画像）、`03_cluster_profile_dark_1440x900.png`（深色）。图表完整、中文可读；检查 1040、1120、1440、1920 四档宽度，新增按钮在窗口范围内。画像图优先显示，指标可向上滚动。

- 最终候选冻结 EXE 完整离线自检通过：version=0.6.0、frozen=true；在隔离 PATH、APPDATA 和 Matplotlib 缓存下，经真实 UI 按钮生成三条闭合画像，验证原模型/预测/指标保留、0–1 范围、三种图片格式及 Word/Markdown。已查看实际 EXE 的画像 PNG 和高 DPI 窗口截图，文字、三簇图例及原特征标签正常。
- 冻结记录：`草稿/build/20261212-185231-432274/isolated-smoke/frozen-smoke.json`；窗口截图 `isolated-smoke/cluster-profile-ui.png`，图片 `isolated-smoke/cluster-profile-png/群体画像雷达图.png`。首次冻结实拍发现右侧图例挤压窄画布，改为上方紧凑图例并重建；交付以这次最终构建为准。
- 独立 EXE 还验证词云、包内字体、jieba 独立缓存、五算法/多模型、前阶段和报告功能，无项目 Python/PATH 依赖。
- 最终 release EXE 正常隔离启动通过，标题为「智数全析 DataOmni 0.6.0 | 数据分析工作台」，类图标存在，关闭退出码 **0**。已查看 2240×1470 窗口截图，无明显布局异常；记录在 `草稿/release-0.6.0/windows-final/normal-startup.json` 和 `startup.png`。使用隔离 APPDATA、Matplotlib 目录及仅含 System32 的 PATH，不覆盖真实配置。

## 5. 限制

无新增依赖或业务接口破坏。自动测试与本机隔离 PATH/APPDATA 的冻结自检不能替代真实新机器、跨 Windows 版本及人工安装/卸载验收。本轮不做网络连通性结论，旧更新链路用离线夹具回归。大量特征/簇或极长标签仍受可读性限制，用户宜先选择少量有解释意义的特征；归一化画像属于描述性汇总，不提供因果或群体优劣结论。

## 6. 回滚

关闭程序后，仅恢复 `草稿/release-0.6.0/before` 中本轮修改的对应文件，新增测试/截图脚本可另存；不要覆盖原有其他工作。任务前 0.5.0 release 备份在 `草稿/回收站/release-20261212-185158-518456`（中间构建的旧版备份记录在最终 build-result.json 中，不要误用）。恢复旧版前先另存现版本。无数据/配置迁移。

## 7. 手动 Git 建议

中文提交建议：“新增聚类群体画像雷达图并发布 DataOmni 0.6.0”；标签建议 `v0.6.0`。本轮未执行提交、推送或远端发布。
