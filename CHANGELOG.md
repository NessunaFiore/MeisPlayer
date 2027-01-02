# Cambios

## 7.0.1
- Tema CD: la caja se gira hacia los lados arrastrándola, con un poco de inclinación. Con el costado a la vista, pulsar el borde la abre; dentro, pulsar el disco lo saca para verlo por los dos lados. La ventana se ensancha mientras está abierta.
- Tema CD: el disco tiene el centro transparente con sus anillos, la banda de espejo y los reflejos de color de un disco real por detrás. La contraportada es la portada difuminada, más o menos marcada según lo que permita leer los textos.
- Temas CD y Vinilo: volver, minimizar y cerrar quedan dentro del walkman y del tocadiscos.
- Temas CD y Vinilo, y ventana flotante: un clic muy rápido en el fondo ya no deja la ventana sin poder moverse hasta reiniciar. El arrastre es propio (`app/drag.rs`, `windowDrag.ts`) y las zonas se marcan con `data-drag`.
- Temas CD y Vinilo: al abrirlos siguen con la canción descargada que sonaba, en su punto y con su cola. Antes empezaban siempre en la última descarga.
- Tema CD: al cambiar de modo ya no sale un mensaje; se lee en la pantalla. En aleatorio, al acabar las canciones del disco se pone otro al azar.
- Vinculación: al dar play a lo que el teléfono dejó en pausa, se ve cargando y, si el teléfono no contesta en 2,5 s, sigue aquí con lo último que se sabía. Antes los clics no hacían nada durante 15 s o más (`link/bring.rs`). Lo que se pausa desde aquí sigue en el teléfono al reanudarlo durante 3 horas; si se pausa en el propio teléfono, sigue aquí. Pasar de canción en pausa desde el otro dispositivo la cambia en los dos sin que empiece a sonar.
- Temas CD y Vinilo: se abren siempre con su tamaño. Tras ocultar la caja del CD, Vinilo salía cortado, sin sus botones (`app/window.rs`, `useWindowSize.ts`).
- Temas CD y Vinilo: avisan si no hay canciones descargadas o si falla un archivo, y la biblioteca se actualiza sola al terminar de revisar las carpetas. «Mis discos» ya no se detiene con bibliotecas muy grandes.
- Temas CD y Vinilo: la lista «Sin conexión» aparece entre las listas y sus canciones ya no se quitan de la cola. Siguen sin usar internet: sus portadas se guardan con la vista normal (`library/web_covers.rs`).
- Servidor: el puente por internet acepta todos los identificadores de PC. Rechazaba los que llevan «/» o «+», cerca del 32 %, y salía «Sin conexión». No hace falta actualizar las apps.
- Tus equipos: listas, favoritos, historial, algunos ajustes y por dónde iba la música se mantienen iguales entre PC y teléfonos aunque los demás estén apagados, con un buzón cifrado (`src-tauri/src/sync/`, `party-server/src/vault.js`). Se activa en Configuración. Necesita el servidor nuevo desplegado. Hecho por Luis Perez.
- «Playlists» en lugar de «Listas» en toda la app, igual que en Android.

## 7.0.0
- Nuevo tema CD: un walkman con pantalla, cinco colores y la caja del disco en 3D. Al cambiar de canción la caja se abre y sale el disco. Tocar la portada la gira: detrás están las canciones del disco, la cola, la biblioteca y la letra, con el color de la portada. Las listas son discos grabados en casa. La caja se puede ocultar.
- Al abrir la app tras actualizarla sale una ventana con las novedades, una sola vez.
- Vinilo: volver, minimizar y cerrar quedan encima del tocadiscos, y los botones van impresos en él, sin recuadros. Ya no hay velocidad del disco.
- Explorar, Buscar y la página del artista: canciones, álbumes, playlists y artistas se distinguen por su forma: un disco asoma tras los álbumes, las playlists son portadas apiladas y los artistas van en redondo. El disco toma el color de la portada.
- «Dispositivos» y «Party» se leen en todos los temas: ya no heredan el texto blanco de la barra del reproductor. En los temas claros, los botones activos y el volumen de la barra también se distinguen.
- Si el teléfono se queda sin internet, a los 15 segundos deja de llevar la música y el equipo vuelve a reproducir lo suyo. Antes seguía saliendo «En pausa» y no se podía usar.
- La música sigue donde se pulsa reproducir: si está en pausa en el teléfono, al reproducir aquí continúa en este equipo, en la misma canción y el mismo punto, sin abrir «Dispositivos». Lo que se elige con el teléfono en pausa también suena aquí, y si el teléfono se desconecta en pausa se conserva lo que tenía puesto.
- Configuración: «Temas personalizados» es un desplegable.
- Los temas personalizados solo reproducen la biblioteca descargada y no usan internet, salvo para la letra y Discord. Party, vinculación y actualizaciones quedan apagadas hasta volver a la vista normal.

