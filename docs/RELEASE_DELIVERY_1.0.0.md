# DataOmni 1.0.0 数据库直连导入交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。

## 1. 修改文件与依赖

| 路径（相对项目根目录） | 内容 |
|---|---|
| src/core/db_connector.py | 新增 DatabaseConnector、中文脱敏错误、SQLite 只读/MySQL 连接、元数据与安全表读取 |
| src/ui/database_dialog.py | SQLite/MySQL 动态配置、密码遮罩、连接/表名选择、后台读取与失败保留 |
| src/ui/main_gui.py | 原批量按钮下新增数据库入口，关闭窗口时清理配置，保留原文件/批量导入 |
| src/version.py、build.py、requirements.txt、requirements-lock.txt | 1.0.0 真源、SQLAlchemy/PyMySQL/RSA 依赖及显式冻结收集 |
| tests/test_v100.py、tests/frozen_smoke.py | 16 项数据库测试、SQLite 实库与冻结 UI 导入、MySQL 驱动/RSA 自检 |
| tools/capture_v100.py、docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 真实截图、API/使用说明和发布入口 |

经用户明确授权安装到项目 `.venv`：**SQLAlchemy 2.1.10、PyMySQL 1.2.4**，必要 RSA 认证依赖 **cryptography 51.0.1、cffi 2.1.1、pycparser 3.12**。现有 typing-extensions 已满足，无原分析依赖升级。先前镜像无返回、PyPI wheel 下载挂起后中止，阿里云镜像安装完成；记录 `草稿/release-1.0.0/dependency-alternate.log`，失败/中止尝试保留日志。没有升级 pip。

独立新模块避免影响旧读取/数据会话。过程文件在 `草稿/release-1.0.0`，正式产物在 `release`。用户数据库、原始文件、词典和真实偏好配置不修改，不执行 Git 命令或远端发布。

## 2. 版本与导入口径

版本 **0.9.0 → 1.0.0**，作为本项目首个全功能正式版。唯一版本来源 `src/version.py` 控制标题、关于、PE、安装包及清单；历史版本记录不改写。

SQLite 选择现有 .db/.sqlite/.sqlite3 文件，通过编码后的 file URI、mode=ro 与 query_only 打开，阻止误创建/写入；列举用户表，不含 sqlite_ 系统表或视图。MySQL 使用 URL.create，正确保留特殊字符口令；默认 Host 127.0.0.1、Port 3306，连接超时 5 秒、读/写 15 秒。每次列举或读取单独创建 NullPool 引擎和连接，finally 释放；没有后台保活或凭据配置。

不提供任意 SQL 输入。先通过元数据确认表存在，再用 SQLAlchemy Table/select 正确引用标识符、pd.read_sql 完整读取。空表拒绝载入；无表连接成功但读取禁用。读取顺序由数据库决定，不承诺排序；数值、日期、Decimal 等使用 Pandas/驱动转换口径。所有数据读入内存，不自动抽样。

配置窗口切换类型/编辑参数使旧连接和表名失效；读取前已有数据必须确认替换。密码遮罩，只在内存保留，关闭/参数变化清空连接凭据；不写 preferences.json、会话来源、操作记录、日志或报告。错误按驱动错误码映射，不显示可能含密码/URL 的异常文本。成功写入原会话，日志只记录类型/表名/行列数；所有旧清洗、可视化、模型、报告继续使用同一 DataFrame。数据库导入是新会话，不提供撤销回旧数据集；后续清洗仍保留单步撤销。

## 3. 构建产物

沿用 `.venv\Scripts\python.exe -X utf8 -B build.py --publish`，显式 hidden-import SQLite/MySQL 方言、pymysql 和 RSA，加收集 pymysql 子模块。先候选冻结自检，再生成 NSIS 安装包与 SHA，成功后替换 release；旧 release 可恢复。

最终 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅四文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 357,225,127 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 351,158,122 |
| update.json | 333 |

EXE SHA-256：`8927c52d12e86635dff709f3523bf8c38f8957afafb57c722853d7c1ef71926b`。

安装包 SHA-256：`db13670ef59dcb0fc17e992fb235f35699e3c48bb40566e9c3af1d5faba9c61d`。

日志 `草稿/release-1.0.0/build.log`，构建结果 `草稿/build/20261212-214532-631797/build-result.json`；最终独立复算 `草稿/release-1.0.0/artifact-check.json`：两份 PE 文件版本均为 1.0.0.0，SHA sidecar 与 EXE 复算一致，清单与真源一致。

