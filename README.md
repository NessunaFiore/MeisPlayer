# Mei's Player

![Status](https://img.shields.io/badge/Status-Release-brightgreen)
![Python](https://img.shields.io/badge/Python-3.10+-yellow)
<<<<<<< HEAD
![License](https://img.shields.io/badge/License-MIT-green)
![yt-dlp](https://img.shields.io/badge/yt--dlp-API-red)

**[English](#english) | [Español](#español)**

---
s
## English

Mei's Player is an Open Source desktop application designed to help preserve Spotify music in local format (MP3 and M4A) so you can listen to it offline.

**Repository:** [your-repository-link-here]

This project was born from the need to have a personal backup of music, as platforms sometimes remove content suddenly. The application obtains metadata from Spotify through the API or, in no-API mode, from public pages; it searches for the audio on YouTube Music (with a backup system on regular YouTube) and uses the `yt-dlp` repository https://github.com/yt-dlp/yt-dlp to extract and download the audio with its tags and embedded covers.

### Features

* **Search by link or URI:** Paste a playlist, an album, or a song from Spotify. The no-API mode supports public playlists and albums.
* **Spotify reading mode:** Choose between the official API (full pagination) and reading the public page without API. The no-API mode supports public playlists of up to 100 songs and public albums; some cover downloads may fail. Spotify can change that page without notice. If an API search fails, the application may offer to switch to public mode.
* **Full metadata:** Downloads the file with the title, artist, album, year, and cover embedded. In no-API mode, albums use the public album cover and playlists search for covers per song on YouTube Music; if one is not found, the general playlist cover is not used.
* **YouTube downloads:** Searches the title on YouTube Music and only uses its metadata if the duration matches within 6 seconds; otherwise, it keeps the original data and thumbnail from the video.
* **Lyrics:** Automatically searches for and adds the song lyrics (if available), also in YouTube downloads. When the source includes timestamps, it saves an `.lrc` file next to the audio and adds synchronized ID3 lyrics (`SYLT`) in MP3; it also keeps the unsynchronized lyrics tag for better compatibility. In M4A, synchronization is kept in the `.lrc` file.
* **Backup system:** If a song is blocked or restricted on YouTube Music, the program automatically searches for an alternative version on regular YouTube.
* **Resume:** If you close the program, when you try to download again, the system skips songs that already exist and continues where it left off (you must select the same folder where you had started your download).
* **Folder selector:** Allows you to choose the exact location where the music will be saved.
* **Download tracking:** The list automatically centers on the active song and places errors at the beginning when the batch finishes. Batches can be paused or stopped; stopping finishes the active song and allows clearing the list.
* **Interface with side navigation** for songs, failure reports with their reasons, support, themes, API settings, and system information, with a dark plum and pink palette.
* **Multi-language support:** The interface is available in Spanish, English, Portuguese, and Italian.

### Disclaimer

Mei's Player is a tool created for educational purposes and as a tool for digital music preservation.
* The developer of this application is not responsible for the use that users give to the software.
* This project is not affiliated with or endorsed by Spotify or YouTube.
* By using this tool, the user assumes full responsibility for complying with the Terms of Service of the mentioned platforms.

### Known Limitations (Spotify Development Mode)

Due to Spotify's current policies for applications in development mode:
1. **User limit:** The application can only be used by a maximum of 5 users. If you want to invite someone, the API owner must add their email in the Spotify developer dashboard.
2. **Third-party playlists:** The Spotify API does not allow reading playlists created by other users. Only playlists created or saved in your own library can be downloaded.
3. **Premium account:** The owner of the API keys must have an active Spotify Premium account. Users added to the project (step 1) do not need it.

The no-API mode avoids the Spotify Web API but does not guarantee obtaining an entire playlist: it depends on the songs Spotify includes on its public page. It cannot read private playlists and may stop working if the format of that page changes.

### Installation and Usage

#### 1. Download and extract the project
Download the `.exe` file from the **Releases** section.
#### 2. Use it
Use it.

### Acknowledgements

Many thanks to Mei, for inspiring me every day and giving me the idea to start this project, made and thought for her. I love you, I adore you.

---

## Español

Mei's Player es una aplicación de escritorio Open Source diseñada para ayudar a conservar música de Spotify en formato local (MP3 y M4A) para escucharla sin conexión a internet.

**Repositorio:** [tu-enlace-de-repositorio-aqui]
=======
![Licencia](https://img.shields.io/badge/Licencia-MIT-green)
![yt-dlp](https://img.shields.io/badge/yt--dlp-API-red)

Mei's Player es una aplicación de escritorio Open Source diseñada para ayudar a conservar música de Spotify en formato local (MP3 y M4A) para escucharla sin conexión a internet.

**Repositorio:** 
>>>>>>> e54d8833c48e4c42fd9248f9766d44799a0c3908

Este proyecto nació de la necesidad de tener un respaldo personal de la música, ya que las plataformas a veces eliminan contenido de forma repentina. La aplicación obtiene metadatos de Spotify mediante la API o, en modo sin API, desde las páginas públicas; busca el audio en YouTube Music (con un sistema de respaldo en YouTube normal) y usa el repositorio de `yt-dlp` https://github.com/yt-dlp/yt-dlp para extraer y descargar el audio con sus etiquetas y carátulas incrustadas.

### Características

* **Búsqueda por enlace o URI:** Pega una playlist, un álbum o una canción de Spotify. El modo sin API admite playlists y álbumes públicos.
* **Modo de lectura de Spotify:** elige entre la API oficial (paginación completa) y la lectura de la página pública sin API. El modo sin API admite playlists públicas de hasta 100 canciones y álbumes públicos; la descarga de algunas carátulas puede fallar. Spotify puede cambiar esa página sin aviso. Si falla una búsqueda por API, la aplicación puede ofrecer cambiar al modo público.
* **Metadatos completos:** Descarga el archivo con el título, artista, álbum, año y portada incrustados. En modo sin API, los álbumes usan la portada pública del álbum y las playlists buscan carátulas por canción en YouTube Music; si no se encuentra una, no se usa la portada general de la playlist.
* **Descargas desde YouTube:** busca el título en YouTube Music y solo usa sus metadatos si la duración coincide dentro de 6 segundos; si no, conserva los datos y la miniatura originales del video.
* **Letras:** Busca y añade la letra de la canción automáticamente (si está disponible), también en las descargas de YouTube. Cuando la fuente incluye tiempos, guarda un archivo `.lrc` junto al audio y añade letras sincronizadas ID3 (`SYLT`) en MP3; conserva además la etiqueta de letra sin tiempos para mayor compatibilidad. En M4A, la sincronización se conserva en el `.lrc`.
* **Sistema de respaldo:** Si una canción está bloqueada o restringida en YouTube Music, el programa busca automáticamente una versión alternativa en YouTube normal.
* **Reanudación:** Si cierras el programa, al volver a intentar la descarga, el sistema omite las canciones que ya existen y continúa donde se quedó (debes seleccionar la misma carpeta donde ya habías iniciado tu descarga).
* **Selector de carpeta:** Permite elegir la ubicación exacta donde se guardará la música.
* **Seguimiento de descargas:** La lista centra automáticamente la canción activa y coloca los errores al principio al terminar el lote. Se pueden pausar o detener los lotes; detener termina la canción activa y permite limpiar la lista.
* **Interfaz con navegación lateral** para canciones, reportes de fallos con sus motivos, apoyo, temas, configuración de API e información del sistema, con una paleta oscura ciruela y rosa.
* **Soporte multiidioma:** La interfaz está disponible en español, inglés, portugués e italiano.

### Descargo de Responsabilidad

Mei's Player es una herramienta creada con fines educativos y como herramienta para la conservación de música digital.
* El desarrollador de esta aplicación no se hace responsable del uso que los usuarios le den al software.
* Este proyecto no está afiliado ni respaldado por Spotify o YouTube.
* Al usar esta herramienta, el usuario asume toda la responsabilidad de cumplir con los Términos de Servicio de las plataformas mencionadas.

### Limitaciones conocidas (Modo de Desarrollo de Spotify)

Debido a las políticas actuales de Spotify para aplicaciones en modo de desarrollo:
1. **Límite de usuarios:** La aplicación solo puede ser usada por un máximo de 5 usuarios. Si deseas invitar a alguien, el dueño de la API debe agregar su correo en el panel de control de desarrolladores de Spotify.
2. **Playlists de terceros:** La API de Spotify no permite leer playlists creadas por otros usuarios. Solo se pueden descargar playlists creadas o guardadas en la biblioteca propia.
3. **Cuenta Premium:** El dueño de las API keys debe tener una cuenta de Spotify Premium activa. Los usuarios agregados al proyecto (paso 1) no lo necesitan.

El modo sin API evita la Web API de Spotify, pero no garantiza obtener toda una playlist: depende de las canciones que Spotify incluya en su página pública. No puede leer playlists privadas y puede dejar de funcionar si cambia el formato de esa página.

### Instalación y uso

#### 1. Descargar y extraer el proyecto
Descarga el archivo `.exe` desde la sección de **Releases**.
#### 2. Usar
Úsalo.

### Agradecimientos

Muchas gracias a Mei, por inspirarme cada día y aportarme la idea para emprender este proyecto, hecho y pensado para ella. Te quiero, te amo y te adoro.
