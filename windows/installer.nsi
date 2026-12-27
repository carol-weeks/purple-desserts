; SPDX-License-Identifier: AGPL-3.0-or-later
; Purple Desserts for Windows: installs for this user only (no administrator rights needed).
Unicode true
!include "MUI2.nsh"
Name "Purple Desserts"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\Purple Desserts"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define UKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PurpleDesserts"
!define MUI_ICON "${SRC}/resources/app/icon.ico"
!insertmacro MUI_PAGE_LICENSE "${SRC}/LICENSE.txt"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\PurpleDesserts.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section
  SetOutPath "$INSTDIR"
  File /r "${SRC}/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Purple Desserts.lnk" "$INSTDIR\PurpleDesserts.exe" "" "$INSTDIR\resources\app\icon.ico"
  CreateShortcut "$DESKTOP\Purple Desserts.lnk" "$INSTDIR\PurpleDesserts.exe" "" "$INSTDIR\resources\app\icon.ico"
  WriteRegStr HKCU "${UKEY}" "DisplayName" "Purple Desserts"
  WriteRegStr HKCU "${UKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\Purple Desserts.lnk"
  Delete "$DESKTOP\Purple Desserts.lnk"
  RMDir /r "$LOCALAPPDATA\Programs\Purple Desserts"
  DeleteRegKey HKCU "${UKEY}"
SectionEnd