```json
{
  "version": "1.0.0",
  "release_notes": "v1.0.0 首个全功能正式版：新增 SQLite 与 MySQL 数据库直连导入，整合多源导入、清洗、可视化、建模与报告。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v1.0.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

## 4. 验证与截图

- 改前原 **191 项通过**（104.362 秒）。新增数据库 **16 项**专项最终通过（8.041 秒）；最初夹具使用 sqlite3 的事务上下文而未显式关闭，导致 Windows 临时文件清理失败，已改为 closing + 事务，未删除断言或掩盖错误。
- SQLite 实库测试逐值验证 12 行/3 列、中文表/保留字/特殊标识符、中文/空格/# 文件路径、只读拒绝写入、文件不存在不创建、坏库/空表/已删表、连接释放及源文件字节不变。
- MySQL 测试实际创建 MySQL/PyMySQL 方言引擎并核对特殊字符密码、超时/编码参数；模拟 1045 认证、2003 连接、2013 中断、1049 无库、1142 权限及缺驱动/认证依赖。错误不含测试凭据，失败也 dispose。共用元数据/读取管线以 SQLite 实库作适配测试，**未冒称真实 MySQL 服务联通**。
- 真实 Tk 覆盖 SQLite 文件选择→连接表名→读取→预览/字段/日志，连接失败与空表保留旧分析、重试成功、参数编辑失效、关闭清空口令、取消保留图表、四主题和 100%/125%/150% 最小窗口控件在界内。测试使用临时用户配置。
- 实拍目录 `草稿/release-1.0.0/screenshots`：`01_database_entry_1440x900.png`（新增入口）、`02_mysql_configuration.png`（MySQL）、`03_sqlite_connected.png`（SQLite 连接成功）、`04_sqlite_preview_1440x900.png`（16 行/4 列）、`05_database_operation_log_1440x900.png`、`06_database_preview_dark_1440x900.png`。已查看配置及预览；教学数据人工编写，不是真实交易。
- SQLite 演示库 `草稿/release-1.0.0/teaching.sqlite`，表「商品销售」16 行，另有空表演示；完整读取逐值相等、原库字节不变。MySQL 配置截图仅示例字段，没有连接远端。证据 `screenshots.json`。

- 最终全量 **207 项全部通过**（124.468 秒，原 191＋新增 16），日志 `草稿/release-1.0.0/regression-final.log`。**68** 份 Python 编译、`pip check` 通过。原 file_converter、数据会话、清洗、建模、图表、更新、报告、主题及受保护资源哈希一致；原单文件/批量 UI 方法 AST 一致。锁文件只增加五个已授权包，原依赖不变，证据 `source-validation.json`。
- 源码完整离线自检 status=ok、version=1.0.0、frozen=false：真实 SQLite 16×3 完整读取、空表拒绝、库文件字节不变、数据库日志/报告/Excel 导出，MySQL 方言创建及 RSA 2048 密钥生成通过；此前全部阶段也通过。记录 `source-smoke-final/frozen-smoke.json`。模拟更新版本改为 1.1.0，以验证本地 1.0.0 的新版通知，未访问远端。

- **冻结 EXE 完整隔离自检通过**：status=ok、version=1.0.0、frozen=true；移除项目 Python/虚拟环境变量、PATH 仅含 System32，独立 APPDATA/Matplotlib/jieba 缓存。包内 SQLAlchemy 2.1.10 + SQLite 真实读取 16×3，空表拦截、数据库字节不变、Excel/日志/报告导出均通过；MySQL/PyMySQL 1.2.4 方言实际创建，cryptography RSA 2048 密钥生成成功，未连接真实服务器。
- 冻结证据 `草稿/build/20261212-214532-631797/isolated-smoke/frozen-smoke.json`，实拍 `database-mysql-config.png`、`database-sqlite-config.png`、`database-preview-ui.png`，导出 `database-export.xlsx`、`database-operations.csv`、`database-report.md`。已查看 EXE 两种配置与高 DPI 预览，字段、按钮、16 行摘要正常。
- 同次冻结自检还覆盖原单文件/TXT、批量三种连接、清洗/撤销/日志/质量、图表、五算法/多模型/聚类画像、词云、缺失诊断、四主题、设置/帮助/报告和更新通知，保留前阶段入口。

- 最终 release EXE 正常隔离启动通过，标题「智数全析 DataOmni 1.0.0 | 数据分析工作台」，窗口类图标存在，正常关闭退出码 **0**。已查看 2240×1470 高 DPI 启动图，数据库入口与原工作台布局正常。记录 `草稿/release-1.0.0/windows-final/normal-startup.json` 和 `startup.png`。

## 5. 限制

本轮未配置真实 MySQL 服务器，因此仅报告驱动/方言/RSA、参数和错误夹具验证，真实账号/网络/服务器兼容性需目标环境验收。未打包 MySQL 服务；连接账号需有元数据与表读取权限。无 SSH 隧道、连接方案保存、SQL 编辑器、视图查询或增量/分块导入；这些不在本轮范围。整表读取需足够内存，网络超时是驱动读写超时，不是整项任务硬截止。隔离 EXE 验证不等于真实新机器、跨 Windows 与安装/卸载验收。仅本地发布，未上传 GitHub，也未修改系统代理、证书或数据库结构。

## 6. 回滚

关闭程序后仅恢复 `草稿/release-1.0.0/before` 内本轮改动的对应文件，新增数据库模块/测试/截图脚本可另存，不覆盖任务前其他工作。原 0.9.0 release 保存在 `草稿/回收站/release-20261212-215027-776936`，恢复前先另存当前版。依赖可保留，不涉及数据或用户配置迁移。

## 7. 手动 Git 建议

中文提交：“新增 SQLite/MySQL 数据库导入，发布智数全析 1.0.0 全功能正式版”；标签建议 `v1.0.0`。本轮没有提交、推送或远端发布。
