# DataOmni 1.9.0 交付记录

## 功能

- 数据清洗页：连续值分箱、分类特征交叉；生成列进入 `DataSession`，支持撤销与日志。
- 高级算法页：Apriori 关联规则、孤立森林异常检测（含异常散点图）、Welch t 检验和 Pearson 卡方检验。
- 算法计算均通过现有后台任务机制执行，Tk 主线程只负责控件刷新。

## 验证

- `python -m unittest discover -s tests -p "test_*.py"`：335 项通过。
- 冻结自检：`build.py --verify-only` 通过，包含 Tk/主题、图表、模型、报告和高级算法依赖检查。
- 发布目录严格为四件套：`DataOmni.exe`、`DataOmni.exe.sha256`、`DataOmni-Setup.exe`、`update.json`。

## 校验

`DataOmni.exe` SHA-256：`8969598b01015b0450994b20571fbc32b9a483deee53dc8788fe616911037df2`

本地构建和验证不代表已将 GitHub Release 发布到远端。
