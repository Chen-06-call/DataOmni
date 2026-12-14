@echo off
setlocal DisableDelayedExpansion
rem Readable NSIS update template. Production writes equivalent EncodedCommand
rem PowerShell steps so Unicode paths and cmd metacharacters remain literal.
rem Arguments: installer absolute path, installed DataOmni.exe, old process id(s).
set "DATAOMNI_INSTALLER=%~1"
set "DATAOMNI_RESTART=%~2"
set "DATAOMNI_OLD_PIDS=%~3"
if not defined DATAOMNI_INSTALLER exit /b 1
if not defined DATAOMNI_RESTART exit /b 1
if not defined DATAOMNI_OLD_PIDS exit /b 1

rem Wait up to 120 seconds for only this app's child and onefile parent.
rem Do not use taskkill /im: other DataOmni sessions may have unsaved work.
powershell.exe -NoProfile -NonInteractive -Command "$ids=$env:DATAOMNI_OLD_PIDS.Split(',') | ForEach-Object {[int]$_};$limit=(Get-Date).AddSeconds(120);while(Get-Process -Id $ids -ErrorAction SilentlyContinue){if((Get-Date)-gt $limit){exit 2};Start-Sleep -Milliseconds 250};Start-Sleep -Seconds 2"
if errorlevel 1 goto failed

rem NSIS uses /S, and /D must be last. Inno /VERYSILENT does not apply.
rem Production probes write permission and uses -Verb RunAs only when needed.
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';try{$dir=Split-Path -LiteralPath $env:DATAOMNI_RESTART;$p=Start-Process -FilePath $env:DATAOMNI_INSTALLER -ArgumentList ('/S /D='+$dir) -Wait -PassThru -WindowStyle Hidden;exit $p.ExitCode}catch{exit 4}"
if errorlevel 1 goto failed

powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';try{Start-Process -FilePath $env:DATAOMNI_RESTART;exit 0}catch{exit 5}"
if errorlevel 1 goto failed
endlocal
del /f /q "%~f0"
exit /b 0
:failed
>"%~dp0update-error.txt" echo Update failed. Check installation permissions or retry.
exit /b 1
