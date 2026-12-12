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