## 6.4.1
- Un solo reproductor entre dispositivos vinculados: la barra, la ventana flotante, la cola y la letra muestran lo que suena en el teléfono, con su tiempo, y lo controlan. Lo que se elige en cualquiera de los dos suena donde está la música; si empieza en los dos, solo sigue uno.
- «Dispositivos» solo muestra dónde suena la música: el reproductor de la app ya controla la del teléfono.
- Ventana flotante: el volumen se abre hacia la derecha y el corazón pasa arriba, con lo que reproducir queda en el centro.
- Al pasar la música, la primera canción suena en cuanto se encuentra y las demás se añaden detrás.
- Descargas: lo que se pide mientras se detiene la descarga también baja, y una canción que no se pudo guardar queda fallida en vez de «descargando».
- Biblioteca: si una subcarpeta no se puede leer, sus canciones se conservan. El escaneo avisa siempre que termina, aunque falle.

## 6.4.0
- Vinculación híbrida (LAN + Online): si el teléfono y la PC están en redes distintas o bloqueados por el cortafuegos, el vínculo y el emparejamiento por código usan automáticamente un puente WebSocket cifrado de extremo a extremo en `party-server` (sin exponer datos al servidor).
- Listas sincronizadas: con un teléfono vinculado, Favoritos y las listas guardadas se mantienen iguales en los dos, también al quitar canciones, renombrar o borrar una lista. Lo cambiado sin conexión se iguala al volver a conectarse. Solo viajan los datos de las canciones; los archivos de música no se tocan.
- Sincronización de cola mejorada: el control remoto entre dispositivos añade quitar canciones de la cola (`Remove`), aleatorio (`Shuffle`) y repetir (`Repeat`); la party local se resincroniza al instante al volver a la pestaña.
- Party online: recomendaciones conjuntas automáticas al llegar a la última canción, mezclando semillas anónimas de los participantes con la app para que la música no se corte.
- Reproducción: salto automático a la siguiente canción si una pista falla (hasta 3 saltos seguidos; no salta en pausa, con repetir una ni en party online).
- Ventanas: si la ventana principal o la flotante quedaron en un segundo monitor desconectado, se recuperan automáticamente en la pantalla activa.
- Easter egg de Foxy: animación transparente sincronizada exactamente con el grito y cubierta por prueba unitaria.
- Limpieza interna: renombrado del identificador público de Discord (`app_public_client_id`) y eliminada la carpeta obsoleta `recursos/NO TOCAR/`.

## 6.3.4
- Spotify: botón «Abrir el panel de Spotify» habilitado; las playlists de Spotify se importan directamente desde Ajustes (una a una o en cola con «Importar todas», conservando su portada y bloqueando cargas paralelas) y en Biblioteca aparecen solo las listas ya listas para abrir y reproducir sin duplicarse en «Guardadas».
- Biblioteca: las listas «De tu cuenta» se abren dentro de Biblioteca con carga progresiva por bloques para listas enormes (1.400+ pistas); las playlists, álbumes y artistas muestran encabezado visual con portada y confirmación antes de eliminar una lista.
- Panel lateral y letras: el color predominante de la portada cubre todo el cuerpo del panel lateral de borde a borde debajo de la barra superior (`Cola | Letra`), y las canciones buscan su letra automáticamente al sonar.
- Ventana flotante: ancho bloqueado y alto adaptable para ver la cola de reproducción o ajustar dinámicamente las líneas de letra al estirarla hacia abajo.
- Cola de reproducción: ahora también se pueden quitar canciones de las recomendaciones pendientes (con el botón `×` o clic derecho → «Quitar»).

