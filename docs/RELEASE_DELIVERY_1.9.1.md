# DataOmni 1.9.1 交付记录

## 功能变更

- 删除“一键汉化”按钮及回调、DataSession 自动映射 API、词典查询模块、设置页词典区块、教程中的自动翻译说明。
- 删除 `src/core/header_translator.py`、`src/core/stardict_dictionary.py` 与 851,288,064 字节的 `assets/stardict.db`；活动资源目录不存在 dict_mapping.json 等翻译词表。
- 保留“自定义汉化”、双击表头改名、“恢复原文”、最初列身份、撤销及日志。两个按钮从同一 Grid 行第 0、1 列排列，没有空白占位。
- 修改列名后，数据表、清洗列表、可视化字段和模型目标/特征控件同步更新；保留数据值及清洗结果，清除过期图表/模型以重新分析。
- `build.py` 只收集明确列出的图标、字体/授权、示例资源，防止重新误带自动翻译数据库。没有新增或删除 Python 包依赖；SQLite/MySQL 数据导入依赖和 jieba 词云分词资源继续保留。

## 验证结果

- 全量回归：335 项通过、0 失败、0 错误，测试耗时 261.866 秒。删除 7 项仅针对自动翻译/词典的旧测试，新增 7 项 1.9.1 测试；同时保留、更新了手动改名/恢复、异步刷新与五算法兼容测试。
- 第一轮回归发现一个旧测试仍断言整目录资源收集，已更新为资源白名单断言。一次复跑在既有聚类图尺寸测试中停顿，终止后该用例单独通过；最终全量复跑完整通过。生产绘图逻辑未因此修改。
- 冻结 EXE 隔离自检通过：实际运行 CSV/Excel/TXT、清洗/撤销、图表、五算法、报告、四主题及手动表头流程；检查解包资源和模块加载结果，确认没有自动翻译数据库/模块。
- 最终发布 EXE 从隔离目录常规启动，通过实际窗口句柄确认版本 1.9.1、默认最大化和图标句柄，发送 WM_CLOSE 正常关闭，退出码 0。
- 进一步读取 EXE CArchive/PYZ 模块表，没有 stardict/header_translator/dict_mapping 项；Windows PE 图标资源存在。
- 97 份 Python 文件编译通过；pip check 通过；`git -c core.whitespace=cr-at-eol diff --check` 通过（保留仓库原有 CRLF）。

验证证据：

- [完整回归日志](../草稿/release-1.9.1/regression-verbose.log)
- [回归结果](../草稿/release-1.9.1/regression-result.json)
- [冻结自检](../草稿/release-1.9.1/frozen-smoke.json)
- [最终 EXE 常规启动与关闭](../草稿/release-1.9.1/normal-startup.json)
- [包内资源审计与体积比较](../草稿/release-1.9.1/package-audit.json)

## 1440×900 真实界面截图

1. [删除按钮后的紧凑按钮组](../草稿/release-1.9.1/01_header_buttons_1440x900.png)
2. [自定义汉化：age → 年龄，表格与可视化 X 字段同步](../草稿/release-1.9.1/02_custom_headers_1440x900.png)
3. [恢复原文：表格与 X 字段恢复 age，数据保持不变](../草稿/release-1.9.1/03_restored_headers_1440x900.png)

截图通过真实 Tk 窗口捕获；配置使用临时 preferences.json，不覆盖真实用户配置。

## 发布四件套

| 文件 | 字节 |
| --- | ---: |
| DataOmni.exe | 181,215,221 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 180,478,039 |
| update.json | 303 |

EXE SHA-256：

```text
8826b0b7735e7ee9b0032ed48e1142816d6fd30eb8f9a4d217be74f2dd22b029
```

EXE 从 1.9.0 的 405,645,509 字节降至 181,215,221 字节，减少 55.33%。安装包从 398,801,919 字节降至 180,478,039 字节。版本来源、EXE 文件属性和 update.json 均为 1.9.1。

候选通过自检后才替换 release；旧版按现有构建流程移入 `草稿/回收站/release-20261214-192722-027577`。历史交付文档和旧版备份保留历史证据，不参与当前源码运行或新版本打包。本轮没有新增依赖、执行安装覆盖或发布 GitHub Release；已验证的是当前 Windows 上的隔离启动和本地发布产物。
