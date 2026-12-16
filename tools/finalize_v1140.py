"""Verify candidate evidence, promote locally, then record release hashes and limits."""
from pathlib import Path
import hashlib,json,re,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import build


def main():
    dev=ROOT/'草稿/v1.14.0';evidence=ROOT/'docs/evidence/1.14.0'
    log=(dev/'tests-final.log').read_text(encoding='utf-8-sig')
    test=re.search(r'Ran (\d+) tests in ([\d.]+)s\s+OK\s*$',log)
    assert test,'new tests must pass'
    previous=json.loads((dev/'baseline-release.json').read_text(encoding='utf-8'))
    work=max((ROOT/'草稿/build').glob('*/build-result.json'),key=lambda p:p.stat().st_mtime).parent
    frozen_path=work/'isolated-smoke/frozen-smoke.json'
    frozen=json.loads(frozen_path.read_text(encoding='utf-8'))
    assert frozen['status']=='ok' and frozen['version']=='1.14.0' and frozen['frozen']
    screenshots=json.loads((evidence/'screenshots.json').read_text(encoding='utf-8'))
    assert not screenshots['errors']
    from PIL import Image
    for name in screenshots['screenshots']:assert Image.open(evidence/name).size==(1440,900)
    candidate=work/'candidate'
    if candidate.exists():
        build.validate_release(candidate);backup=build.promote(candidate)
        result_file=work/'build-result.json';record=json.loads(result_file.read_text(encoding='utf-8'))
        record.update(output=str(ROOT/'release'),previous_release_backup=str(backup))
        result_file.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    else:
        backup=json.loads((work/'build-result.json').read_text(encoding='utf-8'))['previous_release_backup']
    release=ROOT/'release';build.validate_release(release)
    artifacts=[{'name':p.name,'bytes':p.stat().st_size,'sha256':build.sha256(p)} for p in sorted(release.iterdir())]
    delta={name:(release/name).stat().st_size-previous[name]['bytes'] for name in ('DataOmni.exe','DataOmni-Setup.exe')}
    source={str(p.relative_to(ROOT)):build.sha256(p) for p in list((ROOT/'src').rglob('*.py'))+[ROOT/'build.py']}
    audit={'version':'1.14.0','date':'2026-12-16','tests':{'new_tests':int(test[1]),'seconds':float(test[2]),'result':'ok',
           'historical_456_tests':'NOT RUN: source deleted by user during previous cleanup; no replacement count claimed'},
           'frozen_report':str(frozen_path),'frozen_exit_code':0,'frozen_checks':frozen['checks'],
           'release':artifacts,'baseline':previous,'bytes_change':delta,'previous_release_backup':str(backup),
           'screenshots':screenshots,'source_sha256':source,
           'limitations':['Original 456-test source unavailable','No new clean Windows VM; frozen environment isolated PATH/APPDATA on this machine',
                          'K-Means silhouette sampled at most 2000 observations','Composition embeds raster tiles in SVG; individual charts remain vector',
                          'Histogram/box use raw observations; bar/line aggregate; histograms require facet mode']}
    (evidence/'delivery-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    (evidence/'frozen-smoke.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=2),encoding='utf-8')
    (evidence/'tests-summary.txt').write_text(f'New tests: {test[1]} passed in {test[2]} seconds.\nFrozen EXE: status=ok, exit=0.\nHistorical 456 tests: unavailable after user deletion; NOT rerun.\n',encoding='utf-8')
    exe=next(a for a in artifacts if a['name']=='DataOmni.exe')
    artifact_table='\n'.join(f"| {a['name']} | {a['bytes']:,} |" for a in artifacts)
    report=f'''# DataOmni 1.14.0 本地交付报告

2026-12-16。版本 1.13.1 → 1.14.0，未新增依赖；本地发布完成，未操作 Git 或上传远端。

## 功能

1. 多特征分组箱线图：勾选 2–16 个数值列和一个分类列，内部字段重映射后 melt 为长表，按特征并排展示类别箱线，保留中位数、异常点、统一类别色与图例，标签倾斜 45°。
2. 多特征分类直方分面：自动 / 2×2 / 1×N 网格，透明度、bins、共享 X/Y 可选。每个特征的类别使用相同 bins 边界，所有面板保持同一分类配色与一份图例；特征间可用不同范围。
3. K-Means 双 Y 轴评估：一次 k 扫描同时计算惯性与轮廓系数。保留原聚类结果和单独肘部图，新增单独轮廓图与双轴合并图；实线圆点和虚线方块区分，轴颜色对应指标，合并图例。可在可视化中独立扫描最大 k，也可将已训练的模型图复制到多视图缓存。
4. 共享分类 X、多 Y 统计：多指标分面或同图，支持柱状、折线、箱线、直方；柱状/折线按均值、求和、中位数、计数、最大、最小聚合；箱线/直方使用原始观测。同图支持柱状、折线、箱线，直方使用分面。量纲相差较大时提示分面或现有组合图双轴。

新图接入原字段复选框、类型置灰、颜色自定义、样式、后台进度与取消、批量多视图、缓存切换、拼图、图片导出、复制和 Word/Markdown 报告。模型图缓存使用 Figure 副本，切换不重新计算；原模型图不被清空。数据变更清理旧缓存。主题/布局切换保留配置和 Figure，双轴标签/刻度保持各自指标色。网页看板复用所选特征追加 Plotly 分类直方分面。

统计口径：每个特征独立排除非有限/缺失值；分类缺失不绘制。计数为各数值指标的非缺失个数，求和的全缺失组保持未定义。K-Means 特征中位数填补后标准化，k 上限受有效样本及不同数据点限制；k=1 轮廓系数无定义，轮廓评估固定种子抽样最多 2000 行，不自动断言最佳 k。网页分面最多显示 20000 个观测值。

## 修改文件

- `src/core/multifeature_charts.py`：新统计图与双轴绘图。
- `src/core/chart_generator.py`：四类入口、扩展参数与原接口兼容分发。
- `src/core/model_trainer.py`：共用 k 扫描、评估表与新增配套图。
- `src/core/multi_views.py`、`interactive_dashboard.py`：批量取消、网页分面集成。
- `src/ui/main_gui.py`、`chart_fields.py`、`model_gui.py`、`engineering_tools.py`：参数、类型校验、异步呈现、模型图缓存及会话配置。
- `src/release_check.py`、`build.py`：显式离线冻结自检与构建校验。
- `tests/test_v1140.py`：本轮新增测试；`tools/capture_v1140.py` 与 `finalize_v1140.py`：可重复截图和交付审计。
- `src/version.py`、README、CHANGELOG、发布清单：版本同步。

## 验证与限制

| 检查 | 结果 |
| --- | --- |
| 新增测试 | **{test[1]}/{test[1]} 通过**，{test[2]} 秒 |
| 统计校验 | melt 观测数、直方总频数、共同 bins、缺失口径、六种聚合与 Pandas 结果对比通过 |
| 类型/输入 | 数值/分类不适配、缺列、无有效值、类数限制、bins/alpha/网格错误提示通过 |
| 模型 | k 范围、惯性递减、轮廓系数、固定种子一致、保留旧图和双轴符号通过 |
| UI | 异步生成、取消保留旧图、三布局×六主题、未提交配置、多视图 Figure 身份、数据变更失效、模型副本缓存通过 |
| 导出/报告 | 新图 PNG/JPG/SVG、Word/Markdown 嵌图、多视图拼图、网页分面均通过 |
| 源码兼容自检 | 旧图表全部分支、组合图、五种算法、模型保存/加载/预测、CSV/Excel、真实 SQLite、报告与离线资源通过 |
| 冻结 EXE | **status=ok，退出码 0**；隔离 APPDATA，PATH 仅 System32，移除 Python 环境变量后执行同一离线自检 |
| 窗口与状态 | 冻结自检覆盖默认最大化、3×6 状态、缓存不重建、任务取消、>1000 行分页、Ctrl+F、OLE 注册与数据库弹窗 |

**原有 456 项回归没有重跑。** 此前用户明确要求删除测试代码，并随后删除了回收站，原测试源码已不可用；本轮的 {test[1]} 项新增测试与上述兼容自检不是原 456 项的替代计数，不宣称全部旧回归通过。发布前已按当前可运行源码验证，完整历史测试覆盖仍存在缺口。

冻结验证在本机隔离运行环境完成，未另建无开发环境 Windows 虚拟机；本轮未重新完成四档系统 DPI、跨显示器、真实 MySQL 服务、实际自覆盖安装/卸载验证。三布局六主题的同实例切换已自动验证，未逐项重拍全部旧页面。组合叠加保持原七种二维图层；新的分面 Figure 作为独立多视图参与拼图。拼图 SVG 内嵌栅格瓦片，独立新图可导出矢量 SVG。

证据：

- [新增测试日志](../草稿/v1.14.0/tests-final.log)
- [源码兼容自检](../草稿/v1.14.0/source-smoke/frozen-smoke.json)
- [冻结 EXE 自检](evidence/1.14.0/frozen-smoke.json)
- [构建日志](../草稿/v1.14.0/build-final.log)
- [截图清单](evidence/1.14.0/screenshots.json)
- [交付审计](evidence/1.14.0/delivery-audit.json)

## 截图

![四种图表总览](evidence/1.14.0/overview.png)
![多特征箱线图](evidence/1.14.0/01_grouped_box_1440x900.png)
![分类直方分面](evidence/1.14.0/02_facet_hist_1440x900.png)
![K-Means 双轴评估](evidence/1.14.0/03_kmeans_dual_1440x900.png)
![多 Y 指标](evidence/1.14.0/04_multi_y_1440x900.png)
![多视图拼图](evidence/1.14.0/06_grid_1440x900.png)

同目录提供四图的独立 PNG/JPG/SVG 示例，全部工作台截图为真实 Tk 回调，使用离线公开 Iris 数据和隔离偏好配置，1440×900。

## 发布文件

release 已核验仅四文件，update.json 为 1.14.0，下载路径指向 v1.14.0，日期 2026-12-16。

| 文件 | 字节数 |
| --- | ---: |
{artifact_table}

EXE：{previous['DataOmni.exe']['bytes']:,} → {exe['bytes']:,} 字节，变化 **{delta['DataOmni.exe']:+,} 字节（{delta['DataOmni.exe']/previous['DataOmni.exe']['bytes']*100:+.3f}%）**。

安装包变化 **{delta['DataOmni-Setup.exe']:+,} 字节**。相对上一版体积变化同时受到用户此前删除开发测试、现改用精简显式冻结自检的影响，不能全部归因于绘图功能。

DataOmni.exe SHA-256：

```text
{exe['sha256']}
```

## 回退与版本操作

旧 v1.13.1 四件套保存在 `{Path(backup).relative_to(ROOT).as_posix()}`，可手动恢复。源码修改可按本报告文件清单和用户本地版本管理回退；此前用户删除的测试套件/回收站没有恢复。

建议用户手动提交：`新增多特征分组分面与聚类双轴评估并完成导出缓存验证`；建议标签：`v1.14.0`。本任务没有执行任何 Git 命令或远端发布。
'''
    (ROOT/'docs/RELEASE_DELIVERY_1.14.0.md').write_text(report,encoding='utf-8')
    print(json.dumps({'tests':int(test[1]),'frozen':'ok','release':artifacts,'bytes_change':delta,'backup':str(backup)},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
