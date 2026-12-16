# DataOmni 1.13.1 本地交付记录

> 2026-12-16 收尾时，最新截图与验收摘要已随文档保留；测试源码与开发过程文件已移至项目回收目录。下文为发布时的历史验收记录。

交付日期：2026-12-15。版本由 1.13.0 更新为 1.13.1；未执行 Git、上传或远端发布。

## 修改与使用

MySQL Database 已改为可编辑的 ttk.Combobox。填写 Host、Port、User、Password 后，点击“1 连接数据库 / 获取数据库列表”，后台复用现有 DatabaseConnector 连接 information_schema 并执行 SHOW DATABASES，填充当前账号可见的库名。保留手工输入的当前值；空值时选择第一个候选。没有可见数据库时提示手填已知库名或申请权限。

选择 Database 后点击“2 读取数据 / 获取数据表”，再从数据表下拉框选表并点击“读取选中表”，沿用原有 DataFrame 载入、空表校验和日志。支持手动输入已知库名后直接获取表名，不强制先枚举数据库。Database 为空时显示“请先连接数据库并选择 Database”。改选库名仅清空旧表；改动服务端参数则同时清空数据库候选。

SQLite 仍通过系统原生选择器选择 .db/.sqlite/.sqlite3 文件，按钮自适应为“获取 SQLite 数据表”。参数和元数据查询在后台处理，期间禁用输入与查询按钮，显示不定进度；“取消操作”接入原有任务取消，阻止迟到结果提交并关闭对话框。表格成功载入前不改变当前工作区。

三布局与六主题沿用 v1.13.0，按钮按当前步骤调整主次层级，长表单可局部滚动，底部取消/读取固定可见。密码保持掩码、不写配置或操作记录，连接资源按原接口释放；关闭对话框清空密码。

修改文件：`src/ui/database_dialog.py`（界面及元数据适配）；`src/version.py`（唯一版本）；`docs/README.md`、`docs/CHANGELOG.md`（说明）；新增 `tests/test_v1131.py` 和截图/交付脚本；`tests/frozen_smoke.py` 扩展冻结 UI 验收。**src/core 的 22 个模块与全部既有 test_*.py 测试文件哈希均未改变。无新增依赖。**

## 验证

| 检查 | 结果 |
| --- | --- |
| 既有数据库专项 | 16/16 通过，26.768 秒 |
| 新增数据库专项 | 12/12 通过，33.053 秒 |
| 最终完整回归 | **456/456 通过**，771.387 秒；含 444 项既有测试 + 12 项新增测试 |
| MySQL 两步 | 实际 SHOW DATABASES 语句、自动候选/默认值/保留手填、指定库取表、读取及原日志流程通过 |
| 异常 | 缺少 Database、缺少驱动、认证失败、网络不可达、超时、权限不足、空列表与重试均通过 |
| 取消/安全 | 后台线程、忙时禁用、取消后不提交/不改数据、口令清理及错误脱敏通过 |
| SQLite | 真实本地数据库获取表/读取/预览，16 行×3 列；数据库文件哈希不变，原空表测试通过 |
| 主题/布局/DPI | 六主题×三布局截图；100%/125%/150%/200% 关键控件边界检查通过 |
| 冻结 EXE | status=ok，进程返回 0；含新增下拉/分步流程、真实 SQLite 及原有全部冻结自检 |

MySQL 没有连接真实服务端：测试和下拉截图使用明确的离线 SQLAlchemy 连接响应夹具，实际执行 SHOW DATABASES、主线程回调和表选择流程。SQLite 为真实本地读取。DPI 使用应用 ui_scale/Tk scaling，未修改系统缩放。冻结验证清除了 Python 环境变量、PATH 仅含 System32，使用隔离用户配置在本机运行，未另建无开发环境虚拟机；未重复系统安装/卸载或执行覆盖自身的更新安装。

证据：

- [最终全量回归](evidence/1.13.1/verification-summary.md)
- [数据库既有专项](evidence/1.13.1/verification-summary.md) / [新增专项](evidence/1.13.1/verification-summary.md)
- [冻结自检](evidence/1.13.1/frozen-smoke.json) / [构建日志](evidence/1.13.1/verification-summary.md)
- [截图与 DPI 清单](evidence/1.13.1/screenshots.json)
- [交付审计](evidence/1.13.1/delivery-audit.json)

## 实际 Tk 界面截图

两个步骤与可编辑 Database：

![MySQL 两步连接](evidence/1.13.1/01_mysql_two_steps.png)

成功响应后的数据库下拉（离线服务端响应夹具）：

![Database 下拉](evidence/1.13.1/02_mysql_database_dropdown.png)

![选中库的数据表](evidence/1.13.1/03_mysql_selected_database_tables.png)
![SQLite 实际读取预览](evidence/1.13.1/07_sqlite_imported_1440x900.png)

## 发布四件套

release 已验证仅含以下文件。update.json 为 1.13.1，下载路径由原版本接口生成并指向 v1.13.1。

| 文件 | 字节数 |
| --- | ---: |
| DataOmni-Setup.exe | 142,689,309 |
| DataOmni.exe | 143,985,018 |
| DataOmni.exe.sha256 | 80 |
| update.json | 344 |

EXE 从 143,980,522 变为 143,985,018 字节，变化 **+4,496 字节（+0.003%）**。安装包变化 **+639 字节**。

DataOmni.exe SHA-256：

```text
bbf8b0426f10edccc04c6540d8e335bb6e9959afccba0bb315dd5eb41b0a8ee3
```

## 回退

v1.13.0 四件套及本次修改前 UI 快照保存在 `草稿/v1.13.1/baseline/`；仅需恢复该快照内对应源码和旧四件套。旧 release 在替换时还会可恢复地移入草稿回收站。未清理其他草稿、probe 文件或用户配置。

建议用户手动提交：`优化数据库下拉选择与分步连接流程`；标签建议 `v1.13.1`。本任务未执行 Git 命令。
