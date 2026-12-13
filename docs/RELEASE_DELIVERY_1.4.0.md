# DataOmni 1.4.0 模型离线预测交付记录

项目：D:\Class\PythonDataAnalysisAndVisualization\DataOmni。日期：2026-12-13（Asia/Hong_Kong）。版本：1.3.0 → 1.4.0。

## 1. 修改文件与范围

| 文件（项目根目录下） | 改动 |
|---|---|
| src/core/model_trainer.py | ModelResult 增补原始分类标签；新增 save_model、load_model、predict_new_data，保存已拟合管线、特征顺序和类型元数据 |
| src/ui/model_gui.py | 标题工具行新增保存模型、加载模型并预测；后台任务、状态禁用、成功询问与异常提示 |
| requirements.txt、build.py | 声明 joblib 与显式 hidden-import；复用已安装 joblib 1.6.0，无联网安装 |
| src/version.py | 唯一版本来源设为 1.4.0，沿用构建清单、窗口标题、设置页与 PE 版本机制 |
| tests/test_v140.py、tests/frozen_smoke.py | 新增 17 项回归与冻结程序离线预测闭环验证 |
| tools/capture_v140.py、tools/capture_native_dialog.py | 实际按钮驱动截图及实际原生错误对话框捕获 |
| docs/README.md、CHANGELOG.md、MERGED-DESIGN.md、DELIVERY.md | 用法、版本、协议与交付入口 |

不改变现有训练算法、数据划分、指标计算、清洗、数据会话、表格预览及导出接口。没有重写 main_gui.py；入口通过原 ModelPanel 接入现有智能建模页。

正式成品位于 release。测试样例、模型文件、截图、日志与过程证据统一放在草稿/release-1.4.0，不混入 release。

## 2. 功能、版本与口径

监督学习单模型（线性回归、随机森林回归、逻辑回归、随机森林分类）完成后可保存 .pkl。文件包含已拟合的缺失填充、标准化、类别独热编码和模型整体 Pipeline，同时保存有序特征名、数值字段清单和原始分类标签。不保存训练样本、测试集预测表或 GUI 图表。

保存采用同目录临时文件与原子替换，写入失败保留旧模型。加载检查 DataOmni 协议、拟合结构、特征顺序、数值字段和分类映射。无效文件统一提示“模型文件无法解析，请确保是由 DataOmni 导出的有效模型”。聚类、多模型对比不开放保存入口。

无需先加载训练集即可点击“加载模型并预测”，选择可信的模型和新 CSV/Excel；后台执行读取、校验和预测。新表按保存的特征顺序取列，额外列保留，目标列非必需，数值字符串允许转换。数值列出现不可转换值时明确指出字段，缺失列逐一列名提示；空表、重复列名、已有 Prediction 列阻止覆盖。缺失值沿用原拟合填充器，未知类别沿用原编码器规则；分类结果解码为原始标签。

预测返回原数据副本并追加 Prediction，行序和重复索引不变。成功询问是否载入工作台，确认才复用 _loaded；新数据替换当前数据和旧分析结果，后续查看、保存数据和报告使用原入口。取消不改变原工作台数据、图表与模型对象。大数据载入继续使用后台缺失概览，表格仍最多渲染 1000 行。

版本真源 src/version.py 为 1.4.0，CHANGELOG、README、窗口/设置与构建 PE 同步。release/update.json 由现有 build.py 自动生成，下载地址指向 v1.4.0，日期 2026-12-13。历史版本文档保持历史事实；本次为本地发布，不代表远端已上传。

## 3. 构建产物

构建命令：`.venv\Scripts\python.exe -X utf8 -B build.py --publish`，继续使用 PyInstaller onefile/noconsole、DataOmni.ico 和 NSIS。先验证候选 EXE，再生成安装包、校验并备份替换旧 release。

最终 release 仅包含以下四个文件，无子目录。EXE 与安装包的 Windows 文件版本均为 1.4.0。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| DataOmni-Setup.exe | 351,204,670 | f99393c3d9609d55ac9fc54d1a7dab82f43667f8dd81a9d697397b226ecbc623 |
| DataOmni.exe | 357,271,942 | ed679645aa12392be6b897d444423657f268552bbbb1874e90daf61f82a360a3 |
| DataOmni.exe.sha256 | 80 | b56e3bee95b5e330559ebcd0f31d96bca6654c4def4988048a96098c537ad690 |
| update.json | 359 | 607baf60c31a32804cfd90a0ce6ae771d30669ccd10ee8c48bdbc40a8f41df20 |

