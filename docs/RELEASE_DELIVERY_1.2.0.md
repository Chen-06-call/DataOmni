# DataOmni 1.2.0 数据预览交互增强交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-13（Asia/Hong_Kong）。本次从 1.1.0 升级为 1.2.0，完成本地发布。

## 1. 修改文件与范围

| 文件（相对项目根目录） | 改动 |
|---|---|
| src/ui/data_preview.py | PreviewInteractions：列宽边界/滚动定位、拖拽、主题右键菜单、复制和后台导出 |
| src/ui/main_gui.py | 主预览表接入交互，渲染时绑定源行位置，搜索窗口传入偏移，换肤/退出时维护菜单 |
| src/version.py | 唯一版本来源升级为 1.2.0，标题/设置/PE/安装包/清单复用 |
| tests/test_v120.py | 12 项真实 Tk 回归：拖拽、多选、完整值、重复索引、搜索窗口导出、失败恢复等 |
| tests/frozen_smoke.py | 冻结程序中验证拖拽、右键上下文、剪贴板及搜索窗口 XLSX 子集 |
| tools/capture_v120.py、tools/capture_v120_native_menu.py | 实际 Tk 事件截图、原生菜单窗口捕获和 CSV/Excel 样例核验 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 当前使用说明、设计边界、版本记录与交付入口 |

未新增依赖，未改业务核心模块或数据库结构。构建沿用原 build.py、PyInstaller onefile/noconsole 和 NSIS，不更换打包链。原有工作区内容保留，仅在本任务范围增量修改。

## 2. 交互与版本口径

表头分界处在逻辑 3 像素容差内显示双向箭头，随高 DPI 缩放；水平滚动按实际列宽和 xview 偏移计算。进入手动拖拽后固定各列实际宽度，防止 ttk 自动挤窄邻列。当前数据集刷新预览/搜索时保留手动列宽，新导入重置自动列宽。

仅主数据预览启用 extended 多选。Ctrl/Shift 多选后，右键已选行保留多选，右键未选行切换到该行。空白/表头不弹数据菜单，忙碌状态不给出可变更上下文。

复制使用原数据 iat 值，不带显示留白和 200 字符截断；字符串本身空格保留，缺失值复制为空。整行使用制表符分隔，原单元格中的制表符和换行原样保留。

每个 Treeview item 明确映射原 DataFrame 行位置。搜索跳到第 1000 行以后仍使用 source_start + offset，不按可重复的 DataFrame 索引标签或显示文字反推。选中行按表格顺序通过 iloc 截取所有原列，CSV/XLSX 不写出索引，复用 export_data 原子写入和 run_job 后台执行。原始文件与会话数据不改变。

版本 1.1.0 → 1.2.0；历史发布记录保持原版本。release/update.json 由版本真源生成，更新链接指向 v1.2.0，日期 2026-12-13。本次没有远端上传或公开发布。

## 3. 构建产物

最终 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release 仅含四个文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni-Setup.exe | 351,192,339 |
| DataOmni.exe | 357,257,754 |
| DataOmni.exe.sha256 | 80 |
| update.json | 357 |

EXE SHA-256：

f4199acb9e6758198bc2a876896c75eef2c7d553ccb589cdfc6ffcbe7307b607

安装包 SHA-256：

a3cdd79099dedf7eb0b09d950d039bced9c419f34e2ea46d5342f305fd89dc35

构建命令：.venv\Scripts\python.exe -X utf8 -B build.py --publish。

证据：
- 草稿/release-1.2.0/build-final.log
- 草稿/release-1.2.0/build-result.json
- 草稿/release-1.2.0/frozen-smoke.json
- 草稿/release-1.2.0/exe-startup/startup-result.json

## 4. 验证结果与截图

- 定向测试 12 项通过，全量回归 235 项通过（已有 223 项 + 新增 12 项），耗时 161.161 秒。
- 原有 60000 行后台导入/汉化/搜索、1000 行预览、五种建模、报告、词云、缺失诊断、SQLite 与主题功能继续通过。
- 拖拽验证：商品名称列从 200 像素调整至 380 像素，邻列不被自动挤窄，刷新预览后保留；水平滚动后定位/最小宽度约束通过。
- 复制验证：长于 200 字符的原文完整复制，空白/缺失处理、整行制表符、中文状态提示通过。
- 导出验证：6 条教学数据中选中第 2/4/6 条，CSV 和 Excel 均只有对应 3 行，所有值逐项核对；重复索引没有额外匹配。
- 搜索窗口验证：在原表第 1202 行的重复索引样例导出正确；冻结 EXE 在 60000 行样例中复制值 59999、仅导出该行 XLSX。
- 静态语法、编译及行尾空格检查通过，记录 static-checks.json。
- 冻结 EXE 自检通过，清除项目 Python 路径并使用临时配置目录，实际读取资源/训练/绘图/导出。
- 正式 EXE 启动通过：默认最大化、窗口图标存在、标题版本 1.2.0，正常关闭退出码 0；临时配置关闭自动联网，不覆盖真实偏好。

截图均保存至 草稿/release-1.2.0/screenshots：
- 01_before_drag_1440x900.png：拖拽前。
- 02_after_drag_1440x900.png：拖拽后。
- 03_copied_status_1440x900.png：复制成功提示。
- 04_native_menu_and_copied_status_1440x900.png：右键菜单、多选高亮及复制提示。
- 05_selected_rows_exported_1440x900.png：只导出选中 3 行后的成功提示。

截图方法说明：当前环境整屏抓取失败，菜单单独由 Windows 原生 HWND 绘制。菜单展示图由实际工作台 HWND 与实际原生菜单 HWND 捕获，按 Win32 实际屏幕位置组合，未重绘或伪造菜单文字；对应 JSON 保存坐标和捕获方式。

## 5. 验证限制

以上是本机 Windows、真实 Tk 事件/剪贴板与隔离目录冻结程序验证，不是另一台物理机器或全新虚拟机验收。安装包已由 NSIS 成功生成并验证版本/PE/哈希；本次未实际执行安装/卸载。MySQL 驱动与错误夹具回归通过，不等同真实远端数据库连接。手动列宽只在当前进程/数据集保留，不持久写入用户偏好。

## 6. 回滚

本次开始前的既有源码已复制至 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-1.2.0\source-before，包含当时已有未提交改动；仅按 task-plan.json 中的原文件清单恢复，不整库回退。新建交互测试/截图工具/本报告可按需移出，不删除用户原始数据。

旧 1.1.0 release 已整体备份至 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261213-150144-827583。需要回滚产物时，先保存当前 release，再恢复该备份；不要混用不同版本的 EXE、校验文件与 update.json。

## 7. 手动 Git 建议

建议提交说明：发布 1.2.0：增强数据预览拖拽、复制和选中行导出。
建议标签：1.2.0-数据预览交互增强。
以上仅为建议，本次未执行 Git 提交/推送或远端发布。