## 6.3.3
- Biblioteca → Playlists: nueva lista dinámica «Sin conexión» que se actualiza automáticamente con las canciones en línea guardadas al 100 % en la caché local de audio.
- Spotify: al tocar una playlist ya importada se abre directamente sin volver a importarla (clic derecho para sincronizar); las canciones que no se encuentren en YouTube Music quedan registradas en Descargas → Historial (Fallidas).
- Vínculo con Android (Wrapped): sincronización trimestral (Q1–Q3) y anual de escuchas de PC por Wi-Fi, con aviso discreto en Explorar para cada temporada.
- Instalador de Windows: se oculta el botón «Cancelar» en las pantallas donde Windows/NSIS lo deshabilita (instalando y pantalla final) para evitar mostrar un botón inactivo.

## 6.3.2
- Vínculo con Android: al conectarse por la misma red Wi-Fi, la PC sincroniza automáticamente sus escuchas anuales con el teléfono para alimentar Wrapped sin duplicar reproducciones.
- Explorar: aviso discreto cuando hay un teléfono vinculado y Wrapped está disponible, con botón directo para abrirlo en el teléfono.

## 6.3.1
- Vinilo: se corrige el bloqueo al abrir y cerrar «Canciones» rápidamente sin «Mis discos» abierto, manteniendo su animación original de despliegue y pliegue y evitando que la hoja quede atrapada abajo.
- Vinilo: restringido exclusivamente a la biblioteca local y posicionado automáticamente en la última canción descargada al activar el tema.
- Explorar y Biblioteca conservan el estado de búsqueda y navegación al cambiar de pestaña; Explorar incluye historial de búsquedas recientes al volver a pulsar el buscador.
- Explorar: los álbumes y singles muestran siempre sus canciones en lista con recomendaciones debajo.
- Biblioteca y descargas: los álbumes con colaboradores o sufijos temáticos de YouTube (`- Tema`, `- Topic`, etc.) se unifican automáticamente sin necesidad de volver a descargarlos.
- Acerca de: se intercambian las posiciones de la sección de MeisPlayer y la tarjeta de la versión de Android.

## 6.2.4
- Spotify: las claves se guardan y se conectan en un solo paso, con un tutorial nuevo; una vez conectada la cuenta, solo queda desconectar.
- Spotify: cada fallo dice su motivo (Premium o permiso, conexión, lista privada, demasiadas peticiones) y ofrece probar sin claves.
- El modo sin claves avisa de su límite de 100 canciones por lista.
- Al descargar una lista, también se crea en tu biblioteca y se va llenando con lo descargado.
- Una canción ya descargada suena desde su archivo, sin conexión.

## 6.2.3
- Ventana flotante: el volumen está junto a la letra y ya no tapa el botón de aleatorio, y siempre se abre en su tamaño mínimo, con todos los botones completos.
- El menú de la ventana flotante se puede desplazar para llegar a todas sus opciones.
- El icono de reproducir se ve centrado en su botón.

## 6.2.2
- La cola y la party muestran siempre lo mismo, en el mismo orden, y el panel de la party se cierra al pulsar fuera.
- Lo que añades a la cola suena a continuación, también en las parties.
- Se puede añadir una lista, un álbum o una mezcla entera a la cola, con su botón o con clic derecho.
- Un solo clic reproduce una canción de cualquier lista, y el botón de la portada reproduce la lista entera sin abrirla.
- Un corazón en cada canción de las listas y junto a repetir la pone o la quita de favoritos.
- Al arrastrar una canción de la cola, la canción va con el puntero y la lista se desplaza con ella.
- Descargar una canción o una lista empieza al momento si ya elegiste carpeta; la primera vez abre Descargas.
- Las listas se descargan con su botón o con clic derecho, y la canción que suena, con clic derecho en el reproductor o en la cola.
- En Descargas, una canción terminada queda siempre como completada y sin marcar, y lo que añades, también desde un enlace, se pone encima.
- Un mensaje avisa al terminar una descarga y dice qué canción falló y por qué.
- La carpeta donde descargas se añade sola a la biblioteca, y cada canción aparece ahí al terminar.
- El modo y las claves de Spotify están ahora en Configuración, y el botón de Ko-fi lleva su taza.

## 6.2.1
- Explorar empieza por «Tus artistas»: los que más escuchas y los de tu biblioteca, también con la cuenta iniciada.
- Las fotos de artista salen en Explorar, se buscan también para los que escuchas en línea y ya no se quedan sin imagen si una falla.
- Party online: la duración de la canción ya no se queda en 0:00.

