"""Launch the release EXE with isolated preferences and click-selectable CSV/Excel fixtures."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    import pandas as pd
    import build
    from src.ui.file_dialogs import FileDialogHistory
    out=ROOT/'草稿/release-1.12.1'
    files=out/'选择器示例';files.mkdir(parents=True,exist_ok=True)
    nested=files/'历史目录验证';nested.mkdir(exist_ok=True)
    pd.DataFrame({'customer_id':[f'C{i:03}' for i in range(1,26)],'交易金额':range(100,125),
                  '交易日期':['2026-12-15']*25}).to_csv(files/'01_客户交易.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame({'customer_id':[f'D{i:03}' for i in range(1,16)],'交易金额':range(200,215),
                  '交易日期':['2026-12-14']*15}).to_csv(files/'02_其他客户.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame({'customer_id':['E001','E002'],'交易金额':[300,400],'交易日期':['2026-12-13']*2}).to_excel(files/'03_客户交易.xlsx',index=False)
    pd.DataFrame({'字段':['历史目录已记住'],'数量':[1]}).to_csv(nested/'04_重新打开.csv',index=False,encoding='utf-8-sig')
    (files/'05_文本转换.txt').write_text('姓名,金额\n甲,100\n乙,200\n',encoding='utf-8')
    user=out/'manual-user/appdata/DataOmni';user.mkdir(parents=True,exist_ok=True)
    (user/'preferences.json').write_text(json.dumps(dict(theme='ibm_light',auto_check_updates=False,
                                                       notify_updates=False,auto_restore=False)),encoding='utf-8')
    history=FileDialogHistory(user/'file_dialogs.json')
    if not history.recent:history.remember('askdirectory',str(files))
    exe=ROOT/'release/DataOmni.exe';build.validate_release(ROOT/'release')
    assert exe.is_file()
    env=dict(os.environ,APPDATA=str(user.parent),MPLCONFIGDIR=str(out/'manual-user/mpl'))
    for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV'):env.pop(key,None)
    env['PATH']=str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32')
    process=subprocess.Popen([str(exe)],cwd=out,env=env)
    evidence=dict(pid=process.pid,exe=str(exe),version=build.__version__,fixtures=str(files),
                  user_directory=str(user),method='actual frozen EXE, isolated APPDATA/PATH, no product UI overrides')
    (out/'manual-launch.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False,indent=2))
    if '--wait' in sys.argv:
        started=time.monotonic()
        evidence['exit_code']=process.wait()
        evidence['observed_runtime_seconds']=round(time.monotonic()-started,3)
        (out/'manual-exit.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(evidence,ensure_ascii=False,indent=2))
        raise SystemExit(evidence['exit_code'])


if __name__=='__main__':main()
