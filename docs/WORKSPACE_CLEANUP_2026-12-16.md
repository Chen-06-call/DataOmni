# 项目收尾清理记录 — 2026-12-16

按用户最终要求，活动项目保留运行源码、release、文档、依赖和构建必需配置。没有升级版本或重新打包，现有 v1.13.1 四件套保持原样。

## 保留

- `src/`：运行源码，22 个 core 模块未改动。
- `assets/`：图标、中文字体、示例及授权。
- `release/`：DataOmni.exe、DataOmni.exe.sha256、DataOmni-Setup.exe、update.json。
- `docs/`：说明、更新记录、历史交付报告与最新必要截图/验收摘要。
- `.venv/` 和三个 `requirements*.txt`：项目依赖及依赖声明。
- `build.py`、`installer.nsi`、`tools/build_hooks/`：重新打包所需配置与资源钩子。
- `start_dataomni.bat`、`.gitignore`；`.git` 未操作。

## 已回收

项目 `tests/`（含测试夹具与冻结测试脚本）、根目录 `probe*.py`、截图/验收/测量/图标生成等开发工具、IDE 配置、项目字节码缓存，以及全部历史构建、草稿、临时目录和原项目回收历史。

回收位置：`回收站/cleanup-20261216-final/`。其中 `草稿/` 保留了大部分原有相对路径；`受限临时目录-原草稿/` 保留了最后 21 个临时目录。最初 Windows 回收站 API 失败，因此按技能规则使用项目内回收区。后续用目录所属执行账号收纳了受限目录容器；没有修改 ACL，没有永久删除，也没有剩余受阻项。

这是可恢复收纳，**不会减少所在磁盘的总占用**。回收区不参与运行或打包，并已加入 `.gitignore`。本次未执行 Git 命令。

## 配套调整

- `src/ui/main_gui.py` 移除仅用于开发的 `--self-test` 分支，运行入口不再引用已回收的测试包；业务和 UI 行为不变。
- `build.py` 移除对开发测试套件的自动调用；`--verify-only` 仍校验四件套、PE 文件头、版本清单和 SHA-256。
- README 的目录、启动与打包说明已同步。历史测试命令不再作为当前目录可用命令。
- v1.13.1 最新截图与历史验收摘要保存在 `docs/evidence/1.13.1/`。旧版交付报告中其他草稿路径属于历史记录，原文件可从回收区恢复。

清理前的 `build.py`、`src/ui/main_gui.py` 原文已保存到回收区的 `清理前配置/`，并逐一匹配清理前源码指纹；README 与其他修改前配置也保留备份。需要恢复完整开发环境时，恢复 `tests/`、相关工具及这两个入口文件。

## 验证

- 35 个核心源码/资源/发布文件指纹与清理前一致。
- 源码 UI 初始化与正常关闭通过。
- `python -B build.py --verify-only` 通过。
- 活动项目无 tests、probe 脚本或草稿目录；tools 仅含 build_hooks。
- 本次未重跑已移除的 456 项测试，未重建 EXE；发布时的回归与冻结验收作为历史记录保留。

DataOmni.exe SHA-256 保持：

```text
bbf8b0426f10edccc04c6540d8e335bb6e9959afccba0bb315dd5eb41b0a8ee3
```

详细机器记录：[WORKSPACE_CLEANUP_2026-12-16.json](WORKSPACE_CLEANUP_2026-12-16.json)。
