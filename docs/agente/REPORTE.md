# REPORTE (bitácora)

## 2026-12-12 15:40 — H0 Auditoría
- **Qué se hizo:** auditoría del repo local (estructura, dependencias, motor de descarga, empaquetado, UI) y lectura de Riff por descripción pública.
- **Archivos creados:** `docs/00-auditoria.md`, `docs/agente/{REPORTE,HITOS,DECISIONES,RIESGOS,PRUEBAS}.md`. Ningún archivo existente modificado.
- **Decisiones:** ADR-001..005 (propuestas).
- **Problemas:** `git` (msys2) falla en el sandbox → rama/commits pendientes; no pude clonar Riff (sin red en sandbox); el stack real es Python/PySide6, no Electron.
- **Riesgo de licencia:** no se reutilizó código de Riff → sin NOTICE requerido por ahora.
- **Siguiente paso:** esperar aprobación del plan y respuestas a las decisiones pendientes; luego H0.5.

## 2026-12-12 15:50 — Decisiones del usuario y H0.5/H8
- **Decisiones recibidas:** PySide6 solo Windows; Spotify sin API tope 200; sin push/subidas a GitHub; pruebas solo en Windows; repo ya clonado en `MeiPlayer`.
- **Hecho:**
  - H0 cerrado. ADR-006..010 registrados.
  - Andamiaje mínimo: paquete `meisplayer/` y `meisplayer/lyrics/`.
  - H8: parser LRC nuevo `meisplayer/lyrics/lrc.py` (parse, decode de bytes, búsqueda binaria de línea activa, `set_offset_tag`), 15 fixtures generados por `test/fixtures/lrc/_generate.py` y `test/test_lrc.py` (18 tests OK).
- **Archivos tocados:** solo nuevos (`meisplayer/**`, `test/**`, docs). `lyrics_utils.py` **no** se modificó; sigue usándose en descargas hasta H10, donde se conectará el parser nuevo.
- **Decisiones:** offset positivo = adelantar (ADR-005); `unittest` en vez de pytest (sin red); no se crea rama ni commits (ADR-008).
- **Problemas:** un test falló por espacios dobles en LRC mejorado → corregido.
- **Siguiente:** H1 (reproductor local con QMediaPlayer, biblioteca con mutagen, UI integrada en la ventana actual).

