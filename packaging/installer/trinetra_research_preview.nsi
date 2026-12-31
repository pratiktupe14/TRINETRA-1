; TRINETRA v3.0.0 Research Preview — Per-User Windows x64 NSIS Installer (Phase 9.19.3)
; Artifact: TRINETRA-3.0.0-research-preview-x64-Setup.exe
; Signing:  UNSIGNED_RESEARCH_PREVIEW (do NOT claim Authenticode signed until real cert is applied)
; Safety:   Per-user install (no admin/UAC required), zero Windows services, zero auto-boot persistence,
;           preserves %LOCALAPPDATA%\TRINETRA\ user data across upgrades & uninstalls.

!include "MUI2.nsh"

!define APP_NAME "TRINETRA Research Preview"
!define APP_VERSION "3.0.0-research-preview"
!define APP_PUBLISHER "TRINETRA Research Team"
!define APP_EXE "TRINETRA.exe"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\TRINETRA_v3_Research_Preview"

!ifndef STAGE_DIR
  !define STAGE_DIR "D:\TRINETRA\releases\v3\phase9_19_4"
!endif

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${STAGE_DIR}\TRINETRA-3.0.0-research-preview-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\TRINETRA"
InstallDirRegKey HKCU "${UNINSTALL_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Unicode true

!define MUI_ICON "..\assets\trinetra_icon.ico"
!define MUI_UNICON "..\assets\trinetra_icon.ico"
!define MUI_WELCOMEPAGE_TEXT "Installs TRINETRA v3.0 Research Preview (UNSIGNED_RESEARCH_PREVIEW).$\r$\n$\r$\nSAFE_MODE=True enforced. Physical-host remediation, privileged services, and login auto-start are disabled.$\r$\n$\r$\nUser databases and exports under %LOCALAPPDATA%\TRINETRA\ are preserved during upgrades and uninstall."

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "TRINETRA Core (Research Preview)" SecCore
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${STAGE_DIR}\dist\TRINETRA-Core\*.*"

  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\_internal\assets\trinetra_icon.ico"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 0
SectionEnd

Section /o "Desktop Shortcut" SecDesktop
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\_internal\assets\trinetra_icon.ico"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APP_NAME}"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  ; Intentionally DO NOT delete $LOCALAPPDATA\TRINETRA\ — preserves user databases, models, reports & exports!
SectionEnd
