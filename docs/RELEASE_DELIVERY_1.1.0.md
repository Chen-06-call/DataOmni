# DataOmni 1.1.0 交付记录

日期：2026-12-13（Asia/Hong_Kong）。

## 修改内容

- `src/ui/main_gui.py`：默认最大化启动；懒加载设置/辅助优化；导入、清洗概览、表头汉化/恢复、撤销、预览与搜索统一接入后台任务和状态栏进度。
- `src/ui/data_preview.py`：新增预览范围限制、1000 行渲染上限和全表字面搜索计算。
- `src/core/data_cleaner.py`：新增多值字段按分隔符拆分、括号/引号清理和多行展开。
- `src/ui/missing_gui.py`、`src/ui/batch_import_dialog.py`、`src/ui/database_dialog.py`：大表异步概览与导入完成后的日志/诊断结果衔接。
- `src/core/optimization_support.py`：清洗日志统计避免重复整表 `duplicated()` 扫描。
- `src/version.py`、`docs/README.md`、`docs/CHANGELOG.md`：版本统一为 1.1.0，并补充性能与交互说明。
- `tests/test_v110.py`、`tests/frozen_smoke.py`、`tools/capture_v110.py`：新增异步、预览、搜索、拆分、冻结自检和截图证据。

## 验证

- Python 编译和 AST/空白检查：通过。
- 全量回归：223 项通过（原有 207 项 + 本次新增 16 项）。
- 60000 行 CSV：导入 0.591 秒，表头汉化 0.430 秒，恢复原文 0.302 秒，全表搜索 0.267 秒；主线程心跳最大间隔 0.156 秒。
- 预览：全部/自定义均最多渲染 1000 行；第 60000 行搜索命中、高亮和定位通过。
- 冻结 EXE 自检：通过，包含原有导入、清洗、图表、五种算法、报告、词云、SQLite 及本次 1.1.0 流程。
- EXE 启动烟测：通过；标题为 `智数全析 DataOmni 1.1.0 | 数据分析工作台`，窗口图标存在，默认最大化，正常退出。

## 本地发布产物

`release/` 仅包含以下四个文件：

| 文件 | 大小 | SHA-256 |
|---|---:|---|
| `DataOmni.exe` | 357,247,964 bytes | `de7e226e75696883f0b48a9c2ea4864403d4cb8907c90e04831f97353aac9adf` |
| `DataOmni.exe.sha256` | 80 bytes | 与 EXE 内容校验一致 |
| `DataOmni-Setup.exe` | 351,180,894 bytes | `bbe8a7269ee2aeef2ddf989cd34b55d97ae585d5ad414dc9eb0afc5e9f5e7b2e` |
| `update.json` | 353 bytes | 版本 1.1.0，日期 2026-12-13 |

过程截图、性能心跳和启动证据位于 `草稿/release-1.1.0/`；旧 release 备份位于 `草稿/回收站/`，未删除。

## 限制与回滚

性能数据来自本机 Windows/Python 3.13、60000 行教学 CSV，不能视为任意机器或任意数据规模的保证；数据仍需装入内存。Tk 控件只在主线程创建，后台线程负责读取和计算，结果通过 Tk `after` 回到界面。回滚本次代码可恢复本次修改文件；回滚产物可将 `草稿/回收站/release-20261213-133432-585885/` 恢复为 `release/`。
