# RIESGOS

| ID | Riesgo | Prob. | Impacto | Mitigación | Responsable | Estado |
|---|---|---|---|---|---|---|
| R1 | Stack Python vs. Electron implícito en el encargo | — | — | Resuelto: PySide6, solo Windows (ADR-001/006) | — | Cerrado |
| R2 | `CLIENT_SECRET` de Spotify en `config.json` dentro de OneDrive | Media | Medio | Rotar secreto; mover a `AppData`; no versionar | Usuario | Abierto |
| R3 | Spotify sin API limitado por scraping | Alta | Medio | Tope 200 pistas con aviso; modo API con paginación (ADR-007) | Agente | Mitigado |
| R4 | Extractores de yt-dlp se rompen / URLs de stream caducan | Alta | Medio | Actualizador de yt-dlp, re-resolución al fallar, mensajes claros | Agente | Abierto |
| R5 | F5: transparencia + frameless pierde snap/resize nativo | Alta | Medio | `startSystemResize`, `WM_NCHITTEST`, preferir Mica (DWM) cuando exista; verificar en H7 | Agente | Abierto |
| R6 | F5: aceleración HW/drivers fallan con transparencia | Media | Medio | Interruptor "modo seguro" + reinicio con fondo sólido | Agente | Abierto |
| R7 | F5: efecto debe sobrevivir a mini-player/pantalla completa | Media | Bajo | Pantalla completa → fondo sólido o carátula difuminada | Agente | Abierto |
| R8 | Solo se prueba en la versión de Windows de este equipo (Win10 vs Win11 no ambas) | Media | Bajo | Detección por build y fallback sólido; checklist en `PRUEBAS.md` | Usuario/Agente | Abierto |
| R9 | Git: sin push ni commits por decisión del usuario | — | — | ADR-008 | — | Cerrado |
| R10 | Binarios ffmpeg (~450 MB) en repo/LFS | Media | Bajo | Detección de ffmpeg del sistema + descarga verificable por hash; no añadir más binarios | Agente | Abierto |
| R11 | Uso legal / derechos de autor | — | Alto | Aviso legal visible en README, uso personal | Usuario | Abierto |
| R12 | `xazam`/`winotify` limitan portabilidad | — | — | Irrelevante: solo Windows | — | Cerrado |