## 4. 验证与截图

- 全量回归：263 项全部通过（已有 246 项 + 新增 17 项），耗时 165.376 秒。首轮发现按钮新增一行挤压最小窗口与高 DPI 特征列表；已改为复用标题行，完整重跑通过，原断言不降低。
- 四种监督算法模型保存/加载后与原 Pipeline 预测逐项一致；回归值、原始文本/数值分类标签、特征重排、额外列、重复索引、未知类别、缺失填充和数值字符串通过。
- 缺失字段列名、错误类型、空表、重复列、Prediction 冲突、坏文件、协议元数据损坏、保存失败保留旧文件均通过。
- 实际 Tk 按钮后台保存/加载通过；Loading、忙碌禁用、未导入时加载、取消文件选择/信任/载入、错误后恢复及保持会话通过。
- 6006 行新数据预测后数据完整，切换“全部”预览仍最多渲染 1000 行；原有 60000 行导入/搜索、主题、模型、报告、清洗、数据库等回归继续通过。
- 模拟 100%/125%/150% DPI 的最小窗口新增按钮边界通过；既有最小尺寸全部建模控件检查通过，四主题切换通过。
- 单独 Python 进程在无训练界面的情况下加载保存模型，对新 Excel 产生 12 行 Prediction，导出 independent_process_predictions.csv。
- Python 编译、语法、行尾空格检查通过；没有执行 Git 命令。

三张截图为 1440×900 的实际 Tk 窗口，位于草稿/release-1.4.0/screenshots：

1. 01_trained_save_model_1440x900.png：Iris 单模型训练后的保存入口、评估和图表。
2. 02_new_data_prediction_1440x900.png：无目标列的新 Excel 预测后，预览包含 Prediction。
3. 03_missing_features_error_1440x900.png：故意删除“萼片长度”后，原生错误框明确指出缺失特征；工作台结果保持不变。

样例使用内置公开 Iris 的前 12 行另存无标签 Excel，只验证文件预测流程，不作为独立数据集泛化准确率结论。模型样例为 iris_model.pkl，新输入为 iris_new_data.xlsx，结果表为 prediction_results.xlsx。

受当前桌面捕获环境限制，错误截图由实际工作台 HWND 与实际原生消息框 HWND 分别捕获、按实际屏幕坐标组合；原生消息框移动到工作台内部以完整显示，未重绘文字。相邻 JSON 记录实际坐标和方法。

冻结 EXE 自检通过（frozen=true、status=ok、version=1.4.0）：四种算法各完成 9 行离线预测，真实面板按钮从新 XLSX 预测并载入 8 行，缺失特征和损坏文件错误处理通过。最终正式 EXE 独立启动通过：默认最大化、图标存在、标题版本 1.4.0，正常关闭退出码 0。

证据：草稿/release-1.4.0/build.log、build-result.json、frozen-smoke.json、regression-final.log、static-checks.json、offline-layout.json、ui-evidence.json、exe-startup/startup-result.json。

## 5. 未完成项与限制

joblib/pickle 反序列化可执行代码，加载前有可信来源提示；结构校验不构成安全沙箱。仅加载自己导出或来源可信的模型。跨 scikit-learn 版本的持久化兼容性不保证，建议使用同版本环境。

未确认载入的预测只在本次询问期间保留，取消后不更改工作台；需要查看/导出时应确认载入。大数据批量预测整体在后台处理，不提供逐块流式预测。保存模型入口仅支持本次要求的监督学习单模型。

验证是在本机 Windows、隔离 Python 路径/临时配置下执行，并非另一台物理机器或全新虚拟机；本次没有实际安装/卸载安装包或真实远端 MySQL 验收，也没有远端上传。

## 6. 回滚

修改前文件已逐项复制到 D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\release-1.4.0\source-before；完整清单在 task-plan.json 的 source_before。只按该清单恢复本次修改，避免覆盖用户其他文件及之后新增改动；本次新增测试、截图脚本与交付报告可单独另存移出，不整库覆盖。

旧版 1.3.0 四件套完整备份位置：D:\Class\PythonDataAnalysisAndVisualization\DataOmni\草稿\回收站\release-20261213-183947-429251。需要回退时先另存当前 release，再整体恢复备份四件套，避免 EXE、校验文件与清单混用。

## 7. 手动 Git 建议

建议提交说明：发布 1.4.0：完成模型保存加载与离线批量预测闭环。

建议标签：1.4.0-模型离线预测。

以上仅供用户手动操作，本次未执行 Git 命令、提交、推送或远端发布。
