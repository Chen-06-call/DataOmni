# DataOmni 0.1.0 本地发布报告

日期：2026-12-11。项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。

## 1. 修改范围

- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\version.py`：版本从 0.0.0 升级为 **0.1.0**，更新说明使用用户指定原文；下载 URL 自动对应 v0.1.0。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\CHANGELOG.md`：增加高 DPI、Grid 自适应、图标工具栏、扁平设计和图标/安装包记录，保留 0.0.0 历史。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\README.md`、`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\DELIVERY.md`：更新当前发布版本及交付入口。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_updater.py`：更新版本相关断言为读取唯一版本来源，保留同版/旧版/新版测试，避免后续发版再次写死旧版本。
- `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\verify_windows_release.py`：增加启动截图和窗口图标验证；Tk 默认图标可能存储在窗口类上，按 Windows 规则读取类图标作为回退。

主窗口/设置页、Windows 文件属性和安装包版本均读取 version.py，无需改写界面内的版本字符串。main_gui.py、model_gui.py、ui_widgets.py、file_converter.py、data_cleaner.py、chart_generator.py、data_session.py、model_trainer.py、optimization_support.py、updater.py、build.py、installer.nsi、DataOmni.ico 共 13 个文件的 SHA-256 与本轮改动前一致，无业务或界面行为变更，无新增依赖。基线：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\protected-before.json`。

## 2. 版本同步

**0.0.0 → 0.1.0**。EXE 和安装包的 FileVersion/ProductVersion 均为 0.1.0，窗口标题为“智数全析 DataOmni 0.1.0 | 数据分析工作台”。

release/update.json 与指定四字段内容完全一致：

```json
{
  "version": "0.1.0",
  "release_notes": "v0.1.0 UI大升级：支持高DPI缩放、现代化栅格布局自适应窗口大小、图标化工具栏与扁平化设计，软件专属图标及安装包已更新。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.1.0/DataOmni-Setup.exe",
  "update_time": "2026-12-11"
}
```

## 3. 最终产物

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` **仅有以下四个全新文件，无子目录**：

| 完整绝对路径 | 字节 |
|---|---:|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni.exe` | 91,913,206 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni.exe.sha256` | 80 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni-Setup.exe` | 91,696,294 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\update.json` | 359 |

EXE SHA-256：

`9501de35d9cddb64c3bc67ab51d297e7949aa311bf388dc2b57894b299b74c06`

安装包 SHA-256：

`c76453ebee9a3ac82b8f996611474ca4f2c1d9bbd5c2fd43b10c4d9561b3d75f`

执行项目 `.venv` 的 `build.py --publish`，使用 PyInstaller 6.22.3 的 onefile/noconsole、最新 DataOmni.ico 和资源目录，随后使用现有 NSIS 编译安装包。全部构建与 EXE 自检成功后才替换 release。

旧四件套移入 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261211-185404-961976`，已从 release 移除，可恢复，无永久删除。

## 4. 验证结果

- **54 项回归测试全部通过**，覆盖第一至三阶段、现代化布局/缩放、主题、更新与发布逻辑。日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\tests.log`。
- 更新清单与版本真源一致，EXE sidecar SHA-256 复算一致，release 恰为四文件，PE 中 8 帧图标与最新 DataOmni.ico 逐帧一致。记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\artifact-check.json`。
- 构建时和发布后均运行冻结 EXE 自检，确认冻结状态及版本为 0.1.0；CSV/Excel/GBK TXT、示例资源、Tk/四主题、清洗/撤销/日志、五图、五种算法及指标/预测导出通过。
- 从隔离工作目录运行最终 release/DataOmni.exe，清除 PYTHONHOME/PYTHONPATH/VIRTUAL_ENV、PATH 限为 System32、使用独立 APPDATA。真实窗口标题显示 0.1.0，窗口类图标存在；截图抽查品牌图标、工作台布局和空状态无异常；正常关闭退出码 **0**。
- 启动截图：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\windows-final\exe-startup\startup.png`，2240×1470 客户区，当前系统为 175% 缩放。
- 最终烟测记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\windows-final\windows-result.json`；日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\smoke-final.log`。
- 构建记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-185227-230215\build-result.json`；完整构建日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\build.log`。

## 5. 发布边界

本次发布目标为本地 release 目录，已完成。未上传、创建 GitHub Release 或推送；清单中的 v0.1.0 URL 需要远端同名资产上传后才可下载。本轮未重复安装/卸载验收，仅构建安装包并检查版本与图标；EXE 功能与启动烟测已实际运行。未进行独立新机器测试。

## 6. 回滚

关闭 DataOmni，将现 release 另存后恢复上述回收站中的旧四件套。源码版本和说明等本轮改前文件备份在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-0.1.0\before`，按文件原位置恢复即可；不恢复或清理其他未提交文件。不需要依赖或用户配置回滚。

## 7. Git 建议

本轮未执行提交、标签、推送或索引变更。建议用户审阅后提交「发布智数全析 0.1.0：现代化界面与桌面安装包」，标签 `v0.1.0`。既有未提交改动保持原样。
