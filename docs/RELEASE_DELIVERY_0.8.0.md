# DataOmni 0.8.0 分层界面、缺失诊断与启动通知交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。

## 1. 修改文件与依赖

| 路径（相对项目根目录） | 修改 |
|---|---|
| src/ui/ui_theme.py | 四主题新增五类表面 token、表头色差；兼容/合并/原子保存主题与更新开关 |
| src/ui/main_gui.py | 顶部/底部/工作区分层、Notebook 边界；诊断入口与结果页；通知开关、状态标记及报告收集 |
| src/ui/missing_gui.py | 独立缺失诊断面板、后台预览、建议表、事务采纳、三格式导出、主题与失效处理 |
| src/core/data_cleaner.py | 新增 recommend_missing、apply_missing_recommendations；保留原清洗函数 |
| src/core/chart_generator.py | 新增 generate_missing_matrix，使用 missingno.matrix 与显式 Axes，不创建 pyplot 窗口 |
| src/core/updater.py | Monitor 改为 2 秒延迟、started 单次保护；保留网络传输和版本接口 |
| src/ui/settings_frame.py | 两个默认开启的更新开关、保存/取消、与现有手动更新共存 |
| src/version.py、build.py、requirements*.txt | 0.8.0 版本、missingno 收集及运行依赖锁定 |
| tests/test_v080.py、tests/frozen_smoke.py | 18 项新测试与冻结端到端验证 |
| tools/capture_v080.py、docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 实拍、使用和发布说明 |

用户明确授权后，安装 missingno **0.5.2** 到项目 `.venv`；必要依赖原已存在，无其他依赖升级。日志 `草稿/release-0.8.0/dependency-install.log`，锁文件只在旧运行依赖基础上增加 missingno，不混入构建工具。模型训练、数据会话、模型 UI、报告、文本分析和原词典/字体保留，未修改用户原始数据和真实偏好配置。过程文件在 `草稿/release-0.8.0`，成品在 `release`。

## 2. 版本与功能口径

按用户要求 **0.6.0 → 0.8.0**，没有虚构 0.7.0。唯一版本来源 `src/version.py`，界面/关于、PE 属性、安装包与 update.json 由原链路同步；历史记录保留原版本。

主题新增 workspace（底层/间隙）、toolbar、status、table_header、panel_border，不改变旧 canvas/surface 含义。四主题同步，表格隔行色与字段对齐保持，左右白/深卡片与底层分离。

缺失按 Pandas isna 判定，无穷值不冒充缺失值。推荐先看缺失率，严格 >60% 删列；其余有缺失数值按 |偏度|>1 中位数、否则均值，不足 3 样本/偏度不可计算时中位数；文本/类别/布尔众数，日期/非有限/复数/溢出人工处理。并列众数取 Pandas 首项。推荐仅是启发式，不推断缺失机制，不保证模型改善。

矩阵最多均匀保序 2000 行、前 60 列，标明预览/全量规模及原行号；推荐按全量，不受图像抽样影响。建议按缺失率降序展示；人工项不采纳。全部删列会被拒绝，避免清空字段。所有可执行动作在副本上完整成功后才单次 commit，可撤销、记日志、更新质量对比；失败保留原数据与原诊断。数据变更使诊断失效，避免旧建议作用于新会话。

启动选项默认开启并兼容旧配置；自动检查开关用于下一次启动，通知开关保存即用于回调。入口延迟 2 秒，Monitor 只启动一次，网络失败/同版/旧版静默。新版本总会更新设置下载入口和底部标记，开关开启才显示非模态窗口，不自动打开浏览器/下载。原手动检查即时、三态/旧版反馈及网络 API/代理/重试保持。设置写入为一次合并原子替换，取消不提交。

## 3. 构建产物

沿用 `.venv\Scripts\python.exe -X utf8 -B build.py --publish`；显式收集 missingno，保留 assets、中文字体、jieba 与原依赖。候选 EXE 自检通过后才生成安装包和替换 release，旧版可恢复。

最终 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅四个文件、无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 349,453,798 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 343,363,065 |
| update.json | 321 |

EXE SHA-256：`47472b4958098793b277fc2cc58755076a6e9c799b3d030ad19559840f48150d`。

安装包 SHA-256：`952b5a1c1596cdaf8c6a3a611a964324713551f87ea25e98195ea2c84576d4c8`。

构建日志 `草稿/release-0.8.0/build.log`；结果 `草稿/build/20261212-200225-970478/build-result.json`。独立复算在 `草稿/release-0.8.0/artifact-check.json`：sidecar 匹配，两个 PE 文件版本均为 0.8.0.0，清单与真源一致。

