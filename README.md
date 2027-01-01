# Mei's Player 6

![Rust](https://img.shields.io/badge/Rust-Tauri_2-orange?logo=rust)
![React](https://img.shields.io/badge/UI-React_+_TypeScript-blue?logo=react)
![License](https://img.shields.io/badge/License-MIT-green)
[![Android Version](https://img.shields.io/badge/Android_Version-GitHub-green?logo=android)](https://github.com/NessunaFiore/MeisPlayer-Android)

**[English](#english) | [Español](#español)**

### 🌐 [meisplayer.pages.dev](https://meisplayer.pages.dev)

> [!IMPORTANT]

> **Español:** [meisplayer.pages.dev](https://meisplayer.pages.dev) es nuestra única página oficial. MeisPlayer es gratis: si alguien te lo vende, no lo compres ni lo instales, porque no es una copia oficial y podría estar modificada. Descárgalo solo desde nuestra página o desde las Releases de NessunaFiore en GitHub.
>
> **English:** [meisplayer.pages.dev](https://meisplayer.pages.dev) is our only official website. MeisPlayer is free: if someone tries to sell it to you, don't buy or install it, because it isn't an official copy and could have been modified. Only download it from our website or from the NessunaFiore Releases on GitHub.

## Capturas / Screenshots


### Modo clásico / Classic mode

| Álbumes / Albums | Canciones / Songs |
| :---: | :---: |
| <img src="docs/screenshots/biblioteca.png" width="420" alt="Biblioteca por álbumes"/> | <img src="docs/screenshots/canciones.png" width="420" alt="Lista de canciones"/> |

| Karaoke | Temas / Themes |
| :---: | :---: |
| <img src="docs/screenshots/karaoke.png" width="420" alt="Karaoke"/> | <img src="docs/screenshots/temas.png" width="420" alt="Temas"/> |

| Ventana flotante / Mini player |
| :---: |
| <img src="docs/screenshots/ventana-flotante.png" width="340" alt="Ventana flotante"/> |

*Las portadas pertenecen a sus autores. La letra del karaoke es un texto de ejemplo. / Cover art belongs to its owners; the karaoke text is a placeholder.*

### Modo vinilo / Vinyl mode

<img src="docs/screenshots/vinilo.png" width="560" alt="Tocadiscos sonando"/>

| Catálogo / Catalog | Cola / Queue |
| :---: | :---: |
| <img src="docs/screenshots/vinilo-catalogo.png" width="420" alt="Catálogo de portadas"/> | <img src="docs/screenshots/vinilo-cola.png" width="420" alt="Cola del tocadiscos"/> |

## English

Open source Windows app that combines a music player for your local library, YouTube Music streaming and a downloader for personal digital preservation. Version 6 is a rewrite in Rust (Tauri 2) and React.

*Also see the mobile port: [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayer-Android)*

### Features
- **Library:** folders or single files; songs, albums, artists and playlists.
- **Streaming:** search and play from YouTube Music, with your own account and profile if you sign in.
- **Downloads:** YouTube links and Spotify playlists, albums and tracks (official API or public no-API mode), with tags, cover art and lyrics.
- **Lyrics and Karaoke:** synced LRC and embedded lyrics, optional LRCLIB search, offset adjustment.
- **Look:** several themes, a turntable "vinyl" mode, a portable "CD" player with 3D jewel cases, translucent floating mini player, player tinted with the cover colour.
- **Windows:** tray icon, taskbar buttons, media keys, notifications, Discord Rich Presence.
- **Updates** from GitHub Releases, inside the app.
- **Languages:** Spanish, English, Portuguese and Italian.

### Install
Download `MeisPlayer-6.x-setup.exe` from [Releases](https://github.com/NessunaFiore/MeisPlayer/releases) and run it. Windows 10/11 x64.

### Errors

What each notice shown by the app means.

**Playing and downloading**

| Message | Meaning | What to do |
| :--- | :--- | :--- |
| Couldn't connect. Check your internet. | YouTube or the needed service couldn't be reached, or took too long. | Check the internet connection and retry. |
| Song not available. Try another version. | The song is private, deleted or not allowed in that country. | Look for another version. |
| YouTube asks you to sign in for this song. | YouTube asks for an account, or the session is no longer valid. | Sign in from Settings. |
| Age-restricted. Sign in to listen. | YouTube only shows that video to an age-verified account. | Sign in or look for another version. |
| YouTube has changed. Update MeisPlayer. | YouTube changed something and the download tool is out of date. | Update MeisPlayer. |
| Couldn't prepare the file. Try again. | The audio was downloaded, but converting or tagging it failed. | Retry and check the free disk space. |
| Not found. It may have been moved or deleted. | The file was moved or deleted, or the content no longer exists. | Add the folder again or download it again. |
| That doesn't work here. Check the link or the file. | The link, file or folder doesn't work for that action. | Check what was pasted or chosen. |
| Something failed. Try again. | It failed for a reason without its own message. | Retry. If it keeps happening, open an issue with the song's name. |

**Copying Spotify playlists**

| Message | Meaning | What to do |
| :--- | :--- | :--- |
| Spotify denied permission. The account that created the app needs Premium, and yours must be in that app's “User Management”. | Spotify refused the account, usually because Premium or permission is missing. | Add the account in "User Management" or use the no-API mode. |
| Spotify did not accept the connection. Disconnect and enter your keys again. | The connection expired or the keys are wrong. | Disconnect and enter the keys again. |
| That playlist is private or no longer exists. | Spotify doesn't allow access to that playlist. | Make it public on Spotify. |
| Can't reach Spotify. Check your internet connection. | Spotify couldn't be reached. | Check the internet connection. |
| Too many requests in a row. Wait a few minutes. | Spotify limited the requests for a while. | Wait a few minutes. |
| Spotify did not respond properly. Try again. | Spotify answered with an error of its own. | Retry later. |

**Account, phone, party and updates**

| Message | Meaning | What to do |
| :--- | :--- | :--- |
| Your session has expired. | Google closed the YouTube Music session. | Sign in again. |
| The phone could not find those songs. | The linked phone couldn't find those songs. | Try with online songs. |
| That code doesn't exist or the party is over. | The party code doesn't exist or the party ended. | Ask for a new one. |
| The connection to the party was lost. | The party was cut off and couldn't be rejoined. | Join again with the code. |
| Could not check. Try again later. | GitHub couldn't be reached. | Retry later or download from Releases. |

### Build from source
Requirements: Node 20+, Rust (stable, MSVC) and Visual Studio Build Tools.

```powershell
npm ci
powershell -ExecutionPolicy Bypass -File scripts/fetch-binaries.ps1
npm run tauri dev
```

Run all checks with `npm run check` and build the installer with `scripts/release.ps1`. Forks should change the repository address in `src-tauri/src/update.rs`.

## Español

Aplicación de código abierto para Windows que une un reproductor de tu biblioteca local, streaming de YouTube Music y un descargador para conservación digital personal. La versión 6 está reescrita en Rust (Tauri 2) y React.

*Versión móvil: [Mei's Player (Android)](https://github.com/NessunaFiore/MeisPlayer-Android)*

### Funciones
- **Biblioteca:** carpetas o archivos sueltos; canciones, álbumes, artistas y listas.
- **Streaming:** busca y escucha en YouTube Music, con tu cuenta y perfil si inicias sesión.
- **Descargas:** enlaces de YouTube y listas, álbumes y canciones de Spotify (API oficial o modo público sin API), con etiquetas, carátula y letra.
- **Letra y Karaoke:** LRC sincronizado y letras incrustadas, búsqueda opcional en LRCLIB, ajuste de sincronía.
- **Apariencia:** varios temas, modo vinilo con tocadiscos, modo CD con walkman y cajas en 3D, ventana flotante translúcida y reproductor teñido con el color de la portada.
- **Windows:** icono de bandeja, botones en la barra de tareas, teclas multimedia, avisos y Discord Rich Presence.
- **Actualizaciones** desde GitHub Releases, dentro de la app.
- **Idiomas:** español, inglés, portugués e italiano.

### Instalación
Descarga `MeisPlayer-6.x-setup.exe` desde [Releases](https://github.com/NessunaFiore/MeisPlayer/releases) y ejecútalo. Windows 10/11 x64.

### Errores

Qué significa cada aviso que puede mostrar la aplicación.

**Al reproducir y descargar**

| Mensaje | Qué significa | Qué hacer |
| :--- | :--- | :--- |
| No se pudo conectar. Revisa tu internet. | No se llegó a YouTube o al servicio que hacía falta, o tardó demasiado. | Revisar internet y reintentar. |
| Canción no disponible. Prueba otra versión. | La canción es privada, fue borrada o no se permite en ese país. | Buscar otra versión. |
| YouTube pide iniciar sesión para esta canción. | YouTube pide una cuenta, o la sesión ya no vale. | Iniciar sesión en Configuración. |
| Restricción de edad. Inicia sesión para oírla. | YouTube solo muestra ese video con una cuenta con la edad verificada. | Iniciar sesión o buscar otra versión. |
| YouTube cambió algo. Actualiza MeisPlayer. | YouTube cambió algo y la herramienta de descarga quedó vieja. | Actualizar MeisPlayer. |
| No se pudo preparar el archivo. Inténtalo de nuevo. | El audio se descargó, pero falló al convertirlo o al ponerle los datos. | Reintentar y revisar el espacio en disco. |
| No se encontró. Puede que se haya movido o borrado. | El archivo se movió o se borró, o el contenido ya no existe. | Volver a añadir la carpeta o descargarlo de nuevo. |
| Eso no funciona aquí. Revisa el enlace o el archivo. | El enlace, el archivo o la carpeta no sirve para esa acción. | Revisar lo que se pegó o eligió. |
| Algo falló. Inténtalo de nuevo. | Falló por un motivo sin mensaje propio. | Reintentar. Si se repite, abrir un issue con el nombre de la canción. |

**Al copiar listas de Spotify**

| Mensaje | Qué significa | Qué hacer |
| :--- | :--- | :--- |
| Spotify no dio permiso. La cuenta que creó la app necesita Premium, y la tuya debe estar en «User Management» de esa app. | Spotify rechazó la cuenta, normalmente porque falta Premium o permiso. | Añadir la cuenta en «User Management» o usar el modo sin API. |
| Spotify no aceptó la conexión. Desconecta y vuelve a poner tus claves. | La conexión caducó o las claves no son correctas. | Desconectar y poner las claves otra vez. |
| Esa lista es privada o ya no existe. | Spotify no deja ver esa lista. | Hacerla pública en Spotify. |
| No hay conexión con Spotify. Revisa tu internet. | No se llegó a Spotify. | Revisar internet. |
| Demasiadas peticiones seguidas. Espera unos minutos. | Spotify limitó las peticiones por un rato. | Esperar unos minutos. |
| Spotify no respondió bien. Inténtalo de nuevo. | Spotify respondió con un error propio. | Reintentar más tarde. |

**Cuenta, teléfono, party y actualizaciones**

| Mensaje | Qué significa | Qué hacer |
| :--- | :--- | :--- |
| La sesión ha caducado. | Google cerró la sesión de YouTube Music. | Iniciar sesión otra vez. |
| El teléfono no encontró esas canciones. | El teléfono vinculado no pudo encontrar esas canciones. | Probar con canciones en línea. |
| Ese código no existe o la party ya terminó. | El código de la party no existe o ya terminó. | Pedir uno nuevo. |
| Se perdió la conexión con la party. | Se cortó la party y no se pudo volver a entrar. | Entrar otra vez con el código. |
| No se pudo comprobar. Inténtalo más tarde. | No se pudo consultar GitHub. | Reintentar más tarde o descargar desde Releases. |

### Compilar desde el código
Necesitas Node 20+, Rust (estable, MSVC) y Visual Studio Build Tools. Los pasos son los de [Build from source](#build-from-source).

### API de Spotify (opcional)
Crea una aplicación en el [panel de Spotify](https://developer.spotify.com/dashboard) e introduce el Client ID y el Client Secret en Configuración. En modo desarrollo, Spotify limita los usuarios autorizados y exige Premium al dueño de las claves.

## Descargo de responsabilidad / Disclaimer
Creado con fines educativos y de conservación personal de música. No está afiliado ni respaldado por Spotify, YouTube o Discord. Quien lo usa es responsable de cumplir los términos de cada plataforma.

*For educational and personal preservation purposes. Not affiliated with or endorsed by Spotify, YouTube or Discord. You are responsible for complying with each platform's terms.*

## Licencia
[MIT](LICENSE). Componentes de terceros en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Agradecimientos
Muchas gracias a Mei, por inspirarme cada día y aportarme la idea para emprender este proyecto, hecho y pensado para ella. Te quiero, te amo y te adoro.
