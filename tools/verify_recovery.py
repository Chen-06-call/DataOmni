"""Abruptly exit our test process without cleanup, then restore in a new process."""
from pathlib import Path
import sys,os,json,time,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def child(mode,out):
    import tkinter as tk
    import pandas as pd
    from src.ui.main_gui import DataOmniApp
    from PIL import ImageGrab
    root=tk.Tk();app=DataOmniApp(root,ui_scale=1,persistent=True);root.state('normal');root.geometry('1440x900+20+20')
    root.report_callback_exception=lambda kind,exc,tb:((out/'error.txt').write_text(repr(exc),encoding='utf-8'),root.quit())
    if mode=='prepare':
        data=pd.DataFrame({'age':[20.,None,40.],'group':['甲','乙','甲']})
        app._loaded(data,'force-close.csv');app.session.rename_headers({'age':'年龄'})
        app.chart_title_var.set('误关前的图表配置');app.refresh();app.checkpoint()
        def ready():
            if app.workspace.recovery_path.exists():
                (out/'ready').write_text('ready',encoding='utf-8');root.after(100,lambda:os._exit(23))
            else:root.after(50,ready)
        root.after(100,ready)
    else:
        def restore():
            if not hasattr(app,'recovery_window'):root.after(50,restore);return
            root.update();ImageGrab.grab(window=root.winfo_id()).save(out/'actual_relaunch_prompt_1440x900.png')
            app.recovery_restore_button.invoke();root.after(100,check)
        def check():
            if app.busy:root.after(100,check);return
            assert '年龄' in app.session.current and len(app.session.current)==3
            assert app.session.column_origins['年龄']=='age'
            assert app.chart_title_var.get()=='误关前的图表配置'
            assert app.session.pipeline_steps and app.session.previous is not None
            result=dict(abrupt_exit_without_cleanup=True,exit_code_before=23,new_process_restore=True,rows=3,original_header='age',current_header='年龄',logs_preserved=True,undo_preserved=True,config_preserved=True)
            (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');app.close(force=True)
        root.after(100,restore)
    root.mainloop()

def main():
    out=ROOT/'草稿/release-1.11.0/actual-recovery';out.mkdir(parents=True,exist_ok=True)
    (out/'ready').unlink(missing_ok=True)
    env=dict(os.environ,APPDATA=str(out/'appdata'))
    pref=out/'appdata/DataOmni/preferences.json';pref.parent.mkdir(parents=True,exist_ok=True)
    pref.write_text(json.dumps(dict(theme='ibm_light',auto_check_updates=False,notify_updates=False,auto_restore=True)),encoding='utf-8')
    executable=sys.executable
    (out/'appdata/DataOmni/session.recovery').unlink(missing_ok=True)
    process=subprocess.Popen([executable,'-X','utf8',__file__,'prepare',str(out)],cwd=ROOT,env=env)
    try:
        deadline=time.monotonic()+30
        while not (out/'ready').exists():
            if process.poll() is not None:raise RuntimeError('准备恢复会话时进程提前退出')
            assert time.monotonic()<deadline;time.sleep(.05)
        assert process.wait(timeout=10)==23
    finally:
        if process.poll() is None:process.terminate()
    subprocess.run([executable,'-X','utf8',__file__,'restore',str(out)],cwd=ROOT,env=env,check=True,timeout=40)
    print((out/'result.json').read_text(encoding='utf-8'))

if __name__=='__main__':
    if len(sys.argv)==3:child(sys.argv[1],Path(sys.argv[2]))
    else:main()
