# Mei's Player

![Estado](https://img.shields.io/badge/Estado-Release-brightgreen)
![Python](https://img.shields.io/badge/Python-3.10+-yellow)
![Licencia](https://img.shields.io/badge/Licencia-MIT-green)
![yt-dlp API](https://img.shields.io/badge/yt--dlp-API-red)

Mei's Player es una aplicación de escritorio Open Source diseñada para ayudar a conservar música de Spotify en formato local (MP3 y M4A) para escucharla sin conexión a internet.

**Repositorio:** [XannyCookieStar/MeisPlayer](https://github.com/XannyCookieStar/MeisPlayer)

Este proyecto nació de la necesidad de tener un respaldo personal de la música, ya que las plataformas a veces eliminan contenido de forma repentina. La aplicación obtiene metadatos de Spotify mediante la API o, en modo sin API, desde las páginas públicas; busca el audio en YouTube Music (con un sistema de respaldo en YouTube normal) y usa la API de `yt-dlp` para extraer y descargar el audio con sus etiquetas y carátulas incrustadas.

## Características

* Búsqueda por enlace o URI: Pega una playlist, un álbum o una canción de Spotify. El modo sin API admite playlists y álbumes públicos.
* Modo de lectura de Spotify: elige entre la API oficial (paginación completa) y la lectura de la página pública sin API. El modo sin API admite playlists públicas de hasta 100 canciones y álbumes públicos; la descarga de algunas carátulas puede fallar. Spotify puede cambiar esa página sin aviso. Si falla una búsqueda por API, la aplicación puede ofrecer cambiar al modo público.
* Metadatos completos: Descarga el archivo con el título, artista, álbum, año y portada incrustados. En modo sin API, los álbumes usan la portada pública del álbum y las playlists buscan carátulas por canción en YouTube Music; si no se encuentra una, no se usa la portada general de la playlist.
* Descargas desde YouTube: busca el título en YouTube Music y solo usa sus metadatos si la duración coincide dentro de 6 segundos; si no, conserva los datos y la miniatura originales del video.
* Letras: Busca y añade la letra de la canción automáticamente (si está disponible), también en las descargas de YouTube. Cuando la fuente incluye tiempos, guarda un archivo `.lrc` junto al audio y añade letras sincronizadas ID3 (`SYLT`) en MP3; conserva además la etiqueta de letra sin tiempos para mayor compatibilidad. En M4A, la sincronización se conserva en el `.lrc`.
* Sistema de respaldo: Si una canción está bloqueada o restringida en YouTube Music, el programa busca automáticamente una versión alternativa en YouTube normal.
* Reanudación: Si cierras el programa, al volver a intentar la descarga, el sistema omite las canciones que ya existen y continúa donde se quedó (debes seleccionar la misma carpeta donde ya habías iniciado tu descarga).
* Selector de carpeta: Permite elegir la ubicación exacta donde se guardará la música.
* Seguimiento de descargas: La lista centra automáticamente la canción activa y coloca los errores al principio al terminar el lote. Se pueden pausar o detener los lotes; detener termina la canción activa y permite limpiar la lista.
* Interfaz con navegación lateral para canciones, reportes de fallos con sus motivos, apoyo, temas, configuración de API e información del sistema, con una paleta oscura ciruela y rosa.


## Descargo de Responsabilidad

Mei's Player es una herramienta creada con fines educativos y como herramienta para la conservación de música digital.
* El desarrollador de esta aplicación no se hace responsable del uso que los usuarios le den al software.
* Este proyecto no está afiliado ni respaldado por Spotify o YouTube.
* Al usar esta herramienta, el usuario asume toda la responsabilidad de cumplir con los Términos de Servicio de las plataformas mencionadas.

## Limitaciones conocidas (Modo de Desarrollo de Spotify)

Debido a las políticas actuales de Spotify para aplicaciones en modo de desarrollo:
1. Límite de usuarios: La aplicación solo puede ser usada por un máximo de 5 usuarios. Si deseas invitar a alguien, el dueño de la API debe agregar su correo en el panel de control de desarrolladores de Spotify.
2. Playlists de terceros: La API de Spotify no permite leer playlists creadas por otros usuarios. Solo se pueden descargar playlists creadas o guardadas en la biblioteca propia.
3. Cuenta Premium: El dueño de las API keys debe tener una cuenta de Spotify Premium activa. Los usuarios agregados al proyecto (paso 1) no lo necesitan.

El modo sin API evita la Web API de Spotify, pero no garantiza obtener toda una playlist: depende de las canciones que Spotify incluya en su página pública. No puede leer playlists privadas y puede dejar de funcionar si cambia el formato de esa página.

## Instalación y uso

### 1. Descargar y extraer el proyecto
Descarga el archivo `.exe` desde la sección de **Releases** 
### 2. Usar
Usalo

## Agradecimientos

Muchas gracias a Mei, por inspirarme cada día y aportarme la idea para emprender este proyecto, hecho y pensado para ella. Te quiero, te amo y te adoro.