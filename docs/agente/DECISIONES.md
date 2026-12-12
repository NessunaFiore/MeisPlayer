# DECISIONES (ADR corto)

## ADR-001 — Stack: mantener Python + PySide6 (**CONFIRMADO por usuario**: app nativa solo Windows; sin macOS/Linux; Electron descartado)
- **Contexto:** El encargo asume implícitamente Electron (términos de F5). MeisPlayer es Python/PySide6 con ~150 KB de código de descarga, UI, 4 idiomas, instalador.
- **Opciones:** (A) Mantener PySide6 y añadir reproductor (QtMultimedia). (B) Reescribir en Electron como Riff.
- **Decisión propuesta:** **A**. B descartaría funcionalidad existente (prohibido sin equivalente) y costaría muchísimo más.
- **Consecuencias:** F5 se implementa con APIs nativas vía ctypes/pyobjc (ver auditoría §5); no hay `backgroundMaterial` de Electron. Reproducción por `QMediaPlayer` (backend FFmpeg de Qt 6.8+), que cubre MP3/FLAC/WAV/OGG/M4A/Opus.

## ADR-002 — Estructura modular en paquete `meisplayer/` (propuesta)
- **Contexto:** Código plano y monolítico.
- **Decisión:** Nuevo paquete con capas `core` (config, logs, eventos), `providers` (YouTube, SoundCloud, Spotify-metadata, local), `player`, `library`, `importer`, `downloads`, `lyrics`, `integrations/discord`, `window`. El código legado se mantiene en la raíz y se **envuelve**, no se reescribe; `Downloader*.py` se reutilizan vía un adaptador.
- **Consecuencias:** cambios incrementales, sin romper `python Main.py`.

## ADR-003 — Persistencia en SQLite + JSON de ajustes (propuesta)
- Biblioteca/colas/playlists en SQLite (stdlib, sin dependencias); ajustes en JSON, en `QStandardPaths.AppDataLocation`. Migración opcional de `config.json` existente (sin borrarlo).

## ADR-004 — Discord: `pypresence`
- Dependencia ligera MIT, sin telemetría. Client ID desde variable `MEIS_DISCORD_CLIENT_ID` o ajustes. Nunca en el repo.

## ADR-005 — Convención de `[offset:]` en LRC
- Seguir la convención de la especificación común: `offset` positivo **adelanta** la letra (se **resta** al tiempo de cada marca). Documentado; el parser legado lo sumaba. Se confirmará en H8 con tests.

## ADR-006 — Alcance de plataforma: solo Windows (usuario, 2026-12-12)
- F5: solo Mica/Acrylic/Tabbed (Win11) con degradación a fondo sólido en Win10. Se descartan vibrancy de macOS y compositor Linux (se eliminan de alcance y pruebas). Sin `pyobjc`.
- `winotify` y demás deps Windows-only dejan de ser problema.

## ADR-007 — Spotify sin API: tope de 200 pistas (usuario)
- Modo scraping: máximo 200 pistas con aviso en UI. Modo API: paginación completa.

## ADR-008 — Sin operaciones de git remotas (usuario)
- No se hace `push` ni se sube nada a GitHub. El repo ya está clonado en `MeiPlayer`. **Actualizado (usuario):** commits locales en `feature/player-integration` (nunca push) con Git for Windows, y tras cada mejora compilar con `pyinstaller MeisPlayer.spec --noconfirm` para probar `dist\MeisPlayer\MeisPlayer.exe`. No se rota el secreto de Spotify (JSON de config son archivos generados y desechables). Los cambios previos sin commitear del usuario no se incluyen en mis commits.

## ADR-009 — Pruebas con `unittest` (stdlib)
- `pytest` no está instalado y no hay red en el sandbox. Los tests usan `unittest` (compatibles con pytest). Comando: `python -m unittest discover -s test`.

## ADR-010 — Binarios ffmpeg
- Se mantiene `ffmpeg.exe`/`ffprobe.exe` como están (sin cambios); detección/descarga verificable se evaluará en H10.

## Pendientes
- Rotación del `CLIENT_SECRET` de Spotify (recomendación al usuario, no bloqueante).

## ADR-011 — Prioridad de hitos: posponer F2/F3 y completar UX Windows + F4/F6 (usuario, 2026-12-12)
- El usuario decidió posponer F2 (importación por enlace) y F3 (descargas desde reproductor) porque el descargador existente ya cubre la prioridad actual, y avanzar hacia F4 (Discord Rich Presence) y F6 (letras completas) tras completar la UI del reproductor local y controles nativos de Windows.
- Para botones en vista previa de barra de tareas (`ITaskbarList3`) y teclas de audífonos (`RegisterHotKey` + `WM_APPCOMMAND`) se usó `ctypes` directo sobre Win32/COM sin añadir dependencias externas ni otro lenguaje.
