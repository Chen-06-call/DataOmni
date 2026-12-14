; 当前用户安装，无需管理员权限；卸载不删除用户数据或主题配置。
Unicode true
!include "MUI2.nsh"
!define MUI_ICON "assets\DataOmni.ico"
!define MUI_UNICON "assets\DataOmni.ico"
Name "智数全析 DataOmni ${APP_VERSION}"
OutFile "${OUTPUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\DataOmni"
InstallDirRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=1033 "ProductName" "DataOmni Setup"
VIAddVersionKey /LANG=1033 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1033 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=1033 "FileDescription" "DataOmni Installer"
VIAddVersionKey /LANG=1033 "LegalCopyright" "DataOmni contributors"

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"

Section "DataOmni"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  SetOverwrite on
  ClearErrors
  File "${EXE_FILE}"
  IfErrors 0 +3
    SetErrorLevel 1
    Quit
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\DataOmni"
  CreateShortcut "$SMPROGRAMS\DataOmni\DataOmni.lnk" "$INSTDIR\DataOmni.exe"
  CreateShortcut "$SMPROGRAMS\DataOmni\卸载.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\DataOmni.lnk" "$INSTDIR\DataOmni.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "DisplayName" "DataOmni"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$INSTDIR\DataOmni.exe"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$DESKTOP\DataOmni.lnk"
  Delete "$SMPROGRAMS\DataOmni\DataOmni.lnk"
  Delete "$SMPROGRAMS\DataOmni\卸载.lnk"
  RMDir "$SMPROGRAMS\DataOmni"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DataOmni"
SectionEnd
