"""Verify the delivered local release and write the final Chinese evidence report."""
from pathlib import Path
import argparse, hashlib, json, re, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
from tools.audit_bundle import inspect


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--build-dir', type=Path, required=True)
    args = parser.parse_args()
    work = args.build_dir.resolve()
    evidence = ROOT / '草稿/release-1.13.0'
    dev = ROOT / '草稿/v1.13.0'
    release = ROOT / 'release'
    build.validate_release(release)
    baseline = json.loads((dev/'baseline/core-sha256.json').read_text(encoding='utf-8'))
    assert all(build.sha256(ROOT/name) == digest for name,digest in baseline.items())
    fingerprint = json.loads((dev/'source-final.json').read_text(encoding='utf-8'))
    assert all(build.sha256(ROOT/name) == digest for name,digest in fingerprint.items())
    log = (dev/'regression-final-v1130.log').read_text(encoding='utf-8-sig')
    tests = re.search(r'Ran (\d+) tests in ([\d.]+)s\s+OK\s*$',log)
    assert tests, 'Final regression must finish successfully'
    frozen = json.loads((work/'isolated-smoke/frozen-smoke.json').read_text(encoding='utf-8'))
    assert frozen['status'] == 'ok' and frozen['frozen'] and frozen['version'] == '1.13.0'
    assert frozen['native_drag_v1130']['async_loaded_rows'] == 2505
    manual = json.loads((evidence/'manual-exit.json').read_text(encoding='utf-8'))
    built = json.loads((work/'build-result.json').read_text(encoding='utf-8'))
    built_exe = next(a for a in built['artifacts'] if a['name'] == 'DataOmni.exe')
    assert manual['exit_code'] == 0 and Path(manual['exe']).resolve() == work/'candidate/DataOmni.exe'
    assert built_exe['sha256'] == build.sha256(release/'DataOmni.exe')
    desktop = json.loads((evidence/'desktop-acceptance.json').read_text(encoding='utf-8'))
    assert desktop['imported_rows'] == 2400 and desktop['preserved_after_layout_theme']
    dpi = json.loads((evidence/'dpi/dpi-validation.json').read_text(encoding='utf-8'))
    assert len(dpi['checks']) == 12 and not dpi['errors']
    shots = json.loads((evidence/'screenshots.json').read_text(encoding='utf-8'))
    assert not shots['errors']
    from PIL import Image
    for name in shots['screenshots']:
        assert Image.open(evidence/name).size == (1440,900), name
    bundle = inspect(work)
    assert all(bundle['required'].values()) and not any(bundle['unused'].values())
    assert not bundle['python2_model_files']
    artifacts = [{'name':p.name,'bytes':p.stat().st_size,'sha256':build.sha256(p)} for p in sorted(release.iterdir())]
    before = {name:(dev/'baseline/release'/name).stat().st_size for name in ('DataOmni.exe','DataOmni-Setup.exe')}
    delta = {name:(release/name).stat().st_size-size for name,size in before.items()}
    result = {'version':'1.13.0','scope':'UI only; no src/core changes',
              'core_modules_unchanged':len(baseline),'regression':{'tests':int(tests[1]),'seconds':float(tests[2]),'status':'ok'},
              'frozen_report':str(work/'isolated-smoke/frozen-smoke.json'),'frozen_status':frozen['status'],
              'manual_exit':manual,'desktop_acceptance':desktop,'dpi':dpi,'screenshots':shots,'bundle':bundle,
              'artifacts':artifacts,'baseline_bytes':before,'byte_changes':delta,
              'limits':['UI scale tests use application/Tk scaling, not Windows display setting changes',
                        'Frozen app ran with isolated PATH/APPDATA on this computer, not a new Windows VM',
                        'Native drop tested through real CF_HDROP callbacks; no physical Explorer drag test',
                        'No live MySQL server, public update service, or actual self-replacement installer execution']}
    (evidence/'delivery-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    def relative(path):return Path(path).relative_to(ROOT).as_posix()
    table='\n'.join(f"| {a['name']} | {a['bytes']:,} |" for a in artifacts)
    exe=next(a for a in artifacts if a['name']=='DataOmni.exe')
    setup=next(a for a in artifacts if a['name']=='DataOmni-Setup.exe')
    report=f'''# DataOmni 1.13.0 本地交付记录

交付日期：2026-12-15。版本由 1.12.1 更新为 1.13.0；未执行 Git、上传或远端发布。

## 实现与边界

新 UI 外壳采用三种独立布局：A 顶部分析功能区、B 左侧模块导航、C 项目/对象目录。中央显示表格与结果，右侧为可收起参数窗格，底部为工作页、独立表格分页和可展开任务中心。统一九类入口；PCA、词云、组合图、多视图/拼图与 HTML 看板保留专项入口。原功能迁移详见 [入口清单](UI_ENTRY_MATRIX_1.13.0.md)。

六主题按指定色值实现，默认 A + 纸白青绿，深色配套为石墨青玉。主题与布局可独立预览、取消回滚、保存和恢复默认。扁平圆角皮肤、本地线性图标、表头/弱斑马纹、数值右对齐、32/24 逻辑像素行高、加粗选中行与活动箭头统一应用。文件选择器保持系统原生外观。

布局只移动既有控件；数据、筛选、分页、搜索、列宽、对齐、未提交字段配置、模型及 Figure 缓存保持。每页最多 1000 行，可翻页浏览完整数据。任务中心显示真实阶段；未知进度使用不定进度。取消立即阻止结果提交；底层不可中断时明确显示取消中，释放后显示已取消。禁用控件提供原因，错误窗口可复制详情。

本次主要修改 `src/ui/` 的外壳、主题、设置、字段选择、模型/高级算法参数布局、工具提示和后台任务呈现，以及版本、文档、测试与构建超时。**{len(baseline)} 个 src/core 模块哈希与基准一致**，没有业务接口、算法、数据库或数据格式改动。无新依赖，沿用重型库按需加载和打包资源裁剪。

## 验证证据

| 项目 | 结果 |
| --- | --- |
| 接手基准 | v1.12.1：425/425，380.559 秒；原 EXE 冻结自检 status=ok |
| 最终回归 | **{tests[1]}/{tests[1]} 通过**，{tests[2]} 秒；含既有功能与新增主题/UI 绑定、状态、取消和 DPI 测试 |
| 核心边界 | {len(baseline)} 个模块 SHA-256 完全一致 |
| 布局 × 主题 | 18 个组合真实 Tk 截图，1440×900；数据/模型/配置状态保持测试通过 |
| DPI | 100%/125%/150%/200%：12 个最小窗口建模边界 + 4 个最大化数据页检查通过 |
| 交互 | Ctrl+F、表头排序/拖宽、右键/复制/选中导出、列显隐、分页 >1000、过滤与清空均通过 |
| 多视图 | 切换保留 Figure 身份，旧 Canvas 销毁/回收，不重新调用生成函数 |
| 任务取消 | 结果不提交、数据不变、取消中→已取消，以及批量失败保留旧缓存均通过 |
| 冻结自检 | status=ok，含离线字体/图表/Plotly/SnowNLP、模型预测、报告、恢复、原生接口、取消与 3×6 状态保持 |
| 冻结拖放 | 原生 CF_HDROP 数据对象进入/悬停/Drop 回调，后台读取 2505 行通过 |
| 桌面验收 | 最终 EXE 使用隔离 APPDATA、仅 System32 PATH 启动；图标、原生选择器、主题/布局保留 2400 行数据、关闭退出码 **0**；默认最大化另由冻结断言通过 |

证据：

- [最终回归日志](../草稿/v1.13.0/regression-final-v1130.log)
- [核心哈希基准](../草稿/v1.13.0/baseline/core-sha256.json)
- [构建日志](../草稿/v1.13.0/build-release-v1130.log)
- [最终冻结自检](../{relative(work/'isolated-smoke/frozen-smoke.json')})
- [桌面验收与关闭](../草稿/release-1.13.0/manual-exit.json)
- [桌面操作记录](../草稿/release-1.13.0/desktop-acceptance.json)
- [DPI 结果](../草稿/release-1.13.0/dpi/dpi-validation.json)
- [截图清单](../草稿/release-1.13.0/screenshots.json)
- [交付审计](../草稿/release-1.13.0/delivery-audit.json)

## 实际界面

![A 分析功能区](../草稿/release-1.13.0/layout_A_1440x900.png)
![B 专注工作台](../草稿/release-1.13.0/layout_B_1440x900.png)
![C 分析项目台](../草稿/release-1.13.0/layout_C_1440x900.png)
![六主题总览](../草稿/release-1.13.0/six_themes_overview.png)

清洗、透视及热力图、多视图及拼图、建模、报告配置、设置、帮助和任务取消截图均在截图清单中。

## 发布四件套与体积

`release/` 仅包含下列 4 个文件，update.json 为 1.13.0，沿用原清单接口与下载路径规则。

| 文件 | 字节数 |
| --- | ---: |
{table}

相比基准 v1.12.1，EXE 从 {before['DataOmni.exe']:,} 变为 {exe['bytes']:,} 字节，变化 **{delta['DataOmni.exe']:+,} 字节（{delta['DataOmni.exe']/before['DataOmni.exe']*100:+.3f}%）**；安装包从 {before['DataOmni-Setup.exe']:,} 变为 {setup['bytes']:,} 字节，变化 **{delta['DataOmni-Setup.exe']:+,} 字节**。

DataOmni.exe SHA-256：

```text
{exe['sha256']}
```

## 验证范围与回退

DPI 使用应用 ui_scale 与 Tk scaling 入口模拟，并截图检查，没有修改 Windows 系统缩放或跨显示器测试。冻结验收在本机隔离 Python 环境变量、PATH 与用户配置后运行，不能等同全新 Windows 虚拟机。原生文件选择器已实际打开；由于桌面工具无法可靠定位嵌套原生弹窗，文件列表的双击选择由用户协助完成，随后已观察到导入成功。主题/布局切换、保存及正常关闭由桌面工具完成。原生拖放通过真实 COM 回调验证，未另做资源管理器鼠标跨窗口拖动。未连接真实 MySQL 服务，未访问公共更新服务，也未执行实际覆盖自身安装；这些原核心逻辑未改动。安装包已构建，未重复系统安装/卸载测试。

回退产物保存在 `草稿/v1.13.0/baseline/release/`，可恢复其四件套。接手 UI 快照 `草稿/v1.13.0/baseline/ui-at-resume.zip` 包含当时已有的半成品改动，**不是**完整 v1.12.1 原始源码。此次没有清理用户 probe 脚本或其他草稿。发布替换流程同时将旧 release 可恢复地移入草稿回收站。

建议由用户手动提交：`重构三布局六主题分析工作台并完成兼容验收`；建议标签：`v1.13.0`。本任务未执行任何 Git 操作。
'''
    (ROOT/'docs/RELEASE_DELIVERY_1.13.0.md').write_text(report,encoding='utf-8')
    print(json.dumps({'tests':tests[1],'exe':exe,'byte_changes':delta,'report':'docs/RELEASE_DELIVERY_1.13.0.md'},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
