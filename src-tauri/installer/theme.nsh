; Aspecto del instalador y del desinstalador con los colores de MeisPlayer (src/styles/tokens/color.css).
; Tauri incluye este archivo antes de declarar las páginas; aquí solo se cambia el aspecto, nunca qué se instala.

!define MEIS_BG "120913"
!define MEIS_SURFACE "1B0D1D"
!define MEIS_RAISED "2A1027"
!define MEIS_TEXT "F8EAF4"
!define MEIS_MUTED "BDA9BB"
!define MEIS_ACCENT "F044A8"
; Los mismos colores como COLORREF (0xBBGGRR), que es como los pide Windows
!define MEIS_BG_REF 0x130912
!define MEIS_TEXT_REF 0xF4EAF8
!define MEIS_ACCENT_REF 0xA844F0
!define MEIS_TRACK_REF 0x27102A

!define MUI_BGCOLOR "${MEIS_SURFACE}"
!define MUI_TEXTCOLOR "${MEIS_TEXT}"
; El logo va a la derecha de la cabecera y el título a la izquierda
!define MUI_HEADERIMAGE_RIGHT
!define MUI_WELCOMEPAGE_TEXT "$MeisWelcome"
!define MUI_INSTFILESPAGE_COLORS "${MEIS_TEXT} ${MEIS_SURFACE}"
!define MUI_INSTFILESPAGE_PROGRESSBAR "smooth"
!define MUI_CUSTOMFUNCTION_GUIINIT MeisStart
!define MUI_CUSTOMFUNCTION_UNGUIINIT un.MeisWindow

VIAddVersionKey "CompanyName" "NessunaFiore"

Var MeisWelcome
Var MeisDialog
Var MeisControl
Var MeisClass
Var MeisKind
Var MeisStatics

!macro MeisDarkTheme HWND THEME
  System::Call 'uxtheme::#133(p ${HWND}, i 1)'
  System::Call 'uxtheme::SetWindowTheme(p ${HWND}, w "${THEME}", p 0)'
!macroend

; Sin tema de Windows, el control acepta los colores propios
!macro MeisPlainTheme HWND
  System::Call 'uxtheme::SetWindowTheme(p ${HWND}, w " ", w " ")'
!macroend

; Reduce la imagen con GDI+ al tamaño exacto del control: NSIS la escala sin suavizar y deja dientes de sierra
!macro MeisSmoothImage HWND FILE
  System::Store S
  StrCpy $9 ${HWND}
  System::Call '*(i, i, i, i) p .r0'
  System::Call 'user32::GetClientRect(p r9, p r0)'
  System::Call '*$0(i, i, i .r1, i .r2)'
  System::Free $0
  System::Call '*(i 1, p 0, i 0, i 0) p .r0'
  System::Call 'gdiplus::GdiplusStartup(*p .r3, p r0, p 0)'
  System::Free $0
  System::Call 'gdiplus::GdipCreateBitmapFromFile(w "${FILE}", *p .r4) i .r0'
  ${If} $0 = 0
    System::Call 'gdiplus::GdipCreateBitmapFromScan0(i r1, i r2, i 0, i 0x26200A, p 0, *p .r5)'
    System::Call 'gdiplus::GdipGetImageGraphicsContext(p r5, *p .r6)'
    System::Call 'gdiplus::GdipSetInterpolationMode(p r6, i 7)'
    System::Call 'gdiplus::GdipSetPixelOffsetMode(p r6, i 2)'
    IntOp $7 $1 + 2
    IntOp $8 $2 + 2
    System::Call 'gdiplus::GdipDrawImageRectI(p r6, p r4, i -1, i -1, i r7, i r8)'
    System::Call 'gdiplus::GdipCreateHBITMAPFromBitmap(p r5, *p .r0, i 0)'
    SendMessage $9 0x172 0 $0
    System::Call 'gdiplus::GdipDeleteGraphics(p r6)'
    System::Call 'gdiplus::GdipDisposeImage(p r5)'
    System::Call 'gdiplus::GdipDisposeImage(p r4)'
  ${EndIf}
  System::Call 'gdiplus::GdiplusShutdown(p r3)'
  System::Store L
