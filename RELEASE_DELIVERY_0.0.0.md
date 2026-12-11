# DataOmni 0.0.0 本地发布交付报告

日期：2026-12-11（Asia/Hong_Kong）。项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。

## 1. 修改文件与范围

以下均为项目根目录下的完整绝对路径；保留原有未提交源码，不修改核心业务接口。

| 文件 | 内容 |
|---|---|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\version.py` | 首个正式版本唯一来源 0.0.0、日期、说明、下载地址 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\updater.py` | 标准库后台检查，数值版本比较、清单校验、失败静默、关闭取消轮询 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\main_gui.py` | 标题/设置显示版本，启动检查，非模态更新提示及浏览器按钮；修正设置窗口重复打开时访问对话框对象的错误 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\build.py` | PyInstaller onefile/noconsole、资源收集、Windows 版本属性、自检、NSIS、SHA 和四件套发布 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\installer.nsi` | 当前用户安装、快捷方式、卸载注册和卸载逻辑；显式 UTF-8 编译 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\frozen_smoke.py` | 随 EXE 分发的离线验收入口 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tools\verify_windows_release.py` | 直接 EXE 与安装后 EXE 的隔离启动、自检及卸载验证 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\.gitignore` | 忽略缓存、环境、草稿、构建、测试临时文件和本地配置；保留示例、文档图及四件套 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\requirements-build.txt` | 构建依赖 PyInstaller 6.22.3，运行依赖文件未变 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\CHANGELOG.md` | 0.0.0 全部阶段功能及更新说明 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\README.md` | EXE/安装包使用、重建、回收、更新发布与 Git 说明 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\DELIVERY.md` | 保留历史报告，增加本次报告入口 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_stage1.py` | 第一阶段独立回归，从草稿迁入，生成文件仍写入草稿 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_stage2.py` | 第二阶段独立回归 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_stage3.py` | 第三阶段独立回归 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_gui.py` | 原有真实 Tk GUI 回归，保留异步导出等待 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_updater.py` | 版本、清单、网络错误、后台线程和关闭测试 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\tests\test_release.py` | 产物验证、版本显示、设置重复打开、更新按钮与生命周期测试 |

本轮前后哈希一致的 8 个现有模块：file_converter.py、data_cleaner.py、chart_generator.py、data_session.py、model_trainer.py、model_gui.py、optimization_support.py、ui_theme.py。基线记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-work\core-before.json`。

## 2. 版本

此前没有统一正式版本来源 → **0.0.0 首个正式版**，依照本次明确要求建立。标题、设置页、EXE 文件属性、安装包文件属性、CHANGELOG、README 与 update.json 同步。未来版本以 version.py 为准。

## 3. 最终四件套

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 仅包含以下 4 个文件，没有子目录或额外清单：

| 完整路径 | 字节 |
|---|---:|
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni.exe` | 90,842,978 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni.exe.sha256` | 80 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\DataOmni-Setup.exe` | 90,603,559 |
| `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release\update.json` | 303 |

EXE SHA-256：`6784bcdc08aa59827ae66576b3911c2702413d221636e426e42f09b55c80a234`。

安装包 SHA-256：`6a503e5dcce6e2b4c25ad01d5d064e4d4a79b8a78e4dde2a90714bfda0405d07`。

最终构建记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\build\20261211-164628-872334\build-result.json`；日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-work\build-final.log`。

