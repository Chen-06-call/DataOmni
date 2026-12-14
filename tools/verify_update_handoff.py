"""真实外部进程接管验收；NSIS 隔离夹具不写注册表/快捷方式。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,os,subprocess,time
import build


def main():
    out=ROOT/'草稿/release-1.8.0/handoff'
    out.mkdir(parents=True,exist_ok=True)
    compiler=build.find_nsis()
    restart=out/'restart-fixture.exe'
    restart_source=out/'restart.nsi'
    restart_source.write_text('Unicode true\nSilentInstall silent\nRequestExecutionLevel user\nOutFile "'+str(restart)+'"\nSection\nFileOpen $0 "$EXEDIR\\restarted.txt" w\nFileWrite $0 "restarted"\nFileClose $0\nSectionEnd\n',encoding='utf-8')
    subprocess.run([str(compiler),'/INPUTCHARSET','UTF8',str(restart_source)],check=True,capture_output=True)
    installer=out/'DataOmni-Setup.exe'
    setup_source=out/'setup.nsi'
    setup_source.write_text('Unicode true\nRequestExecutionLevel user\nOutFile "'+str(installer)+'"\nInstallDir "'+str(out/'installed')+'"\nSection\nSetOutPath "$INSTDIR"\nSetOverwrite on\nFile /oname=DataOmni.exe "'+str(restart)+'"\nFileOpen $0 "$INSTDIR\\installed.txt" w\nFileWrite $0 "installed"\nFileClose $0\nSectionEnd\n',encoding='utf-8')
    subprocess.run([str(compiler),'/INPUTCHARSET','UTF8',str(setup_source)],check=True,capture_output=True)
    child=out/'child.py'
    child.write_text('''from pathlib import Path
import sys,os
sys.path.insert(0,sys.argv[1])
from unittest.mock import patch
import tkinter as tk
from src.ui.main_gui import DataOmniApp
from src.core import updater
out=Path(sys.argv[2])
with patch('src.ui.ui_theme.preference_path',return_value=out/'preferences.json'):
 root=tk.Tk();app=DataOmniApp(root,ui_scale=1);root.update()
 script=updater.create_update_script(out/'DataOmni-Setup.exe',restart_executable=out/'installed/DataOmni.exe',process_ids=[os.getpid()],elevate=False)
 process=updater.launch_update_script(script)
 (out/'helper-pid.txt').write_text(str(process.pid))
 app.close(force=True)
 (out/'closed.txt').write_text('root destroyed')
''',encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(child),str(ROOT),str(out)],cwd=out)
    code=process.wait(timeout=45)
    assert code==0 and (out/'closed.txt').exists(),code
    deadline=time.monotonic()+45
    while not (out/'installed/restarted.txt').exists() or (out/'update.bat').exists():
        if (out/'update-error.txt').exists():raise RuntimeError((out/'update-error.txt').read_text())
        assert time.monotonic()<deadline,'更新助手未完成'
        time.sleep(.1)
    evidence={'status':'passed','child_exit_code':code,'actual_app_root_destroyed':True,
              'external_cmd_spawned':int((out/'helper-pid.txt').read_text()),'wait_install_restart_selfdelete':True,
              'installer':'NSIS isolated test fixture, no registry or shortcuts','production_installer_executed':False}
    (out/'result.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
