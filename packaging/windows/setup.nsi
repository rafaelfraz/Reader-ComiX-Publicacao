Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
Name "Reader.ComiX 2.0.0-rc1"
OutFile "${SETUP}"
InstallDir "$LOCALAPPDATA\Programs\ReaderComiX-RC1"
SetCompressor /FINAL lzma
SetCompressorDictSize 16
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReaderComiX-RC1"
VIProductVersion "2.0.0.1"
VIAddVersionKey "ProductName" "Reader.ComiX"
VIAddVersionKey "FileDescription" "Instalador do Reader.ComiX para Windows x64"
VIAddVersionKey "FileVersion" "2.0.0.1"
VIAddVersionKey "ProductVersion" "2.0.0-rc1"
VIAddVersionKey "LegalCopyright" "Reader.ComiX Contributors"
!define MUI_ICON "..\assets\reader_comix.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\ReaderComiX.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o Reader.ComiX"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

!macro CheckClosed
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\ReaderComiX-2-RC1-Running") p.r0'
  ${If} $0 != 0
    System::Call 'kernel32::CloseHandle(p r0)'
    MessageBox MB_OK|MB_ICONEXCLAMATION "Feche o Reader.ComiX e tente novamente." /SD IDOK
    SetErrorLevel 2
    Abort
  ${EndIf}
!macroend
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "É necessário o Windows de 64 bits." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
  !insertmacro CheckClosed
FunctionEnd
Function un.onInit
  !insertmacro CheckClosed
FunctionEnd

Section "Reader.ComiX"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${BUILD}/payload/*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\Reader.ComiX 2 RC1.lnk" "$INSTDIR\ReaderComiX.exe"
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "Reader.ComiX 2 (versão de testes)"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "2.0.0-rc1"
  WriteRegStr HKCU "${REGKEY}" "DisplayIcon" "$INSTDIR\ReaderComiX.exe"
  WriteRegStr HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\Reader.ComiX 2 RC1.lnk"
  DeleteRegKey HKCU "${REGKEY}"
  !include "${BUILD}/uninstall-files.nsh"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
SectionEnd
