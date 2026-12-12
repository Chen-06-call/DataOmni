# DataOmni 0.5.0 中文词云与更新网络改造交付

项目：`D:\Class\PythonDataAnalysisAndVisualization\DataOmni`。日期：2026-12-12（Asia/Hong_Kong）。版本 **0.4.0 → 0.5.0**。

## 1. 修改文件与依赖

| 文件（相对项目根目录） | 修改 |
|---|---|
| src/core/updater.py | Releases API、显式 Windows 静态代理、有限重试、按证书失败回退、保留三态及旧启动契约 |
| src/core/text_analysis.py | 新增独立本地中文分词、词频、过滤与统计快照 |
| src/core/chart_generator.py | 注册第 25 种图表，新增 generate_wordcloud(Series)，保留原参数并增加可选词云参数 |
| src/paths.py | 新增 WORDCLOUD_FONT，通过既有 RESOURCE_ROOT/_MEIPASS 定位 |
| src/ui/main_gui.py | 词云参数、文本类型置灰、后台生成、词频预览/导出、复用保存/复制/报告 |
| src/version.py | 0.5.0 版本、说明及 2026-12-12 日期，下载 URL 随版本生成 |
| assets/fonts/ | 完整 Noto Sans SC TTF、OFL 1.1 授权及来源/哈希记录 |
| assets/examples/text_reviews.csv 与 .source.json | 12 行人工编写的中文教学文本及来源说明，不冒充真实调查 |
| requirements.txt、requirements-lock.txt | 新增 requests、jieba、wordcloud 及必要依赖 |
| build.py | 收集 jieba/wordcloud 数据、certifi CA；现有 assets 整目录收集已覆盖字体、授权和示例 |
| tests/test_v050.py、tests/update_fixtures.py | 新功能测试与 Releases HTTP 离线响应夹具 |
| tests/test_updater.py、test_v040.py、test_v030.py、frozen_smoke.py | 迁移旧网络 mock 到新传输协议，保留原场景；旧 24 图单独锁定，词云独立验收 |
| tools/capture_v050.py、docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 实拍截图、说明、变更与发布入口 |

实际安装到项目 `.venv`：requests **2.34.2**、jieba **0.42.1**、wordcloud **1.9.6**；必要传递依赖 certifi **2026.11.20**、charset-normalizer **3.5.3**、idna **3.22**、urllib3 **2.8.0**。安装已获用户明确授权；镜像未返回后中止，使用 PyPI 安装成功。记录 `草稿/release-0.5.0/dependencies-retry.log`，`pip check` 通过。

原清洗、会话、模型训练/多模型、报告业务模块与 stardict.db 的 SHA-256 与改前一致，未改数据库结构、用户原始文件或系统代理/证书。任务前未提交工作保留；没有执行 Git 命令、提交或远端发布。本次只读访问用户指定 Releases API，以及获授权的依赖/字体来源。

## 2. 更新请求修复：证据、行为与边界

### 改前、改后实测

`草稿/release-0.5.0/network-before.json`：本机注册表静态代理未启用，也未检测到系统代理。原 raw 请求返回 URLError，API 使用原标准库 TLS 验证请求获得 HTTP 200。不能据此宣称已证实某一地区封锁，也不能把 urllib 一概解释为不支持 Windows 代理；本轮确认的是两个请求源在本机可达性不同。

`network-after.json`：新 requests 链路使用 API **一次成功**，检查时远端正式版为 **0.4.0**，低于本地 **0.5.0**，返回 `remote_older`；`tls_unverified=false`，未使用证书忽略回退。本机未启用真实代理，因此代理部分使用注册表模拟和请求参数断言验证，未宣称真实代理服务器联通。

### 请求逻辑

- 唯一请求源为 `https://api.github.com/repos/Chen-06-call/DataOmni/releases/latest`。读取 tag_name（允许 v 前缀）、body、published_at 和 assets；优先 DataOmni-Setup.exe，其次 DataOmni.exe，下载链接仍限制为本项目 HTTPS Release。
- 拒绝草稿、预发布、无版本、缺安装资产、无效 JSON、异常域名和过大响应。保留 update.json 供发布及兼容消费者使用，应用不再请求 raw 清单。
- 显式读取当前用户 `Internet Settings` 的 ProxyEnable、ProxyServer、ProxyOverride：支持全局 host:port 或分协议静态 HTTP/HTTPS 代理及绕过规则；保留 requests 环境代理支持。注册表只读，不修改用户设置。PAC、SOCKS 和企业代理协商认证未实现。
- 超时/连接错误最多再试两次，最多三次请求；429/部分临时服务错误同样有限重试，普通 404/清单问题直接保留失败。单次连接最多 3 秒，读取默认 5 秒，线程后台运行，关闭不阻塞主窗口。
- 首次及下一次检查默认 `verify=True`。仅本次 SSLError 后按用户要求将剩余尝试设为 `verify=False`；不全局关闭验证或警告。状态结果记录 attempts/tls_unverified。该回退降低服务端身份验证保证，可能受中间人影响；应用只提示并让用户主动打开浏览器，不自动下载、安装或执行。
- 继续精确区分 update_available、latest、error、remote_older，手动失败文案不变；原启动 check_for_update 接口仅返回新版，失败仍静默。

