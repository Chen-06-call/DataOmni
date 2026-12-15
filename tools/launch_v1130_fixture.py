"""Launch only the chosen local release EXE with an isolated user profile for manual acceptance."""
from pathlib import Path
import argparse,json,os,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.version import __version__


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--exe',type=Path,default=ROOT/'release/DataOmni.exe');args=parser.parse_args()
    exe=args.exe.resolve()
    if not exe.is_file() or ROOT not in exe.parents:raise ValueError('Use an existing local project EXE')
    out=ROOT/'草稿/release-1.13.0';profile=out/'manual-user';user=profile/'appdata/DataOmni';user.mkdir(parents=True,exist_ok=True)
    (user/'preferences.json').write_text(json.dumps({'theme':'ibm_light','layout':'A','auto_check_updates':False,'notify_updates':False,'auto_restore':False}),encoding='utf-8')
    from src.ui.file_dialogs import FileDialogHistory
    FileDialogHistory(user/'file_dialogs.json').remember('askopenfilename',str(out/'工作台演示.csv'))
    env=dict(os.environ,APPDATA=str(user.parent),MPLCONFIGDIR=str(profile/'mpl'))
    for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV'):env.pop(key,None)
    env['PATH']=str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32')
    started=time.monotonic();process=subprocess.Popen([str(exe)],cwd=profile,env=env)
    evidence={'pid':process.pid,'exe':str(exe),'version':__version__,'method':'isolated APPDATA, system-only PATH, no Python env; actual frozen GUI'}
    (out/'manual-launch.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False),flush=True)
    evidence['exit_code']=process.wait();evidence['observed_runtime_seconds']=round(time.monotonic()-started,3)
    (out/'manual-exit.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False),flush=True)
    raise SystemExit(evidence['exit_code'])

if __name__=='__main__':main()
