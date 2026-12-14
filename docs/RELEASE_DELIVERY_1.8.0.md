# DataOmni 1.8.0 软件内静默更新交付

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-14（Asia/Hong_Kong）。本次只修改更新、设置、安装及相关验证，不更改分析业务、数据会话或模型接口。

## 1. 修改文件

| 相对根目录路径 | 改动 |
|---|---|
| src/core/updater.py | 流式下载、进度、取消、完整性检查、独立更新目录、助手生成与隐藏启动 |
| src/ui/settings_frame.py | 立即更新、两次保存提醒、模态进度、重试、终态队列及主线程轮询 |
| src/ui/main_gui.py | 通知进入内嵌更新、更新交接的强制清理退出；不再用浏览器下载安装包 |
| installer.nsi、build.py | NSIS 注册安装目录复用、显式覆盖、构建前检查静默更新契约 |
| src/version.py | 唯一版本来源 1.8.0、发布说明及动态下载链接 |
| tests/test_v180.py | 新增 14 项下载、脚本及实际 Tk 更新测试 |
| tests/test_settings_view.py、test_release.py | 旧浏览器更新断言替换为内嵌更新语义，不减少既有测试 |
| tests/frozen_smoke.py | 冻结程序下载夹具、脚本生成及进度取消自检 |
| tools/capture_v180.py、verify_update_handoff.py | 真实 requests 慢速流截图、外部脚本/源程序退出链验收 |
| docs/update-template.bat | 可读 NSIS 更新模板（运行前复制到临时目录，成功会删除自身） |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 使用、设计与交付说明 |

无新增依赖，无 Git 命令、提交、推送或远端发布。过程文件在草稿/release-1.8.0，正式成品在 release。

## 2. 版本与更新机制

版本 1.7.0 → 1.8.0，日期 2026-12-14。窗口、设置、报告、PE 属性、安装包和 update.json 共用 src/version.py。旧功能的历史文档版本不改写。

点击「立即更新」先提示未保存数据风险，确认后后台 requests stream=True 下载到 TEMP/DataOmni-Update/随机目录/DataOmni-Setup.exe。对话框显示百分比、MB、估计剩余秒数；大小未知显示已下载 MB 和不确定进度。后台只更新队列/快照，Tk 主线程每 100ms 轮询；进度不无限积压。取消在下一数据块或请求超时后完成，清除 .part；失败留在可关闭/重试界面。当前业务 busy 时阻止更新。

下载始终验证 TLS（不沿用旧 metadata 的证书降级），读取系统静态代理，验证最终 HTTPS 下载域、Content-Length、MZ 标记；API 返回 asset digest 时校验 SHA-256。没有 digest 时仍支持旧 Release，但没有额外密码学来源校验。只接受项目 Release 的 DataOmni-Setup.exe，裸 EXE 不能作为安装包执行。失败不覆盖此前完整文件，不退出应用。

下载完成后再次询问是否已保存并立即安装；否定保留工作台。确认后生成 update.bat，隐藏 Popen 启动成功才 app.close(force=True)，清理 Tk 并结束主循环。助手设置 PYINSTALLER_RESET_ENVIRONMENT，等待当前应用 PID 及冻结 onefile 父 PID 全部消失，最长 120 秒，并再等待 2 秒。**不按 DataOmni.exe 名称强杀**，避免影响其他分析实例。

当前项目使用 NSIS，不是 Inno Setup，因此必须使用 `/S /D=原安装目录`；`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART` 不适用于该安装包。NSIS 显式 SetOverwrite on、InstallDirRegKey，且 /D 为最后一项，不在目录两边再加引号。原目录来自正在运行的 sys.executable。源码启动使用 LOCALAPPDATA/Programs/DataOmni 为目标，不覆盖 Python。

助手等待安装退出码为 0 后才启动原目录新版 EXE，成功删除自己。失败保留脚本和 update-error.txt。批处理中的 PowerShell 参数以 UTF-16LE Base64 编码，正确处理中文、空格、引号及 cmd 的 %/!/& 字符；编码用于参数保真，不是加密。可读模板见 update-template.bat。

默认当前用户安装无需管理员。覆盖目录不可写时仅安装子步骤使用 RunAs 请求系统 UAC；UAC 无法也不应绕过。重启由原用户助手执行，用户配置和数据不删除。

