# PRUEBAS

## Estado
Fase 0: no se ejecutaron pruebas de funciones (no hay código nuevo). Línea base:

| Prueba | Cómo | Resultado |
|---|---|---|
| Entorno | `python --version` | Python 3.11.7 |
| Dependencias en venv | listado de `.venv\Lib\site-packages` | PySide6 6.12, yt-dlp 2026.10.26, mutagen 1.48.1, syncedlyrics 1.0.1, spotipy 2.26 |
| Tests existentes | inspección del repo | No hay ninguno |

## H8 — Parser LRC (2026-12-12)
- **Cómo reproducir:** `.\.venv\Scripts\python.exe test\fixtures\lrc\_generate.py` (regenera fixtures) y `.\.venv\Scripts\python.exe -m unittest discover -s test -v`.
- **Resultado:** 18 tests, OK. (Un fallo inicial por doble espacio en LRC mejorado se corrigió normalizando espacios.)
- Cobertura: `test/test_lrc.py` + `test/fixtures/lrc/*`.

## Plan de pruebas
- **Unitarias (pytest):** parser de URLs, resolvedor de coincidencias, formateo de presencia Discord, parser LRC (`test/fixtures/lrc/`).
- **Manuales:** reproductor, importación, descargas, ventana, letras.
- **Matriz de compatibilidad F5 y F6 (por separado), solo Windows:** Windows 10 y Windows 11 (macOS/Linux fuera de alcance por decisión del usuario). Este equipo permite probar una sola versión de Windows; la otra queda como checklist.

Comando previsto: `python -m pytest test -q`

## H1 — Reproductor local (2026-12-12)
- **Automáticas:** `.\.venv\Scripts\python.exe -m unittest discover -s test` → 29 tests OK (`test_library.py`, `test_player_smoke.py`, `test_lrc.py`). El smoke usa `QT_QPA_PLATFORM=offscreen` y WAVs generados.
- **Manual (por hacer por el usuario, Windows):**
  1. Ejecutar `dist\MeisPlayer\MeisPlayer.exe` → pestaña **Reproductor** en la barra lateral.
  2. *Añadir carpeta* con MP3/FLAC/OGG/M4A/Opus/WAV → la lista se llena sin congelar la UI.
  3. Doble clic en una pista → suena, se muestra título/artista/portada; probar seek, volumen, siguiente/anterior (anterior tras 3 s reinicia la pista).
  4. Arrastrar archivos de audio sobre la pestaña → se añaden.
  5. Comprobar que los archivos originales no cambian (fecha de modificación).
  6. La pestaña de descargas funciona igual que antes.

## H1+/H2 parcial — UI Reproductor, Persistencia, Letras y Controles Windows (2026-12-12)
- **Automáticas:** `.\.venv\Scripts\python.exe -m unittest discover -s test -v` → 32 tests OK.
- **Manual (por verificar en Windows):**
  1. Pestaña **Reproductor** aparece de segunda (encima de Historial).
  2. **Biblioteca** (Canciones / Álbumes / Artistas) + **Playlists** persisten al cerrar y reabrir la app.
  3. **Letras**: muestra carátula y título arriba, texto sincronizado abajo y fondo con el color mayoritario de la carátula.
  4. **Ventana flotante**: redimensionable desde bordes/esquina, arrastrable y con controles completos.
  5. **Vista previa en barra de tareas**: al pasar el ratón sobre el icono de la barra de tareas aparecen Anterior, Play/Pausa y Siguiente.
  6. **Cerrar con X**: si hay música sonando, la notificación muestra carátula y "Actualmente estás escuchando <título>"; clic derecho en el icono oculto muestra solo Abrir, Anterior, Reproducir/Pausar, Siguiente y Salir.
  7. **Audífonos / teclas multimedia**: pausar/reanudar/cambiar canción con el botón de los audífonos.

## H9 — Panel de letras completo / F6 (2026-12-12)
- **Automáticas:** `.\.venv\Scripts\python.exe -m unittest discover -s test -v` → **36 tests OK** (`test_lyrics_discovery.py` + `test_lrc.py` + `test_player_smoke.py` + `test_library.py`).
- **Manual (por verificar en Windows):**
  1. Reproducir una canción con `.lrc` mejorado (`<mm:ss.xx>`) → las palabras se iluminan en tiempo real y el fondo toma el color mayoritario de la carátula.
  2. Probar `-100ms` / `+100ms` (o teclas `[` / `]`) y **Guardar ajuste** → actualiza `[offset:]` y crea `.lrc.bak`.
  3. Configurar **Carpeta letras** y/o activar **Online (LRCLIB)** (desactivado por defecto) → descarga y cachea localmente.
  4. Arrastrar un `.lrc` sobre la vista de letras o el reproductor → lo carga al instante.

## H6 — Discord Rich Presence / F4 (2026-12-12)
- **Automáticas:** `.\.venv\Scripts\python.exe -m unittest discover -s test -v` → **41 tests OK** (`test_discord_rpc.py` + suite previa).
- **Manual (por verificar en Windows con Discord abierto):**
  1. Abrir Discord y reproducir una canción en Mei's Player → aparece **"Escuchando Mei's Player"** con título, artista, carátula y barra de progreso.
  2. Pausar, hacer seek y cambiar de canción → el estado se actualiza; al cerrar la app se limpia.
  3. En **Configuración → Discord Rich Presence**, probar desactivar, ocultar título y mostrar línea de letra actual.
  4. Con Discord cerrado → la app funciona normal sin errores visibles y conecta sola al abrir Discord.
