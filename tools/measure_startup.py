"""Measure launch-to-visible-window on the same host, without altering user settings."""
from pathlib import Path
import sys,os,time,json,subprocess,ctypes,tempfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_windows_release import own_windows
from ctypes import wintypes

def measure(exe,folder,runs=3):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);samples=[]
    for i in range(runs):
        work=folder/str(i);pref=work/'appdata/DataOmni/preferences.json';pref.parent.mkdir(parents=True,exist_ok=True)
        pref.write_text(json.dumps(dict(theme='ibm_light',auto_check_updates=False,notify_updates=False,auto_restore=False)),encoding='utf-8')
        env=dict(os.environ,APPDATA=str(work/'appdata'),MPLCONFIGDIR=str(work/'mpl'))
        for key in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV'):env.pop(key,None)
        env['PATH']=str(Path(os.environ['SystemRoot'])/'System32')
        started=time.monotonic();process=subprocess.Popen([str(Path(exe).resolve())],cwd=work,env=env)
        try:
            deadline=started+90;found=None
            while time.monotonic()<deadline and process.poll() is None:
                found=next((w for w in own_windows(process.pid) if '数据分析工作台' in w[2] and ctypes.windll.user32.IsWindowVisible(w[0])),None)
                if found:break
                time.sleep(.05)
            if found is None:raise RuntimeError('未发现主窗口')
            samples.append(round(time.monotonic()-started,3))
            ctypes.windll.user32.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
            time.sleep(.3);ctypes.windll.user32.PostMessageW(found[0],0x10,0,0)
            assert process.wait(timeout=30)==0
        finally:
            if process.poll() is None:process.terminate()
    import statistics
    result=dict(exe=str(exe),seconds=samples,median_seconds=statistics.median(samples),method='launch to first visible main HWND; isolated APPDATA/PATH; same host; extraction/cache effects included')
    (folder/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
    return result

if __name__=='__main__':measure(sys.argv[1],sys.argv[2])
