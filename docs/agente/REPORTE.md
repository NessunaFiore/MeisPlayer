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