!macroend

!macro MeisFunctions UN
  ; Marco de la ventana: barra de título, cabecera y botones de abajo
  Function ${UN}MeisWindow
    ${If} ${IsHighContrastModeActive}
      Return
    ${EndIf}
    System::Call 'uxtheme::#135(i 2)'
    System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 20, *i 1, i 4)'
    System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 35, *i ${MEIS_BG_REF}, i 4)'
    System::Call 'dwmapi::DwmSetWindowAttribute(p $HWNDPARENT, i 36, *i ${MEIS_TEXT_REF}, i 4)'
    SetCtlColors $HWNDPARENT "${MEIS_TEXT}" "${MEIS_BG}"
    SetCtlColors $mui.Header.Text "${MEIS_ACCENT}" "${MEIS_SURFACE}"
    SetCtlColors $mui.Header.SubText "${MEIS_MUTED}" "${MEIS_SURFACE}"
    SetCtlColors $mui.Branding.Background "${MEIS_MUTED}" "${MEIS_BG}"
    SetCtlColors $mui.Branding.Text "${MEIS_MUTED}" "${MEIS_BG}"
    ; El texto de abajo está dos veces, una sobre otra, para dar relieve: se deja solo una
    System::Call 'user32::SetWindowPos(p $mui.Branding.Background, p 0, i 0, i 0, i 0, i 0, i 0x16)'
    EnableWindow $mui.Branding.Text 1
    ; Las líneas en relieve son claras: se dejan sin tamaño
    System::Call 'user32::SetWindowPos(p $mui.Line.Standard, p 0, i 0, i 0, i 0, i 0, i 0x16)'
    System::Call 'user32::SetWindowPos(p $mui.Line.FullWindow, p 0, i 0, i 0, i 0, i 0, i 0x16)'
    GetDlgItem $MeisControl $HWNDPARENT 1036
    System::Call 'user32::SetWindowPos(p $MeisControl, p 0, i 0, i 0, i 0, i 0, i 0x16)'
    SetCtlColors $mui.Button.Next "${MEIS_TEXT}" "${MEIS_BG}"
    SetCtlColors $mui.Button.Cancel "${MEIS_TEXT}" "${MEIS_BG}"
    SetCtlColors $mui.Button.Back "${MEIS_TEXT}" "${MEIS_BG}"
    !insertmacro MeisSmoothImage $mui.Header.Image "$PLUGINSDIR\modern-header.bmp"
    !insertmacro MeisDarkTheme $mui.Button.Next "DarkMode_Explorer"
    !insertmacro MeisDarkTheme $mui.Button.Cancel "DarkMode_Explorer"
    !insertmacro MeisDarkTheme $mui.Button.Back "DarkMode_Explorer"
  FunctionEnd

  ; Contenido de la página actual: recorre sus controles y pinta cada uno según su clase
  Function ${UN}MeisPage
    ; Oculta el botón Cancelar en las páginas donde NSIS lo deshabilita (instalando / pantalla final),
    ; para que nunca quede visible un botón «Cancelar» que no responde al clic.
    System::Store S
    System::Call 'user32::IsWindowEnabled(p $mui.Button.Cancel) i .r0'
    ${If} $0 = 0
      ShowWindow $mui.Button.Cancel 0
    ${Else}
      ShowWindow $mui.Button.Cancel 5
    ${EndIf}
    System::Store L
    ${If} ${IsHighContrastModeActive}
      Return
    ${EndIf}
    StrCpy $MeisDialog 0
    ${Do}
      FindWindow $MeisDialog "#32770" "" $HWNDPARENT $MeisDialog
      ${If} $MeisDialog = 0
        ${ExitDo}
      ${EndIf}
      Call ${UN}MeisControls
    ${Loop}
  FunctionEnd

  Function ${UN}MeisControls
    SetCtlColors $MeisDialog "${MEIS_TEXT}" "${MEIS_BG}"
    StrCpy $MeisStatics 0
    StrCpy $MeisControl 0
    ${Do}
      FindWindow $MeisControl "" "" $MeisDialog $MeisControl
      ${If} $MeisControl = 0
        ${ExitDo}
      ${EndIf}
      System::Call 'user32::GetClassNameW(p $MeisControl, w .s, i 64)'
      Pop $MeisClass
      ${Select} $MeisClass
        ${Case} "Static"
          IntOp $MeisStatics $MeisStatics + 1
          System::Call 'user32::GetWindowLongW(p $MeisControl, i -16) i .s'
          Pop $MeisKind
          IntOp $MeisKind $MeisKind & 0x1F
          ${If} $MeisKind = 0xE
            !insertmacro MeisSmoothImage $MeisControl "$PLUGINSDIR\modern-wizard.bmp"
          ${EndIf}
          SetCtlColors $MeisControl "${MEIS_TEXT}" "${MEIS_BG}"
          ; En la bienvenida y el final: primero la imagen y después el título
          ${If} $MeisStatics = 2
            System::Call 'user32::GetDlgCtrlID(p $MeisControl) i .s'
            Pop $MeisKind
            ${If} $MeisKind = 1201
              SetCtlColors $MeisControl "${MEIS_ACCENT}" "${MEIS_BG}"
            ${EndIf}
          ${EndIf}
        ${Case} "Button"
          System::Call 'user32::GetWindowLongW(p $MeisControl, i -16) i .s'
          Pop $MeisKind
          IntOp $MeisKind $MeisKind & 0xF
          SetCtlColors $MeisControl "${MEIS_TEXT}" "${MEIS_BG}"
          ${If} $MeisKind <= 1
            !insertmacro MeisDarkTheme $MeisControl "DarkMode_Explorer"
          ${Else}
            !insertmacro MeisPlainTheme $MeisControl
          ${EndIf}
        ${Case} "Edit"
          !insertmacro MeisDarkTheme $MeisControl "DarkMode_CFD"
          SetCtlColors $MeisControl "${MEIS_TEXT}" "${MEIS_RAISED}"
        ${Case} "SysListView32"
          !insertmacro MeisDarkTheme $MeisControl "DarkMode_Explorer"
        ${Case} "msctls_progress32"
          !insertmacro MeisPlainTheme $MeisControl
          SendMessage $MeisControl 0x409 0 ${MEIS_ACCENT_REF}
          SendMessage $MeisControl 0x2001 0 ${MEIS_TRACK_REF}
      ${EndSelect}
    ${Loop}
  FunctionEnd
