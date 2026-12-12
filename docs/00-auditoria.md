# 00 — Auditoría (Fase 0)

Fecha: 2026-12-12 · Alcance: repo local `MeiPlayer` (= NessunaFiore/MeisPlayer) y lectura de Riff como referencia.

> **Hallazgo principal:** MeisPlayer es una app **Python 3.11 + PySide6 (Qt)**, no Electron/JS. Riff es Electron + JS vanilla. Varias partes del encargo (F5: `backgroundMaterial`, `-webkit-app-region`, `vibrancy`) están formuladas en términos de Electron y deben **traducirse a Qt** (ver §5 y `DECISIONES.md` ADR-001).

## 1. Estado actual de MeisPlayer

| Aspecto | Hallazgo |
|---|---|
| Lenguaje / UI | Python 3.11 (venv local), **PySide6 ≥6.8,<7** (instalado 6.12). UI de escritorio con widgets; ya hay ventana `FramelessWindowHint` + `WA_TranslucentBackground` en `VentanaPrincipal.py` y `ui/vinyl_player.py`. |
| Gestor de paquetes | `pip` + `requirements.txt` sin versiones fijadas (salvo PySide6). |
| Descarga | `yt-dlp` (librería Python, no CLI) + `ytmusicapi` para metadatos/carátulas + `ffmpeg.exe`/`ffprobe.exe` incluidos en la raíz (~227 MB c/u, vía Git LFS). Spotify: `spotipy` (modo API) o scraping público (`ScrapingSinApi.py`, máx. ~100 pistas). Letras: `syncedlyrics`. Etiquetado: `mutagen`. |
| Formatos hoy | Solo **MP3 y M4A** (`FORMATOS_SOPORTADOS`). Faltan FLAC/Opus/WAV (F3). |
| Empaquetado | PyInstaller (`MeisPlayer.spec`, modo carpeta) + Inno Setup (`instalador.iss`). Incluye ffmpeg/ffprobe como datos. |
| UI | Sí (GUI). Pestañas: búsqueda/lista, historial, reportes, apoyo, temas, configuración, acerca de. Bandeja del sistema, notificaciones `winotify`, 4 idiomas (`Conf_idioma`: esp/eng/prt/itl). |
| Reproducción | **No hay reproductor.** Solo `QMediaPlayer`/`QAudioOutput` en `ui/configuracion.py` (easter egg Foxy.mp3). `ui/vinyl_player.py` es un widget visual de selección, no reproductor. |
| Lyrics | `lyrics_utils.py`: parser LRC mínimo (regex), escribe `.lrc` + `USLT`/`SYLT` (MP3) y `©lyr` (M4A). |
| Persistencia | JSON sueltos en la raíz: `config.json`, `historial.json`, `ultima_busqueda.json`, `.cache`. |
| Tests | **Ninguno.** |
| Git | Remoto GitHub; `.gitattributes` con LFS para `*.exe`. (El `git` de msys2 falla dentro del sandbox del agente: la creación de rama/commits requerirá ejecutarlo fuera del sandbox.) |

Tamaño: `VentanaPrincipal.py` ≈ 44 KB (~1250 líneas, clase `MusicApp` monolítica), `Downloader.py` ≈ 35 KB, `DownloaderYT.py` ≈ 19 KB, `ui/interfaz_principal.py` ≈ 26 KB.

## 2. Deuda técnica

1. **Todo en la raíz y sin paquete**: módulos planos (`Downloader.py`, `VentanaPrincipal.py`…), sin `src/`, sin capas.
2. **`MusicApp` monolítica**: UI, hilos, historial y descargas mezclados; difícil insertar un reproductor sin crecer más.
3. **Cero tests**, sin CI, sin linter.
4. **Dependencias sin fijar**; `xazam` (reconocimiento de audio) y `winotify` (solo Windows) rompen portabilidad macOS/Linux. `spotipyfree` está en el venv pero no en `requirements.txt`.
5. **Binarios**: `ffmpeg.exe`/`ffprobe.exe` (~450 MB) en el repo (LFS); sin detección de ffmpeg del sistema, sin verificación de hash, sin mecanismo de actualización de `yt-dlp` fuera de `pip`.
6. **Parser LRC actual** (`lyrics_utils.parse_lrc`): sin Enhanced LRC, sin otras etiquetas, sin decodificación robusta; el signo de `[offset:]` se **suma**, contrario a la convención común (offset positivo = la letra aparece *antes*, se **resta** al tiempo). Se reemplazará con parser nuevo manteniendo compatibilidad de API.
7. Rutas de estado relativas al directorio de la app (`config.json` junto al ejecutable): mala práctica en instalaciones en `Program Files` y no portable.
8. Logs: `error_debug.txt` ad hoc; sin niveles ni rotación.

## 3. Riesgos detectados en la auditoría

