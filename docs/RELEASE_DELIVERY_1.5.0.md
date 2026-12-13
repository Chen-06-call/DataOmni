# DataOmni 1.5.0 PCA 降维可视化交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-13（Asia/Hong_Kong）。版本：1.4.0 → 1.5.0。

## 1. 修改文件与范围

| 文件（项目根目录下） | 内容 |
|---|---|
| src/core/chart_generator.py | perform_pca_and_plot：有效行校验、StandardScaler、PCA、解释率与分类着色 2D/3D Figure |
| src/ui/pca_dialog.py | 懒创建的 PCA 配置窗口，数值字段复选框、维度、颜色分组与后台生成 |
| src/ui/main_gui.py | 可视化独立入口、PCA 图表保护、报告标题、3D 主题与窗口退出清理 |
| src/version.py | 唯一版本来源 1.5.0，标题/设置/PE/清单复用 |
| build.py | 显式收集 mpl_toolkits.mplot3d；沿用原打包链 |
| tests/test_v150.py、tests/frozen_smoke.py | 13 项新增回归，以及冻结 EXE 真实配置、导出与报告自检 |
| tools/capture_v150.py | 真实窗口二维/三维截图及高清图片和报告样例 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 当前说明、设计口径、版本与交付入口 |

未安装新依赖，复用现有 scikit-learn/Matplotlib。未改变旧 25 种图表配置、数据会话、清洗、建模、模型离线预测及既有导出业务接口。不执行 Git 命令或远端上传。

正式产物在 release；截图、日志、教学报告、过程文件统一存于草稿/release-1.5.0。

## 2. 版本变化、功能与计算口径

src/version.py 为唯一版本来源，更新至 1.5.0。CHANGELOG、README、窗口/设置标题、PE 文件版本与安装包同步。release/update.json 由 build.py 自动生成，版本 1.5.0，日期 2026-12-13，下载链接指向 v1.5.0 安装包。历史文档保留原版本事实。

可视化页点击“PCA 降维分析”，默认勾选数值特征，非数值/布尔字段置灰，支持全选/清空、2D/3D 及可选分组。数值聚类标签可作为颜色类别，不能把高基数连续值误当作少量类别；分组上限 30 类。

函数接口：perform_pca_and_plot(df, feature_cols, n_components=2, color_col=None)，返回 Figure 与各主成分解释率数组。少于两个数值特征、缺失/重复字段、维度不合规、全常量、有效样本不足等均给出中文错误。3D 至少需要三个特征和三行有效样本。

先取所选数值特征的有限完整行，再用 StandardScaler 标准化，最后拟合 PCA。缺失或无穷特征行仅在本次 PCA 中略过，不修改/填充当前数据；图中注明有效数、略过数。颜色按有效行位置取值，重复 DataFrame 索引不导致颜色错配；分组缺失使用独立类别。颜色列不自动参与降维，除非用户同时勾选为特征。

解释率和投影按全部有效行计算。仅显示阶段超过 20,000 点时作确定性均匀抽样，图内注明绘制点数；不会把抽样统计冒充全量解释率。坐标轴显示各成分方差百分比，图下与状态栏显示“共生成N个主成分，累计方差解释率：XX%”。PCA 属于无监督投影，类别着色仅供解释，不能作为分类准确率或因果结论。

配置在主线程读取，计算/绘图通过 run_job 后台执行，主线程只提交 Figure 与状态；后台不读取 Tk 控件。Loading 与禁用生成按钮，异常后恢复。普通图表防抖预览不能覆盖 PCA；明确点击旧图生成入口仍按旧参数绘制。PCA 不改训练结果和原 DataFrame。

高清导出 PNG/JPG/SVG 和 Word/Markdown 报告复用既有 Figure 快照链。报告使用 PCA 专属标题和累计解释率，避免沿用普通图表名称；图内保留各成分解释率。三维轴标签单独预留空间，Z 轴与三维面板同步主题。

## 3. 构建产物