## 6.2.0
- Vincular con MeisPlayer de Android por la red Wi-Fi, sin servidores: ver y controlar lo que suena en el otro dispositivo y pasar la música de uno a otro. Se vincula una vez, escaneando un QR o con un código, en Configuración > Vincular con el teléfono.
- Party en casa: los invitados escanean un QR y, desde una página web en la misma red Wi-Fi, ven qué suena, buscan, agregan, ordenan y quitan canciones.
- Party online: una cola compartida entre personas con MeisPlayer, en PC o Android, cada una en su casa. Suena en todos a la vez o en un solo dispositivo, y se ve quién puso cada canción.
- Opción para guardar lo que escuchas en el historial de tu cuenta de YouTube Music.
- Las actualizaciones se instalan solas, sin la ventana del instalador, y la app se vuelve a abrir.
- La sesión de YouTube se renueva sola en segundo plano y recuerda el último perfil. Se apaga en Configuración.

## 6.1.5
- Streaming: el audio se pide directamente a YouTube y se reutiliza el acceso que funciona; yt-dlp queda de respaldo. Una canción nueva empieza mucho antes.
- La cola ya no se corta: al sonar la última canción se añaden 30 parecidas, también en la radio y en las listas de Explorar. Se apaga en Configuración > Streaming.

## 6.1.4
- Biblioteca > Artistas: la foto de cada artista se busca sola en YouTube Music, se guarda y se renueva cada 3 meses.

## 6.1.3
- Streaming: el primer trozo de audio es de 3 MB para empezar antes, y la ficha de yt-dlp se pide solo con los campos necesarios.

## 6.1.2
- La cola muestra primero la canción que suena y luego las que siguen, también en aleatorio.
- Clic derecho sin el menú del navegador; las canciones de streaming se pueden descargar y compartir.
- Biblioteca > Listas: trae tus listas de Spotify y escúchalas desde YouTube Music.
- Ecualizador de 5 bandas con preajustes en el reproductor.
- Vinilo: perillas de volumen y de velocidad de giro, rótulos legibles y botones separados del borde.
- Vinilo: el interruptor OFF/ON pinta el disco del color de la portada.
- Vinilo: el catálogo se recoge con animación y la pestaña Letra muestra solo el texto sobre la hoja.

## 6.1.0
- Biblioteca: número de canciones, filas numeradas, orden y botones de reproducir y aleatorio.
- Barra de progreso al añadir carpetas y botón de reproducción animado mientras carga.
- Vinilo: la hoja de la cola se guarda con animación y la numeración ya no se corta.
- Configuración: actualizar MeisPlayer y yt-dlp.
- Con una carpeta añadida dentro de otra, ya no se releen todas las canciones en cada revisión.
- Sin apartado "Buscar": el buscador de arriba está solo en Explorar y busca en streaming.
- Carpetas: más formatos (m4b, oga, webm, mka, ape, wv, alac y otros), una portada dañada ya no descarta la canción y se avisa de los archivos ilegibles.
- El actualizador solo necesita el .exe en la publicación (sin `latest.json` ni firma).

## 6.0.0

### Actualizador y últimos detalles
- Actualización firmada desde GitHub Releases ("Acerca de"), con aviso al abrir.
- La barra inferior empieza tras el menú lateral y es más baja.
- La foto de perfil abre "Renovar sesión" y "Cerrar sesión"; portada en el panel de letra.
- Karaoke sin barra de reproducción, buscador ni iconos (solo el perfil).
- Aviso al cerrar la ventana: sigue en segundo plano, como en la versión 5.

### Ajustes tras la prueba
- Ventana flotante translúcida; volumen en barra vertical al pasar por el icono; en modo letra muestra solo la letra.
- "Reproduciendo ahora" pasa a ser "Karaoke": portada grande y letra.
- Vuelve el corazón de Configuración (easter egg de Foxy, a pantalla completa y al ritmo del audio).
- Un solo tocadiscos en el selector; letra sin numeración.
- Corregido: los temas Claro, Negro Noche, SweetCoffee, Blancos y Vinilo no se cargaban.

### Fase 8: cierre
- Se traen de la versión 5 el idioma, la carpeta, el formato y las claves de Spotify (cifradas), y se ofrece desinstalarla.
- "Cerrar" del menú sale del todo. Aviso de licencias de terceros y `scripts/release.ps1`.