## 2026-12-12 16:00 — Flujo de commits locales y compilación
- **Decisión del usuario:** commits locales (sin push) y compilar el exe en `dist/` tras cada mejora; no rotar el secreto de Spotify (los JSON son generados y desechables). ADR-008 actualizado.
- **Hecho:** usé Git for Windows (`C:\Program Files\Git\cmd\git.exe`; el git de msys2 falla en el sandbox). Rama `feature/player-integration` creada. Commit `066366b` (H0+H8). Solo se añaden mis rutas (`docs`, `meisplayer`, `test`); **los cambios sin commitear del usuario** (Downloader.py, VentanaPrincipal.py, ui/*, Conf_idioma/*) no se tocan ni se incluyen. `riff-main/` (clon de referencia) excluido localmente en `.git/info/exclude`.
- **Compilación:** `.\.venv\Scripts\pyinstaller.exe MeisPlayer.spec --noconfirm` → OK en ~4 min. `dist\MeisPlayer\MeisPlayer.exe` arranca y sigue vivo a los 12 s (smoke test).
- **Nota:** el parser LRC aún no está conectado a la app, así que el exe es funcionalmente igual al anterior.
- **Siguiente:** H1; al terminar, tests + commit + build.

## 2026-12-12 16:40 — H1 Reproductor base con archivos locales
- **Qué se hizo:**
  - `meisplayer/library/` (scanner recursivo solo lectura + `read_track` con mutagen: ID3, Vorbis, MP4, carátula embebida).
  - `meisplayer/player/` (`PlayQueue` pura y `PlayerEngine` sobre QMediaPlayer/QAudioOutput).
  - `meisplayer/ui/` (`PlayerPage`: añadir carpeta/archivos, drag & drop, lista, portada, anterior/play/siguiente, seek, volumen, auto-avance).
  - `meisplayer/integration.py`: añade la pestaña "Reproductor" al sidebar y al `QStackedWidget` existentes **sin editar** `VentanaPrincipal.py` ni `interfaz_principal.py` (que tienen tus cambios sin commitear). Se invoca desde `Main.py` (única edición a archivo existente), con try/except para no romper el arranque.
- **Decisiones:**
  - Textos propios es/en en `meisplayer/ui/strings.py` (`Conf_idioma` tiene cambios tuyos sin commitear); otros idiomas caen a inglés.
  - La música sigue sonando si cierras la ventana a la bandeja (comportamiento heredado de la app).
  - El tema "vinyl" no tiene sidebar → no se integra ahí por ahora (la integración devuelve None sin error).
- **Problemas encontrados:** (1) `Signal(int)` ≠ `qlonglong` de Qt → reenviado con lambda; (2) `mutagen easy=True` no lee ID3 de WAV → lectura directa de frames; (3) Windows bloquea el archivo mientras el reproductor lo tiene abierto → `engine.release()`.
- **Pendiente/limitaciones:** persistencia de biblioteca/cola/ajustes (H2); shuffle/repeat/cola editable (H2); FLAC/OGG/Opus verificados solo por código (no hay fixtures binarios de esos formatos sin herramientas de codificación) → verificación manual en `PRUEBAS.md`.
- **Siguiente:** H2 (streaming yt-dlp, cola completa, persistencia SQLite).

## 2026-12-12 17:30 — Reproductor visual completo, persistencia, letras básicas, mini-player y controles Windows
- **Qué se hizo:**
  - `meisplayer/player/queue.py`: `shuffle`, `repeat_mode` (`off`/`all`/`one`), edición (`remove_at`, `move`).
  - `meisplayer/library/`: `LibraryStore` (SQLite en `%APPDATA%\MeisPlayer\library.db`), `grouping.py` (álbumes/artistas/filtro), `covers.py` (miniaturas + `dominant_color_from_image` + portada para notificación).
  - `meisplayer/ui/`: `delegates.py` (filas estilo Inicio + cuadrícula de álbumes), `icons.py`, `lyrics_view.py` (fondo del color mayoritario de carátula, portada+título arriba, sincronía con `.lrc`/etiquetas, click para seek), `mini_player.py` (ventana flotante redimensionable con color dominante), `player_page.py` (Biblioteca: Canciones/Álbumes/Artistas, Playlists persistentes, Cola, barra estilo reproductor moderno).
  - `meisplayer/windows_media.py`: `ITaskbarList3` (botones Anterior, Play/Pausa, Siguiente en la vista previa de barra de tareas) + teclas de audífonos/multimedia (`RegisterHotKey` + `WM_APPCOMMAND`).
  - `meisplayer/integration.py`: Reproductor insertado en 2ª posición del sidebar (encima de Historial), menú de bandeja simplificado (Abrir, Anterior, Reproducir/Pausar, Siguiente, Salir), notificación al cerrar con portada y "Actualmente estás escuchando X".
- **Tests:** `test_library.py`, `test_lrc.py`, `test_player_smoke.py` → 32 tests OK.
- **Siguiente:** H6 (Discord Rich Presence) y H9 (letras avanzado / karaoke por palabra / ajuste de offset / LRCLIB opt-in).

## 2026-12-12 17:35 — H9 Panel de letras completo (F6)
- **Qué se hizo:**
  - `meisplayer/core/paths.py`: `lyrics_cache_dir()` para caché local de letras online.
  - `meisplayer/lyrics/discovery.py`: descubrimiento por prioridad (`.lrc` junto al audio → etiquetas embebidas `SYLT`/`USLT`/Vorbis/MP4 → carpeta opcional de letras → `.txt`), consulta opt-in a LRCLIB con caché local y `save_lrc_offset()` con copia `.bak`.
  - `meisplayer/ui/lyrics_view.py`: `_LyricsDelegate` con resaltado palabra a palabra (LRC mejorado / karaoke) actualizando solo las filas afectadas, fuente/alineación/atenuación configurables y persistentes, ajuste de sincronía en vivo (`-100 ms`/`+100 ms` y atajos `[` / `]`), guardado con `.bak`, selector de carpeta de letras, opt-in LRCLIB (desactivado por defecto) y drag & drop de `.lrc`/`.txt`.
  - `test/test_lyrics_discovery.py`: 4 tests nuevos (prioridad de descubrimiento, backup `.bak`, caché LRCLIB con mock HTTP, karaoke palabra a palabra y offset en vivo).
- **Evidencia:** 36 tests OK (`python -m unittest discover -s test -v`).
- **Siguiente:** compilar `dist\MeisPlayer\MeisPlayer.exe` y luego continuar con F4 (H6 Discord Rich Presence) o F5 (H7 transparencia).

## 2026-12-12 17:45 — Fix `CreateWindowEx failed` al abrir `MusicApp`
- **Problema:** `WindowsMediaBridge` instalaba el filtro nativo y llamaba `winId()` antes de `show()`, provocando `CreateWindowEx failed` con `flags QFlags<Qt::WindowType>()` en `MusicAppClassWindow` tras la configuración inicial.
- **Solución:** diferir `winId()`, `RegisterHotKey` y la instalación de `_NativeFilter` hasta `ensure_taskbar_buttons()` cuando la ventana ya es visible; `handle_native()` solo compara contra el `HWND` cacheado.
- **Verificación:** `Main.abrir_principal(app)` abre `MusicApp` visible sin errores y `unittest` pasa los 36 tests.

## 2026-12-12 18:05 — Ajustes de UI, Mini-Player transparente, Artistas en grid, Cola en vivo e Historial
- **Qué se hizo:**
  - `meisplayer/ui/mini_player.py`: sliders transparentes (sin bordes negros), fondo translúcido, timer de tiempo (`0:00` / `3:04`), esquina de redimensionado sin recuadro negro, y al abrir el mini-player se oculta la ventana principal (se restaura al cerrar o restaurar).
  - `meisplayer/ui/player_page.py`: barra del reproductor arriba y filtros/botones abajo (`Canciones`, `Álbumes`, `Artistas`, buscador, `Añadir carpeta`, `Añadir archivos`); eliminados `Biblioteca`, `Playlists`, `Cola` superior, `Vaciar`, `Carpetas`, `Nueva playlist` y `Todos los álbumes`.
  - `meisplayer/ui/delegates.py`: `ArtistGridDelegate` para que **Artistas** use la misma cuadrícula de carátulas que **Álbumes**.
  - `meisplayer/player/queue.py`: `upcoming()` devuelve la pista actual + las siguientes en el orden real (incluyendo aleatorio en vivo).
  - `meisplayer/ui/strings.py`: completadas traducciones a portugués (`prt`) e italiano (`itl`).
  - `ui/historial.py`: botón `Abrir` con contorno `accent` y contraste legible.
- **Evidencia:** 36 tests OK (`python -m unittest discover -s test -v`).

## 2026-12-12 18:25 — Marquee, scrollbar oculta en letras, icono shuffle distinto y letra flotante en mini-player
- **Qué se hizo:**
  - `meisplayer/ui/marquee_label.py`: `MarqueeLabel` con elipsis (`...`), `QSizePolicy.Ignored` para no aplastar el reproductor, desplazamiento horizontal con espacio al pasar el mouse y reinicio al quitar el mouse o completar el bucle.
  - `meisplayer/ui/lyrics_view.py`: ocultada la barra de desplazamiento vertical (`ScrollBarAlwaysOff`).
  - `meisplayer/ui/icons.py`: punto indicador `active=True` y fondo/color diferenciado para distinguir claramente `shuffle` (y `repeat`) activo vs inactivo.
  - `meisplayer/ui/mini_player.py`: botón de letra en barra superior que cambia a vista flotante de letra sincronizada; deshabilitado si no hay letra sincronizada.
- **Evidencia:** 36 tests OK (`test_player_smoke.py` valida marquee, letra flotante y botón deshabilitado sin sincronía).

## 2026-12-12 18:40 — Desvanecimiento por color de carátula (modo normal y modo letras)
- **Qué se hizo:**
  - `meisplayer/ui/player_page.py`: `paintEvent` con desvanecimiento (`QLinearGradient` + `QRadialGradient`). Sin letras, el difuminado aplica solo al contenedor del reproductor y se desvanece hacia los bordes mostrando los colores de la app; en modo letras, todo el contenedor toma el color de la carátula con desvanecimiento en los bordes.
  - `meisplayer/ui/delegates.py`: filas transparentes en reposo para que el desvanecimiento sea visible detrás de la lista.
  - `meisplayer/ui/lyrics_view.py`: fondo transparente cuando está integrado en `PlayerPage`.
  - `meisplayer/integration.py`: al ver letras, el sidebar izquierdo también toma el color de la carátula con degradado y se restaura al salir de letras o cambiar de pestaña.
- **Evidencia:** 36 tests OK.

## 2026-12-12 18:45 — Persistencia de última reproducción y geometría de ventana flotante
- **Qué se hizo:**
  - `meisplayer/ui/player_page.py`: guarda `last_track_path`, `last_queue_paths` y `last_position_ms`; al iniciar restaura la cola y deja lista (en pausa) la última canción en su posición.
  - `meisplayer/ui/mini_player.py` + `player_page.py`: la ventana flotante aparece por defecto en la esquina inferior derecha de la app y recuerda su última posición y tamaño (`mini_geometry`).
- **Evidencia:** 36 tests OK (`test_player_smoke.py` verifica restauración de pista y geometría).

## 2026-12-12 20:00 — H6 Discord Rich Presence completo (F4)
- **Qué se hizo:**
  - `recursos/NO TOCAR/discord.json` (excluido en `.gitignore`, incluido en `MeisPlayer.spec` al compilar): guarda el `client_id` fuera del código fuente.
  - `meisplayer/integrations/discord_rpc.py`: cliente IPC local de Windows (`\\.\pipe\discord-ipc-N`) con `type: 2` (Listening → "Escuchando Mei's Player"), barra de progreso (`timestamps`), búsqueda de carátula pública vía iTunes Search API con fallback a `mei_logo`, reconexión automática cada 15 s si Discord no está abierto y limpieza tras 5 min de pausa o al cerrar.
  - `meisplayer/integration.py`: sección **Discord Rich Presence** en **Configuración** con interruptores de activar/desactivar, ocultar título (privacidad) y mostrar línea de letra actual (integración F4+F6).
  - `test/test_discord_rpc.py`: 5 tests unitarios de formateo y lectura de configuración.
- **Evidencia:** 41 tests OK (`python -m unittest discover -s test -v`).
- **Siguiente:** F5 (H7 transparencia/materiales) o compilación final desde VS Code.
