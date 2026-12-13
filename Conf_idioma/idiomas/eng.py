TEXTOS_ENG = {
    # --- Language selection ---
    "seleccion_titulo": "Select your language",
    "seleccion_descripcion": (
        "Choose the language you want to use Mei's Player in. "
        "You can change it later from the settings."
    ),
    "seleccion_espanol": "Español",
    "seleccion_ingles": "English",
    "seleccion_continuar": "Continue",

    # --- Settings window (ConfigApp) ---
    "config_titulo": "Initial setup - Mei's Player",
    "config_bienvenida": "Welcome to Mei's Player!",
    "config_descripcion": (
        "API Mode requires your keys and lets you read complete playlists. "
        "No-API Mode doesn't need them; it reads public playlists of up to "
        "100 songs and public albums."
    ),
    "config_modo_label": "Spotify reading mode:",
    "config_modo_api": "API Mode",
    "config_modo_sin_api": "No-API Mode",
    "config_api_descripcion_api": (
        "API Mode requires your Spotify credentials."
    ),
    "config_api_descripcion_sin_api": (
        "No-API Mode supports public playlists of up to 100 songs and "
        "public albums; some covers may fail to download."
    ),
    "config_client_id": "Client ID:",
    "config_client_secret": "Client Secret:",
    "config_ver_tutorial": "View tutorial",
    "config_guardar": "Save and continue",
    "config_campos_vacios_titulo": "Empty fields",
    "config_campos_vacios_msg": "Please enter both keys.",
    "config_error_titulo": "Error",
    "config_error_guardar": "Could not save the configuration: {error}",
    "config_guardado_titulo": "Configuration saved",
    "config_guardado_msg_api": (
        "The keys and the Spotify mode were saved successfully."
    ),
    "config_guardado_msg_sin_api": (
        "The no-API reading mode was saved successfully."
    ),

    # --- API Keys tutorial ---
    "tutorial_titulo": "Tutorial: How to get your API Keys",
    "tutorial_modos_titulo": "Difference between modes",
    "tutorial_modos_texto": (
        "API Mode: requires your keys and lets you read complete playlists.\n"
        "No-API Mode: doesn't require keys; supports public playlists of up "
        "to 100 songs and public albums. Some covers may fail to download."
    ),
    "tutorial_antes_titulo": "Before you start",
    "tutorial_antes_texto": (
        "This tutorial is only needed if you chose API Mode. If you chose "
        "No-API Mode, you don't need API Keys: close this tutorial and "
        "click «Save and continue»."
    ),
    "tutorial_paso1_titulo": "1. Go to the Spotify Developer Dashboard",
    "tutorial_paso1_texto": (
        "Log in with your Spotify account and click 'Create app'."
    ),
    "tutorial_paso1_link": "Spotify Developer Dashboard",
    "tutorial_paso2_titulo": "2. Configure your app",
    "tutorial_paso2_texto": (
        "Fill in the details. In 'Redirect URIs' put exactly: "
        "http://127.0.0.1:8080/callback\nClick 'Save' and then copy your "
        "Client ID and Client Secret."
    ),
    "tutorial_paso3_titulo": "3. Paste your keys here",
    "tutorial_paso3_texto": (
        "Come back to this window and paste the Client ID and Client Secret "
        "in the corresponding fields."
    ),
    "tutorial_imagen_no_encontrada": "[Image not found: {nombre}]",
    "tutorial_cerrar": "Close tutorial",

    # --- About ---
    "acerca_titulo": "About Mei's Player",
    "acerca_descripcion": (
        "Desktop application to manage music searches and downloads."
    ),
    "acerca_sistema_titulo": "System information",

    # --- Main window: buttons and labels ---
    "app_titulo": "Mei's Player",
    "btn_buscar": "Search",
    "btn_limpiar": "Clear",
    "btn_descargar": "Download",
    "btn_pausar": "Pause",
    "btn_reanudar": "Resume",
    "btn_detener": "Stop",
    "btn_deteniendo": "Stopping...",
    "btn_seleccionar_todo": "Select all",
    "lbl_lista_count_uno": "{n} song",
    "lbl_lista_count_varias": "{n} songs",

    # --- Main window: statuses ---
    "estado_buscando_yt": "Fetching metadata from YouTube...",
    "estado_leyendo_playlist": "Reading the public Spotify playlist...",
    "estado_buscando_spotify": "Searching songs on Spotify...",
    "estado_buscando_portadas": "Fetching covers: {actual}/{total}",
    "estado_cargando_portadas": "Loading covers: {actual}/{total}",
    "estado_preparando_portadas": "Preparing covers from the previous search...",
    "estado_cache_cargada": (
        "Loaded {n} songs from the previous search."
    ),
    "estado_cache_error": "Could not prepare the previous search: {error}",
    "estado_cache_lectura_error": "Error loading cache: {error}",
    "estado_sin_canciones": "No songs found.",
    "estado_playlist_publica": (
        "Loaded {n} songs from public Spotify."
    ),
    "estado_nuevas_canciones": (
        "Loaded {n} new songs. Total: {total}"
    ),
    "estado_error_busqueda": "Search error: {error}",
    "estado_descarga_detenida": "Download stopped.",
    "estado_proceso_finalizado": "Process finished.",
    "estado_resultado_descarga": "{exitos} succeeded, {fallos} failed.",
    "estado_busqueda_limpiada": "Search cleared.",
    "estado_detener_aviso": "It will stop after the current song finishes.",
    "estado_descargando_item": "Downloading...",
    "estado_descargado_item": "Downloaded",
    "estado_error_item": "Error",

    # --- Main window: messages ---
    "msg_url_vacia_titulo": "Empty URL",
    "msg_url_vacia": "Please enter a URL.",
    "msg_seleccion_titulo": "Selection",
    "msg_seleccion_vacia": "Select at least one song.",
    "msg_carpeta_titulo": "Select the folder",
    "msg_limpiar_titulo": "Clear",
    "msg_limpiar_pregunta": (
        "Are you sure you want to delete the current search?"
    ),
    "msg_limpiar_error_titulo": "Error",
    "msg_limpiar_error": "Could not delete the cache: {error}",
    "msg_cambiar_api_titulo": "Change API Keys",
    "msg_cambiar_api_pregunta": (
        "Are you sure you want to change your API keys?"
    ),
    "msg_cambiar_api_error_prep": (
        "Could not prepare the API Keys change: {error}"
    ),
    "msg_backend_error": (
        "Could not start the backend with the new keys: {error}"
    ),
    "msg_modo_invalido_titulo": "Invalid mode",
    "msg_modo_invalido": "Select a valid Spotify mode.",
    "msg_modo_error_titulo": "Could not change the mode",
    "msg_modo_error": (
        "Could not enable the selected mode:\n{error}"
    ),
    "msg_modo_actualizado_titulo": "Mode updated",
    "msg_modo_actualizado_api": "The reading mode is now: Spotify API.",
    "msg_modo_actualizado_sin_api": "The reading mode is now: no API.",
    "msg_scraping_titulo": "Spotify API not available",
    "msg_scraping_pregunta": (
        "Could not read the playlist with the Spotify API.\n\n"
        "Detail: {error}\n\n"
        "Do you want to switch to no-API mode and try to read the public "
        "page? This mode works with public playlists or albums and may "
        "only get part of the songs."
    ),
    "msg_scraping_error_modo": (
        "Could not enable no-API mode:\n{error}"
    ),
    "msg_tema_seleccionado_titulo": "Theme already selected",
    "msg_tema_seleccionado": "The theme {nombre} is already selected.",
    "msg_tema_reiniciar_titulo": "Restart to apply theme",
    "msg_tema_reiniciar": (
        "The application will restart and the active download could be "
        "interrupted. Do you want to continue?"
    ),
    "msg_tema_error_titulo": "Error applying theme",
    "msg_tema_error": (
        "Could not restart to apply the theme:\n{error}"
    ),
    "msg_tema_error_rollback": (
        "\nCould not restore the previous preference either: {error}"
    ),

    # --- System tray ---
    "tray_abrir": "Open",
    "tray_pausar": "Pause",
    "tray_reanudar": "Resume",
    "tray_salir": "Exit",
    "tray_tooltip_espera": "Mei's Player - Idle",
    "tray_tooltip_descargando": "Downloading: {actual}/{total}",
    "tray_minimizado_titulo": "Mei's Player minimized",
    "tray_minimizado_msg": (
        "The program is still running in the background."
    ),

    # --- Notifications ---
    "notif_descarga_titulo": "Download finished",
    "notif_descarga_con_errores": (
        "Processed {exitos} songs.\nThere were {fallos} errors."
    ),
    "notif_descarga_ok": (
        "All {exitos} songs were downloaded successfully!"
    ),

    # --- Main / splash ---
    "splash_aplicando_cambios": "Applying changes",
    "splash_cargando_backup": "Loading backup files...",
    "splash_abriendo": "Opening program...",
    "msg_error_tema_titulo": "Theme error",
    "msg_error_tema": (
        "Could not load the selected theme:\n{error}"
    ),
    "msg_error_config_titulo": "Configuration error",
    "msg_error_config": "Could not read {ruta}:\n{error}",
        # --- Sidebar / navigation ---
    "nav_inicio": "Home",
    "nav_reportes": "Reports",
    "nav_apoyar": "Support",
    "nav_temas": "Themes",
    "nav_configuracion": "Settings",
    "nav_acerca": "About",
    "nav_cerrar": "Close",
    "nav_cerrar_tooltip": "Close application",

    # --- Home page ---
    "home_subtitulo": "Download your favorite music from Spotify and YouTube",
    "home_placeholder": "Paste the Spotify or YouTube link here",
    "home_formato_label": "Format:",
    "home_lista_header": "Song list",
    "home_marcar_todo": "Select All",
    "home_descargar_sel": "Download selected",
    "home_estado_listo": "Ready.",

    # --- Settings page ---
    "configuracion_titulo": "Settings",
    "configuracion_descripcion": (
        "API Mode requires keys and lets you read complete playlists. "
        "No-API Mode doesn't need them; it supports public playlists of up "
        "to 100 songs and public albums, although some covers may fail."
    ),
    "configuracion_modo_label": "Spotify reading mode:",
    "configuracion_fuente_label": "Application font:",
    "configuracion_aplicar_modo": "Apply mode",
    "configuracion_cambiar_api": "Change API Keys",
    "configuracion_idioma_label": "Application language:",
    "configuracion_idioma_esp": "Español",
    "configuracion_idioma_eng": "English",
    "configuracion_idioma_itl": "Italian",
    "configuracion_idioma_prt": "Portuguese",
    "configuracion_idioma_reiniciar_titulo": "Restart to apply language",
    "configuracion_idioma_reiniciar_msg": (
        "The application will restart to apply the new language. "
        "Do you want to continue?"
    ),
    "configuracion_error_fuente_titulo": "Could not change the font",
    "configuracion_egg_tooltip": "Easter Egg",
    "configuracion_egg_info_titulo": "Easter Egg",
    "configuracion_egg_faltan": "These resources are still missing: {nombres}.",
    "configuracion_egg_error_anim": "Could not load the animation: {ruta}",
    "configuracion_error_audio_titulo": "Audio error",
    "configuracion_error_audio_msg": (
        "Could not play Foxy.mp3 ({error}):\n{mensaje}"
    ),
        # --- Reports ---
    "reportes_titulo": "Download reports",
    "reportes_fallidas": "Failed songs: {n}",
    "reportes_col_cancion": "Song",
    "reportes_col_artista": "Artist",
    "reportes_col_motivo": "Failure reason",
    "reportes_sin_fallos": "There are no failed songs.",
    "reportes_cancion_desconocida": "Unknown",
    "reportes_artista_desconocido": "Unknown",
    "reportes_error_generico": "The downloader did not report a reason.",

    # --- Support ---
    "apoyar_titulo": "Support Mei's Player",
    "apoyar_mensaje": (
        "If you like the app and want to buy me a coffee, you can do it here! "
        "Every tip helps me keep improving. Love you!"
    ),
    "apoyar_kofi_tooltip": "Support me on Ko-fi",
    "apoyar_contacto": (
        "If you have suggestions, questions, or issues, you can reach me on "
        "Discord as: <b style='color: {color};'>mermer45</b>"
    ),

    # --- Themes ---
    "temas_titulo": "Themes",
    "temas_descripcion": "Choose the interface theme.",
    "temas_actual": "Current theme",
    "temas_seleccionar": "Select theme",
    "temas_preview_no_disp": "Preview not available",
    "temas_cambiar_tema": "Change theme",

    # --- Vinyl player ---
    "vinyl_anterior": "↑ Previous",
    "vinyl_siguiente": "Next ↓",
    "vinyl_minimizar": "Minimize",
    "vinyl_cerrar": "Close",

    # --- Progress bar ---
    "progreso_pendiente": "Pending",
    "progreso_descargando": "Downloading{puntos}",
    "progreso_completado": "Completed",
    "progreso_error": "Error",

        # --- History ---
    "nav_historial": "History",
    "historial_titulo": "History",
    "historial_vacio": "You haven't loaded any playlist, album or track yet.",
    "historial_abrir": "Open",
    "historial_eliminar_tooltip": "Remove from history",
    "historial_borrar_todo": "Clear history",
    "historial_borrar_titulo": "Clear history",
    "historial_borrar_pregunta": "Are you sure you want to clear the whole history?",
    "historial_tipo_playlist": "Playlist",
    "historial_tipo_album": "Album",
    "historial_tipo_track": "Track",
    "historial_tipo_youtube": "YouTube",
    "historial_playlist_spotify": "Spotify playlist",
    "historial_album_spotify": "Spotify album",
    "historial_track_spotify": "Spotify track",
    "historial_playlist_yt": "YouTube playlist",
}