## 3. 词云、字体与图表交互

`analyze_text(Series)` 按原记录分词累计，不去重文本；空值、空白、非文本单元格忽略，剔除常用停用词、纯标点/纯数字和少于两字符的词，英文合并大小写，HMM=False。默认上限 200 万字符，超限明确报错，不悄悄抽样。完整词频按频率降序和词语排序，图片最大词数仅限制显示，词频导出不截断。

`generate_wordcloud(Series, max_words, background_color, ...)` 使用 WordCloud+显式字体路径生成图像，Matplotlib Figure 包装，支持配色、标题与 PNG/JPG/SVG/报告。种子 42 保证同输入可复现。UI 显示 object/string 文本列、最大词数 1–1000 和背景颜色；隐藏 X/Y、大小、汇总和轴名样式，无文本列时类型项灰显并解释。分词和词云在后台，原 DataFrame 不改，完成后可在「词频分析」查看前 100 项或导出全部 CSV/Excel。

字体为 **Noto Sans SC Regular**（未改字体字形/字体文件），10,540,644 字节、30,890 个字形，验证覆盖“智数全析中文词云数据分析人工智能”。来自 Google Fonts 官方 fonts.gstatic.com，OFL 1.1 授权与 Adobe 版权声明保留在 `assets/fonts/NotoSansSC-LICENSE.txt`，具体来源见 `font-source.json`。没有复制 Windows 微软雅黑。

字体 SHA-256：`450625c8d46ab3df97b7904ded955ec2746d17ec76740cb1e91d1ba63a0f89af`。

字体基于 `src.paths.RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))` 定位。打包 assets 包含字体/授权，同时显式收集 jieba 词典、wordcloud 资源和 CA。词云背景由用户设置，深色主题不覆盖用户所选背景。

示例为人工编写的教学文本，共 12 行，不是调查数据。实际分析得到 80 个不同词语，“数据分析”6 次、“数据”5 次、“中文”4 次；该结果只说明示例文本的词频，不代表真实用户需求、情感或因果关系。

## 4. 验证与截图

- 最终全量 **143 项全部通过**（原有 129 项 + 新增 14 项），日志 `草稿/release-0.5.0/regression-final.log`。首轮同样全部通过。
- 迁移测试仅适配请求协议与 mock：原版数值比较、同/新/旧版本、错误静默、手动状态、下载点击等场景均保留；旧 24 图测试保持旧图输入口径，词云独立验证。
- 新增覆盖：Release 资产/版本/域名验证、超时重试次数、实际代理参数、Windows 注册表静态代理/绕过/禁用、TLS 回退范围、响应大小、词频与空值/标点/停用词、字体字形与 _MEIPASS 路径、确定性/词数/背景、PNG/JPG/SVG、后台 UI/失败恢复/四主题和表头改名。
- Python **56** 份文件编译通过，保护文件哈希通过，来源字体哈希匹配。证据 `source-validation.json`。
- 源码完整离线自检已通过：原数据导入、24 图、五算法、多模型、报告、设置/教程/主题；新词云使用独立缓存 `source-smoke/jieba-cache/frozen-only.cache`，输出 PNG/SVG、词频 CSV 和嵌图 Word。记录 `source-smoke/frozen-smoke.json`。
- **冻结 EXE 独立词云自检已通过**：version=0.5.0、frozen=true；运行时字体来自 `C:\Windows\TEMP\_MEI...\assets\fonts\NotoSansSC-Regular.ttf`，确认位于解包根目录内；包内 jieba/dict.txt 存在，使用新建独立缓存初始化。真实生成 80 词中文词云、PNG/SVG、完整词频 CSV 和嵌图 DOCX，已查看冻结程序输出的 PNG，中文无乱码。未依赖系统 Noto 字体或项目 Python/PATH。
- 冻结记录 `草稿/build/20261212-160012-456155/isolated-smoke/frozen-smoke.json`；实际图片 `isolated-smoke/frozen-wordcloud.png`；独立缓存 `isolated-smoke/jieba-cache/frozen-only.cache`。此前各阶段、模型/多模型、报告、主题/教程/设置亦通过冻结自检。
- 最终 release EXE 隔离正常启动通过：移除项目 Python/虚拟环境变量，PATH 限 System32、APPDATA/Matplotlib 使用独立目录；标题显示 0.5.0，窗口类图标存在，关闭退出码 **0**。记录 `草稿/release-0.5.0/windows-final/normal-startup.json`，截图 `windows-final/startup.png` 为本机实际 175% 缩放的 2240×1470 客户区，已查看布局无明显异常。