```json
{
  "version": "0.8.0",
  "release_notes": "v0.8.0 升级四主题视觉层次，新增缺失值诊断与智能清洗推荐，支持启动自动检查更新和通知开关。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.8.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

## 4. 验证与截图

- 基线原 **154 项通过**；新增加 **18 项**，首轮 **172 项全部通过**。最终回归日志 `草稿/release-0.8.0/regression-final.log`。
- 新测试覆盖 >60% 边界、数值偏度/短样本/常量、类别/nullable/日期/无穷、全删拒绝、事务与原始行序；矩阵限流、单行与无缺失、三格式导出；旧/损坏配置与未知键保留、取消/保存、默认开关、两秒延迟、一次检查、通知关闭保留标记、关闭取消定时任务及手动检查不受开关限制。
- 主题/设置/手动更新的原 **20 项**定向测试通过。源码完整自检通过，覆盖旧功能、聚类画像、词云、缺失矩阵、采纳/撤销、持久化开关与两个启动模拟场景。没有借联网结果冒充本地模拟。
- 真实 1440×900 四主题工作台：`screenshots/01_surface_{ibm_light,ibm_dark,warm_light,warm_dark}_1440x900.png`；已查看顶部、左右底层、表头、状态栏层次与布局。
- `02_missing_diagnosis_1440x900.png` 展示缺失矩阵、推荐与采纳按钮；`03_recommendations_adopted_1440x900.png` 为采纳后重诊断。输入是公开 Iris 数据的教学缺失注入副本（非原始数据），150 行、6 列、184 个缺失；采纳删去高缺失演示列后 5 列、缺失为 0；一次撤销精确恢复。
- `04_startup_update_notification.png` 是离线模拟 0.9.0 新版通知；`05_update_settings_1440x900.png` 和 `06_notification_off_1440x900.png` 展示关闭通知后保留设置/标记。新建应用重新读取临时配置、执行一次后台检查、无通知 Toplevel；不打开浏览器。详情 `screenshots.json`。模拟版本不代表远端实际版本。
- 设置新增控件在 1040×700、1440×900 及 100%/125%/150% 检查在界内，截图过程未写真实配置。

- 最终回归 **172 项全部通过**（111.093 秒）；**61** 份 Python 编译、`pip check` 通过。原清洗、图表、建模、更新传输函数 AST 对照一致，受保护业务/数据资源哈希一致；锁文件仅新增 missingno。记录 `source-validation.json`。
- **冻结 EXE 完整隔离自检通过**：version=0.8.0、frozen=true；移除项目 Python/虚拟环境变量、PATH 仅含 System32、独立 APPDATA/Matplotlib/jieba 缓存。实际调用包内 missingno 0.5.2 绘制矩阵，PNG/JPG/SVG 与 Word 嵌图、推荐/采纳/单步撤销成功；独立教学夹具 150 行、177 个缺失，采纳后 0 缺失。
- 同一 EXE 离线模拟 0.9.0：延迟 2 秒且仅一次，通知开启显示真实窗口；通过设置保存关闭通知后重新创建应用、重新读配置，启动检查一次、只显示标记/设置入口，无弹窗。记录 `startup_notifications.network_used=false`，不代表远端存在该版本。
- 冻结证据：`草稿/build/20261212-200225-970478/isolated-smoke/frozen-smoke.json`；实拍 `missing-diagnosis-ui.png`、`startup-update-notification.png`、`startup-notification-off.png`，已查看矩阵与通知图片。五算法、多模型、聚类画像、词云、原导入/TXT/清洗/辅助优化/报告等也通过同次冻结验收。

- 最终 release EXE 正常隔离启动通过，标题为「智数全析 DataOmni 0.8.0 | 数据分析工作台」，窗口类图标存在，关闭退出码 **0**。已查看 2240×1470 高 DPI 启动图，无明显重叠或错位。记录 `草稿/release-0.8.0/windows-final/normal-startup.json`、`startup.png`。

## 5. 限制与未完成项

矩阵为缺失分布，不是变量相关性热力图；大数据只对图片抽样。填充/删列建议需要结合业务，日期等人工项不会自动消除缺失。记录源 CSV/Excel 不改，所有操作只作用于当前会话。跨 Windows 版本和真实新机器安装/卸载不由本机隔离启动替代；未做超大规模压力测试。本轮只本地发布，不上传远端 Release，不修改系统代理/证书；更新 API 可达性未重新测量，使用离线夹具验证功能。

## 6. 回滚

关闭应用后，仅恢复 `草稿/release-0.8.0/before` 中本轮修改的对应文件，新增 missing_gui/test/capture 可另存；不要覆盖任务前其他工作。原 0.6.0 release 保存在 `草稿/回收站/release-20261212-200727-141509`。恢复前先另存当前版。新配置添加字段向后兼容，旧主题接口仍可读取；不涉及用户数据或数据库迁移。新增 missingno 可保留，不要求卸载才能运行旧版。

## 7. 手动 Git 建议

中文提交建议：“优化四主题视觉层次，新增缺失值诊断与启动更新通知，发布 DataOmni 0.8.0”；标签 `v0.8.0`。本轮未执行 Git 命令、提交或推送。
