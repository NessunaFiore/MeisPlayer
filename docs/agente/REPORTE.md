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