旧 release 全部移入 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261211-164809-875762`，未永久删除。包含旧源码包、SHA 文件、validation、stage2-validation 及旧 manifest，可恢复。

## 4. 验证结果

- **47 项 unittest 全部通过**：第一阶段 8、建模 13、辅助优化 3、真实 GUI 8、主题 4、更新 6、发布 5。测试日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-work\tests-final.log`。
- Python 源文件编译检查、`pip check`、暂存/未暂存 `git diff --check` 通过。
- EXE/安装包 Windows ProductVersion 与 FileVersion 均为 0.0.0；EXE SHA sidecar 复算一致；update.json 与版本真源一致。
- 最终 EXE 从草稿内独立工作目录运行，不以项目根目录为工作目录；移除 PYTHONHOME、PYTHONPATH、VIRTUAL_ENV，将 PATH 限制为 System32，使用临时 APPDATA/MPLCONFIGDIR。冻结标识为 true，示例资源、CSV/XLSX/GBK TXT、Tk、四套主题、预览/清洗/撤销/日志、五种图表、五种算法与评估/预测 XLSX 导出全部通过。
- 最终 EXE 常规启动发现真实主窗口“智数全析 DataOmni 0.0.0 | 数据分析工作台”，等待启动更新检查后正常关闭，退出码 0。
- **实际安装/卸载通过**：安装至草稿内独立目录；安装后 EXE 哈希与发布件一致，卸载注册版本正确；安装后的 EXE 同样通过功能自检和真实窗口启动/关闭；卸载移除程序与卸载注册信息。
- 上述安装验证在沙盒外完成，解决沙盒内注册表隔离造成的首次验证失败；安装期间使用当前用户快捷方式与卸载注册，测试完成已卸载。
- 最终 Windows 验收记录：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-validation\windows-full\windows-result.json`；日志：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-work\windows-verification-full.log`。
- 更新测试覆盖同版、低版、高版、0.0.9/0.0.10、非法版本与 URL、损坏 JSON、大小限制、超时/断网静默、后台线程不访问 Tk、点击按钮才调用浏览器和退出取消检查。
- `git ls-files -ci --exclude-standard` 输出为空，忽略规则命中环境/构建/草稿/临时配置，必要示例与发布文件未被忽略。

## 5. 未完成项和边界

- **未上传、提交、推送或创建 GitHub Release**。指定 raw 地址在沙盒内和沙盒外访问均被连接重置（WinError 10054），因此远端可达性、远端清单内容和真实在线新版本跳转尚未验证。版本与清单解析、线程和 GUI 行为均用本地/模拟响应测试。
- update.json 下载 URL 按用户要求指向 v0.0.0 的安装包；需用户上传对应资产和 main 分支清单后才能实际下载。
- Git 工作区**并非零改动**：保留原有未提交改动，新增本次源码与产物；另有缓存、草稿、IDE 配置、临时 CSV 和旧 release 的一次性取消跟踪暂存记录。未执行提交或用 reset 抹掉现有修改。提交这些必要变更后，忽略文件不再作为跟踪文件出现。
- 新机器验证为本机隔离目录/进程环境模拟；没有卸载宿主 Python，没有使用 Windows Sandbox、虚拟机或独立实体新机器。安装包未做代码签名；未覆盖 SmartScreen、不同 Windows 版本、辅助技术、超大数据压力和真实剪贴板内容写入验收。
- 上游 SciPy/PyInstaller 可选模块提示与 Seaborn/Matplotlib 弃用提示存在；当前已测试路径正常，日志保留。

## 6. 重建和回滚

重建：在项目 .venv 中运行 `build.py --makensis <NSIS完整路径> --publish`。构建依赖需预先安装 requirements-build.txt；脚本不自动安装。先运行 `python -X utf8 -B -m unittest discover -s tests -v`，再执行构建。最终验证可运行 `build.py --verify-only` 或 `tools/verify_windows_release.py --install-smoke --output <新草稿目录>`；安装烟测会修改当前用户卸载注册和快捷方式，已有正式安装时会停止，避免覆盖。

回滚：先关闭 DataOmni。将本次 release 整体另存，恢复上述草稿回收站里的旧 release；恢复 `草稿/release-work/before/` 中的 main_gui.py、README.md、DELIVERY.md，只撤销本轮新增文件与 main_gui 的版本/更新接入。不要用整库 reset 覆盖原有未提交修改。取消本次生成文件的暂存取消跟踪时，只对本轮清单路径恢复索引；该清单保存在 `D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-work\generated-tracked-before.txt`，额外包含 IDE 配置和根目录 tmp CSV 的取消跟踪。

## 7. Git 建议

先审阅源码变更与取消跟踪记录，再由用户手动提交。建议提交信息：「发布智数全析 0.0.0：桌面打包、后台更新与目录规范」。建议标签：`v0.0.0`（首个正式版）。本次仅执行用户要求所需的本地状态/忽略检查和生成文件取消跟踪，未执行 commit/tag/push。
