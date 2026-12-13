# Mei's Player (Desktop)

![Python](https://img.shields.io/badge/Python-3.10+-yellow?logo=python)
![PyQt/PySide](https://img.shields.io/badge/UI-PyQt/PySide-green?logo=qt)
![FFmpeg](https://img.shields.io/badge/FFmpeg-FFmpegKit-red)
![License](https://img.shields.io/badge/License-MIT-green)
![yt-dlp](https://img.shields.io/badge/yt--dlp-API-red)
[![Android Version](https://img.shields.io/badge/Android_Version-GitHub-green?logo=android)](https://github.com/NessunaFiore/MeisPlayerAndroid)

**[English](#english) | [Español](#español)**

---

## English

**Mei's Player** is an Open Source desktop application built with **Python**. It combines a **built-in local music player** with a music downloader for digital preservation, letting you organize and play your local library (MP3, FLAC, WAV, OGG, M4A, Opus) or download Spotify playlists, albums, and tracks with full metadata, lyrics, and embedded album art.

*📌 This is the original desktop version. Check out the mobile port: [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayerAndroid)*

---

### Features

* **Search by Link or URI:** Paste Spotify playlist, album, or track links. The no-API mode supports public playlists and albums.
* **Dual Spotify Reading Modes:**
  * **Official API Mode:** Connect with your Spotify Developer account for full pagination.
  * **No-API Scraping Mode:** Extract public playlists (up to 100 tracks) and public albums without requiring a Spotify Developer key. Note: Some cover downloads may fail, and Spotify can change the page format without notice. If an API search fails, the app may offer to switch to public mode.
* **Full Metadata & Cover Embedding:** Downloads the file with Title, Artist, Album, Year, and Cover Art embedded. In no-API mode, albums use the public album cover, and playlists search for covers per song on YouTube Music.
* **YouTube & YouTube Music Audio Extraction:** Searches track audio on YouTube Music and only uses its metadata if the duration matches within 6 seconds. If restricted or blocked, it seamlessly falls back to regular YouTube using the `yt-dlp` repository (https://github.com/yt-dlp/yt-dlp).
* **Synchronized & Unsynchronized Lyrics:** Automatically searches for and adds track lyrics. Generates `.lrc` files alongside the audio and embeds ID3 synchronized lyrics (`SYLT`) in MP3 files, while keeping the unsynchronized lyrics tag for better compatibility. For M4A, synchronization is kept in the `.lrc` file.
* **Batch Downloads & Management:**
  * Select or deselect individual songs or whole batches.
  * **Pause**, **Resume**, and **Stop** batch downloads. The list automatically centers on the active song and places errors at the beginning when the batch finishes.
* **Resume & Session Recovery:** If you close the program, you can resume downloading later. The system skips songs that already exist and continues where it left off (you must select the same folder where you had started your download).
* **Modern Interface:** Side navigation layout featuring a dark plum and pink palette, with tabs for songs, failure reports with reasons, support, themes, API settings, and system information.
* **Built-in Music Player:**
  * Local library persisted in SQLite (`%APPDATA%\MeisPlayer\library.db`), organized by **Songs**, **Albums** (cover grid), and **Artists** (cover grid) with live search and automatic last-track/position resume.
  * Playback controls: Play/Pause, Next/Previous, Seek, Volume, **Shuffle**, **Repeat** (`off` / `all` / `one`), and live **Queue** view.
  * **Dynamic Cover-Color UI:** Smooth fade from the current album cover's dominant color in the player header, and full-window dominant color styling in Lyrics mode.
  * **Synchronized Lyrics & Karaoke:** Custom LRC parser supporting standard & Enhanced LRC (word-by-word karaoke), embedded tags (`SYLT`/`USLT`/Vorbis/MP4), custom lyrics folder, optional **LRCLIB** online lookup (opt-in), live sync offset (`-100ms` / `+100ms` with `.bak` backup), and click-to-seek.
  * **Floating Mini-Player:** Draggable, resizable translucent floating window that remembers its last position and size, with time counter and a 5-line floating synced lyrics mode.
  * **Windows Integration:** Taskbar thumbnail preview controls (Previous / Play-Pause / Next), headphone & media key support, simplified system tray playback menu, and Windows toast notification with album art when minimized to tray.
  * **Discord Rich Presence:** Shows *"Listening to Mei's Player"* with song title, artist, album art, and live progress bar, with a visibility toggle in Settings.
* **Multi-language Support:** The interface and player are available in Spanish, English, Portuguese, and Italian.

---

### App Screenshots

| Home & Search | History | Settings |
| :---: | :---: | :---: |
| <img src="recursos/README IMAGENES/home.png" width="400" alt="Home Screen"/> | <img src="recursos/README IMAGENES/history.png" width="400" alt="History Screen"/> | <img src="recursos/README IMAGENES/settings.png" width="400" alt="Settings Screen"/> |

| Player | Lyrics | Floating Player |
| :---: | :---: | :---: |
| <img src="recursos/README IMAGENES/reproductor.png" width="400" alt="Player Screen"/> | <img src="recursos/README IMAGENES/letras.png" width="400" alt="Lyrics Screen"/> | <img src="recursos/README IMAGENES/ventana flotante.png" width="400" alt="Floating Player"/> |

---

### Tech Stack & Architecture

* **Language:** Python 3.10+
* **UI Framework:** PyQt / PySide (Desktop)
* **Audio & Metadata Processing:** `yt-dlp`, `spotipy`, `ytmusicapi`, `mutagen`
* **Media Conversion & Tagging:** `FFmpeg`
* **Localization:** Custom modular language manager (ES, EN, PT, IT)

---

### Installation & Build Setup

#### Option A: Download EXE (Releases)
1. Go to the **Releases** section on GitHub.
2. Download the latest `.exe` file.
3. Extract and run it.

#### Option B: Build from Source
1. Clone this repository:
   ```bash
   git clone https://github.com/NessunaFiore/MeisPlayer.git
   ```
2. Ensure Python 3.10+ and FFmpeg are installed on your system.
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the application:
   ```bash
   python Main.py
   ```
5. To compile the executable, use the provided `.spec` file:
   ```bash
   pyinstaller MeisPlayer.spec
   ```

---

### Spotify Developer Setup (API Mode)

If you wish to use the official Spotify API:
1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. Create an App and copy your **Client ID** and **Client Secret**.
3. In the app settings on Spotify Developer Dashboard, add a Redirect URI.
4. Enter your Client ID and Client Secret in the **Settings** tab of Mei's Player.

---

### Known Limitations

* **Spotify Development Mode:** Spotify API accounts in Development mode are restricted to 5 authorized user emails and require a Spotify Premium account for the API key owner.
* **Third-party Playlists:** The Spotify API does not allow reading playlists created by other users. Only playlists created or saved in your own library can be downloaded.
* **No-API Mode:** Public scraping relies on public web pages and may be subject to changes by Spotify. It cannot read private playlists.

---

### Disclaimer

Mei's Player is created strictly for **educational and personal digital music preservation purposes**.
* The developer is not responsible for any misuse of this software.
* This application is not affiliated with, sponsored, or endorsed by Spotify or YouTube.
* Users are responsible for complying with the Terms of Service of the respective platforms.

---

### Acknowledgements & Related Projects

* **Android Version:** Check out [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayerAndroid) built with Kotlin and Jetpack Compose.
* Many thanks to Mei, for inspiring me every day and giving me the idea to start this project, made and thought for her. I love you, I adore you.

---

## Español

**Mei's Player** es una aplicación de escritorio Open Source desarrollada con **Python**. Combina un **reproductor de música local integrado** con un descargador diseñado para la conservación de música digital, permitiéndote organizar y reproducir tu biblioteca (MP3, FLAC, WAV, OGG, M4A, Opus) o descargar playlists, álbumes y canciones de Spotify con metadatos completos, letras y portadas incrustadas.

*📌 Esta es la versión original de escritorio. Visita la versión para móviles: [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayerAndroid)*

---

### Características

* **Búsqueda por enlace o URI:** Pega enlaces de playlists, álbumes o canciones de Spotify. El modo sin API admite playlists y álbumes públicos.
* **Doble modo de lectura de Spotify:**
  * **Modo API Oficial:** Conéctate con tu cuenta de desarrollador de Spotify para paginación completa.
  * **Modo Scraping sin API:** Obtén playlists públicas (hasta 100 canciones) y álbumes públicos sin necesidad de registrar llaves de desarrollador. Nota: La descarga de algunas carátulas puede fallar y Spotify puede cambiar la página sin aviso. Si falla una búsqueda por API, la aplicación puede ofrecer cambiar al modo público.
* **Metadatos completos y portadas incrustadas:** Descarga el archivo con título, artista, álbum, año y portada incrustados. En modo sin API, los álbumes usan la portada pública y las playlists buscan carátulas por canción en YouTube Music.
* **Extracción de audio desde YouTube y YouTube Music:** Busca el audio en YouTube Music y solo usa sus metadatos si la duración coincide dentro de 6 segundos. Si está bloqueada, busca una alternativa en YouTube normal usando `yt-dlp`.
* **Letras sincronizadas y no sincronizadas:** Busca y añade la letra automáticamente. Guarda un archivo `.lrc` junto al audio y añade letras sincronizadas ID3 (`SYLT`) en MP3, conservando la etiqueta sin tiempos. En M4A, la sincronización se conserva en el `.lrc`.
* **Descarga masiva y control de lotes:**
  * Selecciona o deselecciona canciones individuales o lotes completos.
  * Controles de descarga: **Pausar**, **Reanudar** y **Detener**. La lista centra automáticamente la canción activa y coloca los errores al principio al terminar el lote.
* **Reanudación:** Si cierras el programa, al volver a descargar, el sistema omite las canciones existentes y continúa donde se quedó (debes seleccionar la misma carpeta).
* **Interfaz moderna:** Navegación lateral con paleta oscura ciruela y rosa. Incluye pestañas para canciones, reportes de fallos con motivos, apoyo, temas, configuración de API e información del sistema.
* **Reproductor de música integrado:**
  * Biblioteca local persistente en SQLite (`%APPDATA%\MeisPlayer\library.db`), organizada por **Canciones**, **Álbumes** (cuadrícula de portadas) y **Artistas** (cuadrícula de portadas), con buscador en tiempo real y recuperación automática de la última reproducción.
  * Controles completos: Play/Pausa, Anterior/Siguiente, barra de progreso con seek, volumen, **Aleatorio**, **Repetir** (`off` / `all` / `one`) y vista de **Cola** en vivo.
  * **Interfaz dinámica por carátula:** desvanecimiento suave con el color mayoritario de la portada en el reproductor, y tema completo en la vista de letras.
  * **Letras sincronizadas y Karaoke:** parser LRC propio compatible con LRC estándar y mejorado (karaoke palabra por palabra), etiquetas incrustadas (`SYLT`/`USLT`/Vorbis/MP4), carpeta de letras opcional, búsqueda online opcional en **LRCLIB** (desactivada por defecto), ajuste de sincronía en vivo (`-100ms` / `+100ms` con copia `.bak`) y clic para saltar en la canción.
  * **Ventana flotante (Mini-Player):** ventana translúcida, arrastrable y redimensionable que recuerda su última posición y tamaño, con temporizador y modo de letra sincronizada flotante de 5 líneas.
  * **Integración nativa con Windows:** botones de reproducción en la vista previa de la barra de tareas, soporte para teclas multimedia y audífonos, menú simplificado en el icono de bandeja y notificación con carátula al minimizar.
  * **Discord Rich Presence:** muestra *"Escuchando Mei's Player"* con título, artista, carátula y barra de tiempo, con interruptor de visibilidad en Configuración.
* **Soporte multiidioma:** La interfaz y el reproductor están disponibles en español, inglés, portugués e italiano.

---

### Capturas de Pantalla

| Inicio | Historial | Configuración |
| :---: | :---: | :---: |
| <img src="recursos/README IMAGENES/home.png" width="400" alt="Pantalla de Inicio"/> | <img src="recursos/README IMAGENES/history.png" width="400" alt="Historial"/> | <img src="recursos/README IMAGENES/settings.png" width="400" alt="Configuración"/> |

| Reproductor | Letras | Ventana Flotante |
| :---: | :---: | :---: |
| <img src="recursos/README IMAGENES/reproductor.png" width="400" alt="Reproductor"/> | <img src="recursos/README IMAGENES/letras.png" width="400" alt="Letras"/> | <img src="recursos/README IMAGENES/ventana flotante.png" width="400" alt="Ventana Flotante"/> |

---

### Arquitectura y Tecnologías

* **Lenguaje:** Python 3.10+
* **Interfaz de Usuario:** PyQt / PySide (Escritorio)
* **Procesamiento de Audio y Metadatos:** `yt-dlp`, `spotipy`, `ytmusicapi`, `mutagen`
* **Conversión de Medios y Etiquetas:** `FFmpeg`
* **Localización:** Gestor de idiomas modular personalizado (ES, EN, PT, IT)

---

### Instalación y Compilación

#### Opción A: Descargar EXE (Sección Releases)
1. Ve a la sección de **Releases** en GitHub.
2. Descarga el archivo `.exe` más reciente.
3. Extráelo y ejecútalo.

#### Opción B: Compilar desde el Código Fuente
1. Clona este repositorio:
   ```bash
   git clone https://github.com/NessunaFiore/MeisPlayer.git
   ```
2. Asegúrate de tener Python 3.10+ y FFmpeg instalados en tu sistema.
3. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```
4. Ejecuta la aplicación:
   ```bash
   python Main.py
   ```
5. Para compilar el ejecutable, usa el archivo `.spec` provisto:
   ```bash
   pyinstaller MeisPlayer.spec
   ```

---

### Configuración de API de Spotify (Modo API)

Si deseas utilizar la API oficial de Spotify:
1. Ingresa al [Panel de Desarrolladores de Spotify](https://developer.spotify.com/dashboard).
2. Crea una aplicación y copia tu **Client ID** y **Client Secret**.
3. En la configuración de la app en Spotify Dashboard, agrega una URI de Redirección.
4. Introduce tu Client ID y Client Secret en la pestaña **Ajustes** de Mei's Player.

---

### Limitaciones Conocidas

* **Modo Desarrollo de Spotify:** Las cuentas en modo desarrollo están limitadas por Spotify a un máximo de 5 correos de usuario autorizados y requieren una cuenta Spotify Premium para el dueño de las API keys.
* **Playlists de terceros:** La API de Spotify no permite leer playlists creadas por otros usuarios. Solo se pueden descargar playlists creadas o guardadas en tu propia biblioteca.
* **Modo sin API:** La lectura pública depende del formato web de Spotify y puede verse afectada si Spotify modifica dichas páginas. No puede leer playlists privadas.

---

### Descargo de Responsabilidad

Mei's Player ha sido creado únicamente con **fines educativos y de conservación personal de música digital**.
* El desarrollador no se hace responsable del uso indebido que se le dé a este software.
* Esta aplicación no está afiliada, patrocinada ni respaldada por Spotify o YouTube.
* El usuario asume la responsabilidad total de cumplir con los Términos de Servicio de cada plataforma.

---

### Agradecimientos y Proyectos Relacionados

* **Versión Android:** Visita [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayerAndroid) desarrollada con Kotlin y Jetpack Compose.
* Muchas gracias a Mei, por inspirarme cada día y aportarme la idea para emprender este proyecto, hecho y pensado para ella. Te quiero, te amo y te adoro.