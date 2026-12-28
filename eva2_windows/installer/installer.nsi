; "Evangelion2-Setup.exe": copies the program and the game's files to the user's own programs, so nobody has to be an
; administrator. tools/build_app.sh runs makensis with VERSION, NUMBERS (1.1.0.0), PROGRAM, GAME, PICTURES, ICON and OUT set.
; With SPANISH it is the installer of the Spanish edition, "Evangelion2-ES-Setup.exe": in Spanish, and with a folder, a key, a
; window and a sign that it runs of its own, so that the two editions leave each other alone. app/common.hpp has the same names.
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include WinVer.nsh
!include x64.nsh
!include FileFunc.nsh

!ifdef SPANISH
  !define NAME "Evangelion 2 Español"
  !define WINDOW "Evangelion2SpanishGame"
  !define RUNS "Evangelion2AnotherCasesSpanish"
!else
  !define NAME "Evangelion 2"
  !define WINDOW "Evangelion2Game"
  !define RUNS "Evangelion2AnotherCases"
!endif
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${RUNS}"

Name "${NAME}"
OutFile "${OUT}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\${NAME}"
InstallDirRegKey HKCU "${KEY}" "InstallLocation"
ManifestDPIAware true
BrandingText "${NAME} ${VERSION}"
VIProductVersion "${NUMBERS}"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "FileDescription" "${NAME} Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" ""

!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${NAME}.exe"
!define MUI_COMPONENTSPAGE_NODESC
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!ifdef SPANISH
!insertmacro MUI_LANGUAGE "Spanish"

LangString TOO_OLD ${LANG_SPANISH} "${NAME} necesita Windows 10 (versión 1607) o posterior, de 64 bits."
LangString TOO_SLOW ${LANG_SPANISH} "Parece que el procesador de esta computadora no tiene SSE4.2, que ${NAME} necesita. ¿Instalarlo de todos modos?"
LangString RUNNING ${LANG_SPANISH} "${NAME} está abierto. Guarda tu partida, ciérralo y luego presiona Reintentar."
LangString GAME ${LANG_SPANISH} "${NAME} (necesario)"
LangString DESKTOP ${LANG_SPANISH} "Icono en el escritorio"
LangString NOT_COPIED ${LANG_SPANISH} "No se pudieron copiar los archivos del juego. ¿Hay espacio en el disco?"
LangString NO_ROOM ${LANG_SPANISH} "No hay suficiente espacio en el disco. ${NAME} necesita $0 MB y hay $1 MB."
LangString IN_USE ${LANG_SPANISH} "Otro programa está usando un archivo de ${NAME}. Ciérralo y luego presiona Reintentar. Con Cancelar todo queda como estaba."
LangString KEPT ${LANG_SPANISH} "Tus partidas y ajustes se quedan en $APPDATA\${NAME}."
!else
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Japanese"

LangString TOO_OLD ${LANG_ENGLISH} "Evangelion 2 needs Windows 10 (version 1607) or newer, 64 bit."
LangString TOO_OLD ${LANG_JAPANESE} "Evangelion 2には64ビット版のWindows 10（バージョン1607）以降が必要です。"
LangString TOO_SLOW ${LANG_ENGLISH} "This computer’s processor does not seem to have SSE4.2, which Evangelion 2 needs. Install it anyway?"
LangString TOO_SLOW ${LANG_JAPANESE} "このパソコンのプロセッサは、Evangelion 2に必要なSSE4.2に対応していないようです。それでもインストールしますか？"
LangString RUNNING ${LANG_ENGLISH} "Evangelion 2 is running. Save your game, close it, and then press Retry."
LangString RUNNING ${LANG_JAPANESE} "Evangelion 2が起動しています。ゲームをセーブして終了してから、「再試行」を押してください。"
LangString GAME ${LANG_ENGLISH} "Evangelion 2 (needed)"
LangString GAME ${LANG_JAPANESE} "Evangelion 2（必須）"
LangString DESKTOP ${LANG_ENGLISH} "Icon on the desktop"
LangString DESKTOP ${LANG_JAPANESE} "デスクトップのアイコン"
LangString NOT_COPIED ${LANG_ENGLISH} "The game’s files could not be copied. Is there room on the disk?"
LangString NOT_COPIED ${LANG_JAPANESE} "ゲームのファイルをコピーできませんでした。ディスクに空きがあるか確認してください。"
LangString NO_ROOM ${LANG_ENGLISH} "There is not enough room on the disk. Evangelion 2 needs $0 MB, and there are $1 MB."
LangString NO_ROOM ${LANG_JAPANESE} "ディスクの空きが足りません。$0 MB必要ですが、空きは$1 MBです。"
LangString IN_USE ${LANG_ENGLISH} "Another program is using a file of Evangelion 2. Close it, and then press Retry. With Cancel all stays as it was."
LangString IN_USE ${LANG_JAPANESE} "ほかのプログラムがEvangelion 2のファイルを使用しています。そのプログラムを終了してから、「再試行」を押してください。「キャンセル」を押すと、元のままになります。"
LangString KEPT ${LANG_ENGLISH} "Your saves and settings stay in $APPDATA\Evangelion 2."
LangString KEPT ${LANG_JAPANESE} "セーブデータと設定は $APPDATA\Evangelion 2 に残ります。"
!endif

!macro WAIT_FOR_END
  ${Do}
    FindWindow $0 "${WINDOW}"
    ${If} $0 == 0
      ; Without a window it is starting, or writing its last save.
      ${For} $1 1 100
        System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "${RUNS}") p .r0'
        ${If} $0 == 0
          ${Break}
        ${EndIf}
        System::Call 'kernel32::CloseHandle(p r0)'
        Sleep 100
      ${Next}
    ${EndIf}
    ${If} $0 == 0
      ${Break}
    ${EndIf}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(RUNNING)" /SD IDCANCEL IDRETRY +2
    Abort
  ${Loop}