- **Secreto expuesto en local:** `config.json` contiene `CLIENT_ID`/`CLIENT_SECRET` de Spotify en claro. Está en `.gitignore` (no se versiona), pero la carpeta está en **OneDrive** (sincronizada en la nube). Recomendación: rotar el secreto en el Dashboard de Spotify y migrar a almacenamiento por-usuario (`QStandardPaths`) / keyring. No se tocará sin tu visto bueno.
- **Spotify:** la API oficial restringe lectura de playlists ajenas y el scraping está limitado a 100 pistas → F2 (100+ pistas con paginación) requiere diseñar alternativa (ver pendientes).
- **Streaming vía yt-dlp**: URLs de stream caducan y los extractores se rompen; Spotify **no** se puede reproducir directo (solo metadatos → resolver en YouTube/SoundCloud).
- **Transparencia + frameless en Qt**: pérdida de snap/resize nativo en Windows; GPU/driver (ver F5).
- **Binarios grandes en OneDrive/LFS**: cuota LFS de GitHub y sincronización lenta.
- **Escala del encargo:** 6 funciones + 11 hitos; se recomienda entrega incremental por hito.

## 4. Lectura de Riff (solo estructura; sin copiar código)

Fuente: repositorio público `rootscripts/riff` (MIT), consultado vía búsqueda web (el sandbox no permitió clonar). Resumen de lo relevante:

- **Electron** con `src/main/` (ciclo de vida, ventana, IPC, `discord.js`), `src/server/` (servidor proxy local que resuelve/retransmite streams y expone endpoints de importación), `src/renderer/` (JS vanilla + WebGL), `src/shared/`.
- **Discord**: módulo aislado en el proceso principal sobre `discord-rpc`; actualiza pista/artista/carátula/timestamps.
- **Importación de playlists**: handlers por plataforma en backend; el renderer solo muestra modales y añade pistas por lotes.
- **Idea adoptable (arquitectónica, no código):** separar *proveedores* (resolve/search/playlist) detrás de una interfaz, aislar Discord en un servicio propio, y que la UI solo consuma eventos. Todo se reimplementará en Python; **no se copia código**, por lo que no se requiere NOTICE de MIT salvo que ello cambie (se registraría en `REPORTE.md`).

> Limitación honesta: no pude abrir el árbol completo de Riff; el resumen se basa en su descripción pública. Si quieres una lectura más profunda, puedo hacerla con acceso a red.

## 5. Brecha respecto a lo deseado

| Función | Existe hoy | Falta | Esfuerzo |
|---|---|---|---|
| F1 Reproductor | Nada (solo QMediaPlayer anecdótico) | Motor (QMediaPlayer), cola, biblioteca local (mutagen), streaming con yt-dlp, persistencia, UI | Alto |
| F2 Importar playlists | Búsqueda YT (`DownloaderYT.search_songs`), Spotify API/scraping | Playlist local persistente, SoundCloud, paginación Spotify 100+, resolvedor con score, UI de revisión, cancelación/backoff | Alto |
| F3 Descarga integrada | Motor MP3/M4A con tags, carátula, letra | FLAC/Opus/WAV, calidad, cola con pausa/reintento, duplicados, integración a biblioteca, refactor a servicio reutilizable | Medio-Alto |
| F4 Discord RPC | Nada | `pypresence`, servicio con reintentos, ajustes, privacidad | Medio |
| F5 Ventana | Frameless + translúcido ya parcial (`VentanaPrincipal.py`) | Materiales nativos (DWM vía ctypes / NSVisualEffectView / detección de compositor), sliders, resize propio, mini-player, fullscreen | Alto |
| F6 Letras | Parser básico + guardado en descarga | Parser nuevo robusto + tests, descubrimiento, panel/karaoke, offset, LRCLIB opt-in | Alto |

### Traducción de F5 de Electron a Qt/PySide6

| Pedido (Electron) | Equivalente en Qt |
|---|---|
| `frameless` + `-webkit-app-region: drag` | `FramelessWindowHint` + `QWindow.startSystemMove()` en la barra propia; resize con `startSystemResize()` (conserva resize propio; en Windows, intentar `WM_NCHITTEST` para recuperar snap) |
| `backgroundMaterial` (Mica/Acrylic/Tabbed) | `DwmSetWindowAttribute(DWMWA_SYSTEMBACKDROP_TYPE=38)` vía `ctypes` (Win11 build ≥22621); Win10: fondo sólido o acrylic no soportado |
| macOS `vibrancy` | `NSVisualEffectView` vía `pyobjc` (dependencia opcional solo macOS) |
| Opacidad total de ventana | `QWidget.setWindowOpacity()` |
| Opacidad de fondo UI | alpha en QSS/`QPainter` del fondo; texto con scrim/sombra |
| Linux compositor | `QX11Info`/`_NET_WM_CM_S0` en X11, Wayland asumido con compositor; si no, fondo sólido + aviso |

## 6. Conclusión

La base es sólida para *descarga*, pero para añadir un reproductor es necesario **primero** reestructurar en paquete modular (H1) extrayendo un servicio de descarga reutilizable sin cambiar su comportamiento. Ver plan en `docs/agente/HITOS.md` y decisiones pendientes en `docs/agente/DECISIONES.md`.