!macroend
!insertmacro MeisFunctions ""

; Bienvenida corta, sin pedir que se cierren las demás aplicaciones
Function MeisStart
  ${Select} $LANGUAGE
    ${Case} 1033
      StrCpy $MeisWelcome "Your music, your way.$\r$\n$\r$\nClick Next to continue."
    ${Case} 1046
      StrCpy $MeisWelcome "Sua música, do seu jeito.$\r$\n$\r$\nClique em Próximo para continuar."
    ${Case} 1040
      StrCpy $MeisWelcome "La tua musica, a modo tuo.$\r$\n$\r$\nPremi Avanti per continuare."
    ${Default}
      StrCpy $MeisWelcome "Tu música, a tu manera.$\r$\n$\r$\nPulsa Siguiente para continuar."
  ${EndSelect}
  Call MeisWindow
FunctionEnd
!insertmacro MeisFunctions "un."

; Todas las páginas de MUI llaman a esta macro al mostrarse; se repite la original y se añade el tema
!macroundef MUI_PAGE_FUNCTION_CUSTOM
!macro MUI_PAGE_FUNCTION_CUSTOM TYPE
  !ifdef MUI_PAGE_CUSTOMFUNCTION_${TYPE}
    Call "${MUI_PAGE_CUSTOMFUNCTION_${TYPE}}"
    !undef MUI_PAGE_CUSTOMFUNCTION_${TYPE}
  !endif
  !if "${TYPE}" == "SHOW"
    Call ${MUI_PAGE_UNINSTALLER_FUNCPREFIX}MeisPage
  !endif
!macroend

; La página «ya está instalado» no es de MUI: su último paso antes de mostrarse es poner el foco
!macroundef __NSD_SetFocus
!macro __NSD_SetFocus HWND
  System::Call "user32::SetFocus(p${HWND})"
  Call MeisPage
!macroend
