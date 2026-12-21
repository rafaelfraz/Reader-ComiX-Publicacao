Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "Sections.nsh"
!ifndef VERSION
  !error "VERSION must be provided by stage.py"
!endif
!define DESKTOP_LINK "$DESKTOP\Reader Comix ${VERSION}.lnk"
Name "Reader Comix ${VERSION}"
OutFile "${SETUP}"
InstallDir "$LOCALAPPDATA\Programs\ReaderComiX-${VERSION}"
SetCompressor /SOLID /FINAL lzma
SetCompressorDictSize 16
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReaderComiX-${VERSION}"
VIProductVersion "${VERSION}.0"
VIFileVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Reader.ComiX"
VIAddVersionKey "FileDescription" "Instalador do Reader.ComiX para Windows x64"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Reader.ComiX Contributors"
!define MUI_ICON "..\assets\reader_comix.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\ReaderComiX.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o Reader.ComiX"
!insertmacro MUI_PAGE_WELCOME
!define MUI_COMPONENTSPAGE_NODESC
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

!macro CheckClosed
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\ReaderComiX-2-210-Running") p.r0'
  ${If} $0 != 0
    System::Call 'kernel32::CloseHandle(p r0)'
    MessageBox MB_OK|MB_ICONEXCLAMATION "Feche o Reader.ComiX e tente novamente." /SD IDOK
    SetErrorLevel 2
    Abort
  ${EndIf}
!macroend
Function un.onInit
  !insertmacro CheckClosed
FunctionEnd

Section "Reader.ComiX"
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${BUILD}\payload\*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\Reader Comix ${VERSION}.lnk" "$INSTDIR\ReaderComiX.exe"
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "Reader Comix ${VERSION}"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REGKEY}" "DisplayIcon" "$INSTDIR\ReaderComiX.exe"
  WriteRegStr HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
SectionEnd
Section /o "Criar atalho na área de trabalho" SEC_DESKTOP
  SetShellVarContext current
  ClearErrors
  CreateShortcut "${DESKTOP_LINK}" "$INSTDIR\ReaderComiX.exe"
  ${If} ${Errors}
    MessageBox MB_ICONEXCLAMATION|MB_OK "Não foi possível criar o atalho na área de trabalho." /SD IDOK
  ${Else}
    WriteRegDWORD HKCU "${REGKEY}" "DesktopShortcut" 1
  ${EndIf}
SectionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "É necessário o Windows de 64 bits." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
  !insertmacro CheckClosed
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/DESKTOP=" $1
  ${IfNot} ${Errors}
  ${AndIf} $1 == "1"
    !insertmacro SelectSection ${SEC_DESKTOP}
  ${EndIf}
FunctionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\Reader Comix ${VERSION}.lnk"
  ReadRegDWORD $0 HKCU "${REGKEY}" "DesktopShortcut"
  ${If} $0 == 1
    Delete "${DESKTOP_LINK}"
  ${EndIf}
  DeleteRegKey HKCU "${REGKEY}"
  !include "${BUILD}\uninstall-files.nsh"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
SectionEnd