真实 Tk 截图位于 `草稿/release-0.5.0/screenshots`，均为 **1440×900** 客户区，已查看无乱码/明显重叠：

| 文件 | 内容 |
|---|---|
| 01_wordcloud_parameters_1440x900.png | 文本字段、最大词数、背景色表单，X/Y 隐藏 |
| 02_chinese_wordcloud_1440x900.png | 示例中文词云、标题和统计口径 |
| 03_word_frequencies_1440x900.png | 文本/数值对齐的词频表，词语/词频 |
| 04_wordcloud_dark_1440x900.png | 深色主题、自定义深色背景和 Set2 配色 |

截图脚本还检查 1040、1120、1440、1920 四档宽度，字段、参数和生成入口均保持在窗口横向范围内，长表单沿用局部滚动。记录 `screenshots.json`。

## 5. 发布产物及限制

沿用 `.venv\Scripts\python.exe -X utf8 -B build.py --publish`：候选冻结自检通过后才生成安装包、校验并替换 release；旧四件套整目录移至草稿回收站，不永久删除。

`D:\Class\PythonDataAnalysisAndVisualization\DataOmni\release` 现仅包含四文件，无子目录：

| 文件 | 字节 |
|---|---:|
| DataOmni.exe | 349,408,201 |
| DataOmni.exe.sha256 | 80 |
| DataOmni-Setup.exe | 343,310,347 |
| update.json | 292 |

EXE SHA-256：`d560a1ebad1ed1ce676672f0afcf41bdf5b6617a09abdb0d681b98e0603c6beb`。

安装包 SHA-256：`79d51d42eba2e5dc9b61cf41df4a4be1a8d5f08ea8f5b3c3261d9c33c184f84c`。

构建日志 `草稿/release-0.5.0/build.log`；结果 `草稿/build/20261212-160012-456155/build-result.json`；最终独立 SHA/PE 版本/四件套校验 `草稿/release-0.5.0/artifact-check.json`。两份 PE 版本均为 0.5.0，sidecar 与 EXE 复算一致，清单与版本真源一致。

```json
{
  "version": "0.5.0",
  "release_notes": "v0.5.0 新增中文词云与文本分析，更新检查支持 Releases API、系统代理及重试。",
  "download_url": "https://github.com/Chen-06-call/DataOmni/releases/download/v0.5.0/DataOmni-Setup.exe",
  "update_time": "2026-12-12"
}
```

本次仅发布本地 release，不创建或上传 GitHub Release。API 返回哪个版本由远端发布状态决定，不能将本地构建当作远端已更新。正常 TLS 请求已实测，证书错误/网络/代理分支由自动测试模拟；本机未配代理，未覆盖真实 PAC/企业环境。隔离 PATH/APPDATA 自检可证明对本机项目 Python 与用户配置的独立性，不替代真实新机器、跨 Windows 版本安装/卸载验收。词云对汉字/拉丁字母有字体保障，其他文字覆盖取决于字体；文本分析为分词词频，不是情感或语义模型。

## 6. 回滚

改前对应源码、依赖清单及文档位于 `草稿/release-0.5.0/before`。关闭程序后仅恢复本次对应文件，勿覆盖任务前其他工作。旧 0.4.0 release 备份至 `草稿/回收站/release-20261212-160405-494312`，恢复前先另存现版本。新增字体、文本示例和测试是本轮文件，可另存；原数据、词典、系统代理和用户配置无需迁移。新增 Python 依赖可保留，不要求卸载才能运行旧版。

## 7. 用户手动提交建议

中文提交：“修复更新网络请求并新增中文词云与文本分析，发布 DataOmni 0.5.0”；标签建议 `v0.5.0`。本轮未执行 Git 命令或提交/推送。