构建命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`。沿用 PyInstaller onefile/noconsole、既有 DataOmni.ico 与 NSIS；候选程序隔离自检通过后才替换旧 release。

最终 release 仅包含以下四个文件，无子目录。EXE 与安装包的 Windows 文件版本均为 1.5.0。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 351,218,071 | 3747ab8c5b7ae194a76283625c28f4e604cb5d84fbc68887686f2853a34a6c46 |
| DataOmni.exe | 357,283,762 | dfe0920715177aa3ecf04d1ccc087a278c21a3246ff9b6354f0741e7babcf542 |
| DataOmni.exe.sha256 | 80 | 978a39af143de2fe5ddee4b145ade183e211ff5672cf8a0caae25876ccff555f |
| update.json | 357 | 4b9ac604118a8ef5b780d38a454123a76cc48869f7486825507c2767eff329e0 |

## 4. 验证结果与截图

全量回归 276 项全部通过（原有 263 项 + 新增 13 项）；最终运行耗时见 regression-final.log。

- 定向测试 13 项通过：二维投影/解释率与 sklearn 直接计算一致、三维 Z 轴、输入不变、缺失/无穷与重复索引、数值分组、类别上限、全常量、无效维度与不足特征/样本。
- 21,001 行样例按全量拟合，投影快照 21,001 行，绘制最多 20,000 点；不会改变当前数据会话。
- 实际 Tk 生成按钮异步状态、失败恢复、关闭配置后完成、重新打开、PCA 不被预览覆盖与四主题切换通过。
- 二维和三维均保存 PNG/JPG/SVG，并通过真实报告入口验证 Word 内嵌图片与 Markdown 相对图片资源及 PCA 标题。
- Python 语法、编译与行尾空格检查通过；未运行 Git 命令。

截图：草稿/release-1.5.0/screenshots，均为 1440×900：

1. 01_pca_2d_configuration_1440x900.png：四个数值特征勾选、品种分组、二维结果与解释率。
2. 02_pca_3d_configuration_1440x900.png：三维配置、三维散点、Z 轴与解释率。
3. 03_pca_3d_workbench_1440x900.png：关闭配置后的完整工作台三维结果。

配置截图由实际主窗口 HWND 和实际 Tk 配置窗口 HWND 客户区捕获，按真实屏幕坐标组合，未重绘控件或结果文字；相邻 JSON 记录偏移与方法。纯工作台截图直接捕获主窗口。

样例用项目内置公开 Iris CSV，二维解释率分别约 72.77% / 23.03%，累计 95.80%；三维增加约 3.68%，累计 99.48%。测试另用 sklearn 内置 Iris，二维累计 95.81%；两个数据源的数值存在差异，报告与截图按实际使用的内置 CSV 计算，不互换结论。

样例文件在草稿/release-1.5.0：pca_2d/3d.png、.jpg、.svg，pca_2d/3d_report.docx、.md 及同级图片资源目录；可实际打开查看，不在 release 混入过程产物。

冻结 EXE 自检通过：真实配置窗口后台生成二维/三维分类着色 PCA，方差解释率、PNG/JPG/SVG 与 Word/Markdown 插图通过；既有离线预测等流程继续通过。最终正式 EXE 启动通过：标题版本 1.5.0、默认最大化、图标存在，正常关闭退出码 0。

证据：草稿/release-1.5.0/regression-final.log、static-checks.json、ui-evidence.json、build.log、build-result.json、frozen-smoke.json、exe-startup/startup-result.json。

## 5. 未完成项与验证限制

本次 PCA 功能不包含降维器保存、新数据投影或降维坐标表导出，这些不在此次要求范围。PCA 图片支持现有保存与报告；解释率是数据方差保留率，不是监督学习评估指标。

分组超过 30 类会提示减少类别或取消着色。含缺失特征行按完整样本策略略过，未新增填充策略开关。大型数据虽后台运行，计算内存仍随有效行列规模增长；没有声称完成任意规模数据的压力验收。

验证为本机 Windows 的真实 Tk 与隔离 Python 路径/配置下冻结程序，非另一台物理机器或新虚拟机。本次未执行安装/卸载、远端发布或真实远端 MySQL 验收。

## 6. 回滚方式

修改前既有文件保存于 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-1.5.0\source-before，文件清单见 task-plan.json。只按该清单恢复本次改动，保留其他用户文件和未提交内容；新增 pca_dialog、测试、截图工具与本报告单独另存移出，避免整库覆盖。

旧版 1.4.0 四件套完整备份位置：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261213-201846-116492。需要回退时先另存当前 release，再整体恢复备份四件套，避免 EXE、校验文件与清单混用。

## 7. 手动 Git 建议

建议提交说明：发布 1.5.0：新增 PCA 二维三维降维与解释率可视化。

建议标签：1.5.0-PCA降维可视化。

仅供用户手动操作，本次没有执行 Git 命令、提交、推送或远端上传。
