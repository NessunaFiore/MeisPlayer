# HITOS

Leyenda: ⬜ Pendiente · 🟦 En curso · ✅ Cumplido · ⛔ Bloqueado

| ID | Hito | Función | Criterio de aceptación | Estado | Evidencia | Fecha |
|---|---|---|---|---|---|---|
| H0 | Auditoría completa y plan aprobado | — | `docs/00-auditoria.md` + 5 docs creados; plan y decisiones aprobadas por el usuario | ✅ Cumplido | `docs/00-auditoria.md`; usuario aprobó stack/decisiones el 2026-12-12 | 2026-12-12 |
| H0.5 | Andamiaje: rama, paquete `meisplayer/`, config/logs por usuario, tests | — | Rama `feature/player-integration`; la app actual arranca igual; tests ejecutan | ✅ Cumplido | rama + `unittest` + exe arranca (12 s) | 2026-12-12 |
| H1 | Reproductor base con archivos locales | F1 parcial | Reproduce MP3/FLAC/WAV/OGG/M4A/Opus; indexa carpeta; lee ID3 + carátula sin modificar archivos; play/pausa/seek/volumen | ✅ Cumplido (verificación manual de la GUI con audio real pendiente de tu lado) | 29 tests OK (`python -m unittest discover -s test`): indexado recursivo, tags+carátula ID3 con hash idéntico antes/después, archivo corrupto, cola, smoke headless (QMediaPlayer carga WAV, duración, seek, volumen) e integración en sidebar; build PyInstaller OK | 2026-12-12 |
| H2 | Streaming YouTube/SoundCloud y cola completa | F1 | Stream por yt-dlp; shuffle/repeat/cola editable; persistencia de biblioteca, cola y ajustes | 🟦 En curso (cola shuffle/repeat + persistencia SQLite + UI + Windows media listos; falta streaming yt-dlp si se requiere) | 32 tests OK (`test_library.py`, `test_player_smoke.py`, `test_lrc.py`) | 2026-12-12 |
| H3 | Importación de playlists YouTube/SoundCloud | F2 parcial | URL pública → playlist local reproducible; progreso cancelable; test del parser de URLs | ⏭️ Pospuesto (decisión usuario) | Usuario pidió saltar F2/F3 por ahora y pasar a F4 y F6 | 2026-12-12 |
| H4 | Importación Spotify con resolución y revisión manual | F2 | Metadatos 100+ pistas; resolvedor con score; revisión manual; no resueltas marcadas; tests del resolvedor | ⏭️ Pospuesto (decisión usuario) | Usuario pidió saltar F2/F3 por ahora y pasar a F4 y F6 | 2026-12-12 |
| H5 | Descargas integradas | F3 | Descarga por pista/selección/playlist; MP3/FLAC/Opus/WAV; cola con pausa/reintento; duplicados; auto-biblioteca; motor actual intacto | ⏭️ Pospuesto (decisión usuario) | Usuario pidió saltar F2/F3 por ahora y pasar a F4 y F6 | 2026-12-12 |
| H6 | Discord Rich Presence | F4 | Presencia correcta; toggle; ocultar título; degradación sin Discord; Client ID por config/env; tests de formateo | ⬜ Pendiente | — | — |
| H7 | Ventana transparente | F5 | Frameless + opacidades + materiales por SO + degradación; `RIESGOS.md` verificado | ⬜ Pendiente | — | — |
| H8 | Parser LRC con tests y fixtures | F6 núcleo | Todos los casos de `test/fixtures/lrc/`; nunca lanza excepción | ✅ Cumplido | `python -m unittest discover -s test` → 18 tests OK (marcas 1/2/3 decimales, multi-marca, offset ±, enhanced, BOM, CRLF, UTF-16, cp1252, desorden, corruptas, vacío, solo metadatos, fuzz sin excepciones) | 2026-12-12 |
| H9 | Panel de letras | F6 | Sincronía, karaoke, seek por línea, offset, descubrimiento, LRCLIB opt-in | ✅ Cumplido | 36 tests OK (`test_lyrics_discovery.py`, `test_lrc.py`, `test_player_smoke.py`): prioridad sidecar > embebida > carpeta > .txt, caché LRCLIB opt-in, karaoke por palabra, ajuste de offset con `.bak`, drag & drop, fuente/alineación/atenuación persistentes | 2026-12-12 |
| H10 | Integración cruzada, empaquetado, README y aviso legal | F3/F4/F6 | Letras en descargas y Discord; PyInstaller OK; README con aviso; `PRUEBAS.md` completo | ⬜ Pendiente | — | — |

> Ajuste tras auditoría: se añadió **H0.5** (andamiaje) porque el código actual es plano y sin tests. Propongo adelantar **H8** (parser LRC, independiente de UI) como primer trabajo de código por ser puro y testeable; se confirmará con el usuario.