### Fase 7: Windows y Discord
- Teclas multimedia y panel de Windows, botones en la barra de tareas, bandeja, avisos, inicio con Windows.
- Presencia "Escuchando" en Discord (desactivada de serie) y transparencia con intensidad.

### Fase 6: letras y ventana flotante
- Letra sincronizada (.lrc, incrustada o de LRCLIB), ajuste de sincronía con copia .bak, pantalla completa.
- Ventana flotante siempre encima, que recuerda posición y tamaño.
- El reproductor va arriba en Biblioteca y toma el color de la portada; portadas en alta resolución; foto de perfil de YouTube; el vinilo gira al sonar.

### Fase 5: descargas
- Enlaces y URI de Spotify (canción, álbum, lista), sin claves o con la API oficial; enlaces de YouTube (vídeo o lista).
- La portada de cada canción se ve antes de descargar.
- MP3 o M4A con título, artista, álbum, año y portada; letra incrustada y archivo .lrc opcionales.
- Pausar, reanudar, parar tras la canción actual y continuar al reabrir; no se repiten archivos existentes.
- Búsqueda web, historial con filtros (incluye el de la versión 5), reportes de fallos y actualización de yt-dlp.
- Vinilo: un álbum completo o una lista con foto muestra una sola carátula, con animación al pasar a la pila; pestaña Listas en la hoja interior.

### Fase 4: biblioteca
- Añadir carpetas completas, con subcarpetas; canciones, álbumes, artistas y búsqueda.
- Listas propias y Favoritos: crear, renombrar, portada, reordenar y exportar con portadas.
- Importación automática de la biblioteca, las listas y la cola de la versión 5.
- Apariencia Vinilo (Temas personalizados): el tocadiscos de v5 como ventana propia, con catálogo y sonido de aguja.
- Elegir el perfil de YouTube y saludo con su nombre.
- El audio remoto se prepara al pasar el ratón por una canción.
- Temas: "Negro Noche" sustituye a Oscuro, AMOLED y Escala de negros; "Pink Tulip" y "SweetCoffee".

### Fase 3: cuenta y Explorar
- Inicio de sesión en ventana propia; alternativas: cookies del navegador, archivo cookies.txt o la sesión de la versión 5. Las cookies se guardan cifradas con DPAPI.
- Explorar con el Inicio de tu cuenta; sin cuenta, "Escuchar de nuevo", mezclas y artistas a partir del historial local, más novedades, tendencias y estados de ánimo.
- Álbumes, artistas, listas y estados de ánimo navegables; radio desde cualquier canción.
- Listas de la cuenta importables, visibles en Biblioteca.
- Historial de escucha desactivable y borrable.
- Canciones con restricción de edad: se reintentan con la sesión.

### Fase 2: reproductor, cola y proxy
- Cola en Rust: reproducir ahora o a continuación, añadir, quitar, reordenar, saltar, vaciar, aleatorio sin repeticiones y repetir todo o una. Se restaura al reabrir.
- Controles: reproducir y pausar, anterior (reinicia pasados 3 s), siguiente, salto, volumen y silencio; avance automático y siguiente pista adelantada.
- Búsqueda real de canciones en YouTube Music, con duración antes de reproducir y menú contextual.
- Archivos locales MP3, FLAC, WAV, OGG, Opus y M4A (ALAC, WMA y AIFF se convierten a FLAC).
- Proxy local con Range, renovación de enlaces caducados, reintentos y caché LRU configurable de 100 MB a 2 GB.
- Fuentes de respaldo: YouTube Music y YouTube, emparejadas por título y duración.
- yt-dlp 2026.12.12 y Deno 2.9.9 incluidos como sidecars.

### Fase 1: esqueleto, diseño y layout
- Aplicación Tauri 2 con React y TypeScript estricto.
- Temas: Rosa tulipán, claro, oscuro, AMOLED, Café dulce, escalas de blancos y negros y personalizado; se aplican en caliente. Fuente Segoe UI o Minecraft.
- Barra lateral, barra superior, panel de cola y letra, barra de reproducción y vistas principales con datos de ejemplo y estados de carga, vacío y error.
- Ajustes persistentes en SQLite, registro rotativo con redacción, instancia única, idioma en el primer arranque (ES, EN, PT, IT) y Acerca de.
- FFmpeg 9.1 LGPL shared empaquetado como sidecar, con diagnóstico en Configuración.