## 3. 构建产物

命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。先构建候选 EXE、离线冻结自检，再生成 NSIS；成功后可恢复地替换 release。

最终 release 仅以下 4 个文件，无子目录。EXE 与安装包 PE 文件版本均为 1.8.0。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 398,454,197 | 241fc6f62681a3538ade6907330b049759d3fb1256d57beed6b1fd5a48d5ed65 |
| DataOmni.exe | 405,289,844 | fab3786ae5d370cf51b616d29e5036b795eeb2a4627f0f12098a47ed882b841f |
| DataOmni.exe.sha256 | 80 | e20ba35a3441ccfcbb86d737ebca6378abc8fe1ba0c1a2ca2621d31adfa5bb1a |
| update.json | 336 | 35f9d8845ec41dee257d8c441900a56d7701797f14307bd5563a710c7b445215 |

## 4. 验证结果

- 全量回归 **331 项全部通过**（原有 317 + 新增 14），耗时 184.890 秒，详见 regression-final.log。原先一次全量运行中旧通知测试寻找「前往下载新版本」失败，已改为验证立即更新确认且浏览器未调用，再完整重跑通过。
- 定向 44 项通过：流式写入、取消前/中、长度不符、校验不符、无大小、非法内容/跳转、网络重试、特殊字符路径、脚本失败、实际 Tk 进度/取消/重试及安装交接顺序。
- 本地慢速 HTTP 夹具使用真实 requests 网络流，截图显示 35.9%、5.8/16.0 MB、剩余约 6 秒；取消清除半成品，Tk 无回调异常。该截图为模拟新版 v1.9.0，**不是远端真实发布声明**。
- 独立子进程创建真实 DataOmniApp，Popen 启动生成脚本后关闭根窗口并以 0 退出；助手确实等待、静默运行隔离 NSIS 测试包、启动替身 EXE、生成重启标志并自删除。夹具只写草稿，不写注册表或快捷方式。证据 handoff/result.json。不是杀掉其他用户进程或执行真实升级。

![更新下载进度](../草稿/release-1.8.0/update_download_progress.png)

冻结 EXE 隔离自检通过：新增下载流、NSIS 脚本、真实进度及取消通过，已有导入/清洗/建模/报告/组合/PCA/词云/情感/交互看板等检查继续通过。正式 EXE 隔离启动通过：版本 1.8.0、图标存在、默认最大化，正常关闭退出码 0。编译、AST 与行尾检查 11 个 Python 文件通过；17 个交付源文件哈希核对一致。

证据：草稿/release-1.8.0/regression-final.log、static-checks.json、download-ui.json、handoff/result.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。

## 5. 限制与未运行项

未联网下载真实 GitHub 安装资产、未远端发布，未在另一台物理机器/全新虚拟机执行版本迁移；未实际触发管理员 UAC，也未覆盖用户现有安装。生产 NSIS 安装包的自动覆盖/重启完整链以相同 NSIS 命令的隔离夹具验证，正式 EXE 另做冻结自检和启动验证。代理 PAC 不执行，静态系统代理及 requests 环境代理沿用既有实现。

更新仍要求用户点击并确认保存工作；不自动保存当前会话。安装失败不会强行启动新程序，需查看临时目录错误文件并重新打开原 EXE/重试。包无 digest 时完整性防截断不等于签名验证。已有 v1.7.0 不具备内嵌更新逻辑，首次进入 1.8.0 仍需安装本次交付包；此后 1.8.0 可在远端发布更高版本时使用内嵌更新。

## 6. 回滚

旧版 1.7.0 四件套完整备份：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261214-143015-290726。回退时先另存当前 release，再整体恢复该备份四件套，避免混用版本与校验文件。

source-before 在本次实现已开始后创建：updater.py/settings_frame.py 包含早期实现，不能当作完整 1.7.0 基线整体覆盖。其余仅本次范围文件的快照用于对照；需要回退应按本报告列出的更新函数、UI 入口、版本及安装契约逐项撤销，保留用户其他改动。source-delivered/静态哈希对应本次交付源码，勿删除原始数据。

## 7. 用户手动 Git 建议

提交说明：发布 1.8.0：新增软件内下载与静默覆盖重启更新。

标签建议：1.8.0-软件内静默更新。本次未执行任何 Git 命令或远端上传。