!macroend

!macro DELETE_NEW
  Delete "$INSTDIR\game.new"
  Delete "$INSTDIR\pictures.new"
  Delete "$INSTDIR\program.new"
!macroend
!macro DELETE_OLD
  Delete "$INSTDIR\game.pak.old"
  Delete "$INSTDIR\pictures.pak.old"
  Delete "$INSTDIR\${NAME}.exe.old"
!macroend

; Puts a new file in its place. The old one stays beside it until all are in place. A virus scanner may hold one for a moment.
!macro REPLACE NEW FILE
  ${Do}
    ${For} $1 1 10
      ${If} ${FileExists} "$INSTDIR\${FILE}"
        Delete "$INSTDIR\${FILE}.old"
        Rename "$INSTDIR\${FILE}" "$INSTDIR\${FILE}.old"
      ${EndIf}
      ${IfNot} ${FileExists} "$INSTDIR\${FILE}"
        Rename "$INSTDIR\${NEW}" "$INSTDIR\${FILE}"
      ${EndIf}
      ${IfNot} ${FileExists} "$INSTDIR\${NEW}"
        ${Break}
      ${EndIf}
      Sleep 300
    ${Next}
    ${IfNot} ${FileExists} "$INSTDIR\${NEW}"
      ${Break}
    ${EndIf}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(IN_USE)" /SD IDCANCEL IDRETRY +2
    Goto undo
  ${Loop}
!macroend
!macro UNDO NEW FILE
  ${IfNot} ${FileExists} "$INSTDIR\${NEW}"
    Delete "$INSTDIR\${FILE}"
  ${EndIf}
  Rename "$INSTDIR\${FILE}.old" "$INSTDIR\${FILE}"
!macroend

Function .onInstFailed
  !insertmacro DELETE_NEW
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "$(TOO_OLD)" /SD IDOK
    Abort
  ${EndIf}
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
  ${If} $0 < 14393
    MessageBox MB_OK|MB_ICONSTOP "$(TOO_OLD)" /SD IDOK
    Abort
  ${EndIf}
  ${If} $0 >= 19041 ; an older Windows cannot tell, and there only the program itself says it
    System::Call 'kernel32::IsProcessorFeaturePresent(i 38) i .r0' ; PF_SSE4_2_INSTRUCTIONS_AVAILABLE
    ${If} $0 = 0
      MessageBox MB_YESNO|MB_ICONEXCLAMATION|MB_DEFBUTTON2 "$(TOO_SLOW)" /SD IDYES IDYES +2
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd

Section "$(GAME)" SEC_GAME
  SectionIn RO
  !insertmacro WAIT_FOR_END
  SetOutPath "$INSTDIR"
  !insertmacro DELETE_NEW ; left by one that was cut off
  SectionGetSize ${SEC_GAME} $0
  IntOp $0 $0 / 1024
  System::Call 'kernel32::GetDiskFreeSpaceExW(w "$INSTDIR", *l .r1, p 0, p 0) i .r2'
  ${If} $2 <> 0
    System::Int64Op $1 / 1048576
    Pop $1
    ${If} $1 <= $0
      MessageBox MB_OK|MB_ICONSTOP "$(NO_ROOM)" /SD IDOK
      Abort "$(NO_ROOM)"
    ${EndIf}
  ${EndIf}
  ; The old files stay until the new ones are complete: a copy that breaks off leaves a game that runs.
  SetOverwrite on
  ClearErrors
  SetCompress off ; its pictures and sounds are packed already
  File "/oname=game.new" "${GAME}"
  File "/oname=pictures.new" "${PICTURES}"
  SetCompress auto
  File "/oname=program.new" "${PROGRAM}"
  ${If} ${Errors}
    MessageBox MB_OK|MB_ICONSTOP "$(NOT_COPIED)" /SD IDOK
    Abort "$(NOT_COPIED)"
  ${EndIf}
  !insertmacro WAIT_FOR_END ; it may have been started again meanwhile
  !insertmacro REPLACE "game.new" "game.pak"
  !insertmacro REPLACE "pictures.new" "pictures.pak"
  !insertmacro REPLACE "program.new" "${NAME}.exe"
  !insertmacro DELETE_OLD
  Goto complete
undo:
  !insertmacro UNDO "program.new" "${NAME}.exe"
  !insertmacro UNDO "pictures.new" "pictures.pak"
  !insertmacro UNDO "game.new" "game.pak"
  Abort "$(IN_USE)"
complete:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${NAME}.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\${NAME}.exe"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${KEY}" "EstimatedSize" "$0"
SectionEnd

Section "$(DESKTOP)" SEC_DESKTOP
  CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${NAME}.exe"
SectionEnd

Section "Uninstall"
  !insertmacro WAIT_FOR_END
  ; Only what was installed, one by one: the folder may hold something of the user's.
  Delete "$INSTDIR\${NAME}.exe"
  Delete "$INSTDIR\game.pak"
  Delete "$INSTDIR\pictures.pak"
  !insertmacro DELETE_NEW
  !insertmacro DELETE_OLD
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  Delete "$DESKTOP\${NAME}.lnk"
  DeleteRegKey HKCU "${KEY}"
  DetailPrint "$(KEPT)"
  MessageBox MB_OK|MB_ICONINFORMATION "$(KEPT)" /SD IDOK
SectionEnd
