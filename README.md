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
- **Look:** several themes, a turntable "vinyl" mode, translucent floating mini player, player tinted with the cover colour.
- **Windows:** tray icon, taskbar buttons, media keys, notifications, Discord Rich Presence.
- **Updates** from GitHub Releases, inside the app.
- **Languages:** Spanish, English, Portuguese and Italian.

### Install
Download `MeisPlayer-6.x-setup.exe` from [Releases](https://github.com/NessunaFiore/MeisPlayer/releases) and run it. Windows 10/11 x64.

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
- **Apariencia:** varios temas, modo vinilo con tocadiscos, ventana flotante translúcida y reproductor teñido con el color de la portada.
- **Windows:** icono de bandeja, botones en la barra de tareas, teclas multimedia, avisos y Discord Rich Presence.
- **Actualizaciones** desde GitHub Releases, dentro de la app.
- **Idiomas:** español, inglés, portugués e italiano.

### Instalación
Descarga `MeisPlayer-6.x-setup.exe` desde [Releases](https://github.com/NessunaFiore/MeisPlayer/releases) y ejecútalo. Windows 10/11 x64.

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
