TEXTOS_ESP = {
    # --- Selección de idioma ---
    "seleccion_titulo": "Selecciona tu idioma",
    "seleccion_descripcion": (
        "Elige el idioma con el que quieres usar Mei's Player. "
        "Puedes cambiarlo más tarde desde la configuración."
    ),
    "seleccion_espanol": "Español",
    "seleccion_ingles": "English",
    "seleccion_continuar": "Continuar",

    # --- Ventana de configuración (ConfigApp) ---
    "config_titulo": "Configuración inicial - Mei's Player",
    "config_bienvenida": "¡Bienvenido a Mei's Player!",
    "config_descripcion": (
        "El Modo con API requiere tus llaves y permite leer playlists "
        "completas. El Modo sin API no las necesita; lee playlists públicas "
        "de hasta 100 canciones y álbumes públicos."
    ),
    "config_modo_label": "Modo de lectura de Spotify:",
    "config_modo_api": "Modo con API",
    "config_modo_sin_api": "Modo sin API",
    "config_api_descripcion_api": (
        "El Modo con API requiere tus credenciales de Spotify."
    ),
    "config_api_descripcion_sin_api": (
        "El Modo sin API admite playlists públicas de hasta 100 "
        "canciones y álbumes públicos; algunas carátulas pueden fallar."
    ),
    "config_client_id": "Client ID:",
    "config_client_secret": "Client Secret:",
    "config_ver_tutorial": "Ver tutorial",
    "config_guardar": "Guardar y continuar",
    "config_campos_vacios_titulo": "Campos vacíos",
    "config_campos_vacios_msg": "Por favor, introduce ambas llaves.",
    "config_error_titulo": "Error",
    "config_error_guardar": "No se pudo guardar la configuración: {error}",
    "config_guardado_titulo": "Configuración guardada",
    "config_guardado_msg_api": (
        "Las llaves y el modo de Spotify se guardaron correctamente."
    ),
    "config_guardado_msg_sin_api": (
        "El modo de lectura sin API se guardó correctamente."
    ),

    # --- Tutorial de API Keys ---
    "tutorial_titulo": "Tutorial: Cómo obtener tus API Keys",
    "tutorial_modos_titulo": "Diferencia entre los modos",
    "tutorial_modos_texto": (
        "Modo con API: requiere tus llaves y permite leer playlists "
        "completas.\n"
        "Modo sin API: no requiere llaves; admite playlists públicas de "
        "hasta 100 canciones y álbumes públicos. Algunas carátulas pueden "
        "fallar al descargarse."
    ),
    "tutorial_antes_titulo": "Antes de comenzar",
    "tutorial_antes_texto": (
        "Este tutorial solo es necesario si elegiste Modo con API. Si "
        "elegiste Modo sin API, no necesitas API Keys: cierra este tutorial "
        "y pulsa «Guardar y continuar»."
    ),
    "tutorial_paso1_titulo": "1. Ve al Spotify Developer Dashboard",
    "tutorial_paso1_texto": (
        "Inicia sesión con tu cuenta de Spotify y haz clic en 'Create app'."
    ),
    "tutorial_paso1_link": "Spotify Developer Dashboard",
    "tutorial_paso2_titulo": "2. Configura tu app",
    "tutorial_paso2_texto": (
        "Llena los datos. En 'Redirect URIs' coloca exactamente: "
        "http://127.0.0.1:8080/callback\nHaz clic en 'Save' y luego "
        "copia tu Client ID y Client Secret."
    ),
    "tutorial_paso3_titulo": "3. Pega tus llaves aquí",
    "tutorial_paso3_texto": (
        "Vuelve a esta ventana y pega el Client ID y el Client Secret "
        "en los recuadros correspondientes."
    ),
    "tutorial_imagen_no_encontrada": "[Imagen no encontrada: {nombre}]",
    "tutorial_cerrar": "Cerrar tutorial",

    # --- Acerca de ---
    "acerca_titulo": "Acerca de Mei's Player",
    "acerca_descripcion": (
        "Aplicación de escritorio para gestionar búsquedas y descargas de música."
    ),
    "acerca_sistema_titulo": "Información del sistema",

    # --- Ventana principal: botones y labels ---
    "app_titulo": "Mei's Player",
    "btn_buscar": "Buscar",
    "btn_limpiar": "Limpiar",
    "btn_descargar": "Descargar",
    "btn_pausar": "Pausar",
    "btn_reanudar": "Reanudar",
    "btn_detener": "Detener",
    "btn_deteniendo": "Deteniendo...",
    "btn_seleccionar_todo": "Seleccionar todo",
    "lbl_lista_count_uno": "{n} canción",
    "lbl_lista_count_varias": "{n} canciones",

    # --- Ventana principal: estados ---
    "estado_buscando_yt": "Obteniendo metadatos de YouTube...",
    "estado_leyendo_playlist": "Leyendo la playlist pública de Spotify...",
    "estado_buscando_spotify": "Buscando canciones en Spotify...",
    "estado_buscando_portadas": "Buscando portadas: {actual}/{total}",
    "estado_cargando_portadas": "Cargando portadas: {actual}/{total}",
    "estado_preparando_portadas": "Preparando portadas de la búsqueda anterior...",
    "estado_cache_cargada": (
        "Se cargaron {n} canciones de la búsqueda anterior."
    ),
    "estado_cache_error": "No se pudo preparar la búsqueda anterior: {error}",
    "estado_cache_lectura_error": "Error al cargar caché: {error}",
    "estado_sin_canciones": "No se encontraron canciones.",
    "estado_playlist_publica": (
        "Se cargaron {n} canciones desde Spotify público."
    ),
    "estado_nuevas_canciones": (
        "Se cargaron {n} canciones nuevas. Total: {total}"
    ),
    "estado_error_busqueda": "Error en la búsqueda: {error}",
    "estado_descarga_detenida": "Descarga detenida.",
    "estado_proceso_finalizado": "Proceso finalizado.",
    "estado_resultado_descarga": "{exitos} exitosas, {fallos} fallidas.",
    "estado_busqueda_limpiada": "Búsqueda limpiada.",
    "estado_detener_aviso": "Se detendrá al terminar la canción actual.",
    "estado_descargando_item": "Descargando...",
    "estado_descargado_item": "Descargado",
    "estado_error_item": "Error",

    # --- Ventana principal: mensajes ---
    "msg_url_vacia_titulo": "URL vacía",
    "msg_url_vacia": "Por favor, introduce una URL.",
    "msg_seleccion_titulo": "Selección",
    "msg_seleccion_vacia": "Marca al menos una canción.",
    "msg_carpeta_titulo": "Selecciona la carpeta",
    "msg_limpiar_titulo": "Limpiar",
    "msg_limpiar_pregunta": (
        "¿Estás seguro de que deseas borrar la búsqueda actual?"
    ),
    "msg_limpiar_error_titulo": "Error",
    "msg_limpiar_error": "No se pudo borrar la caché: {error}",
    "msg_cambiar_api_titulo": "Cambiar API Keys",
    "msg_cambiar_api_pregunta": (
        "¿Estás seguro de que deseas cambiar tus llaves de API?"
    ),
    "msg_cambiar_api_error_prep": (
        "No se pudo preparar el cambio de API Keys: {error}"
    ),
    "msg_backend_error": (
        "No se pudo iniciar el backend con las nuevas llaves: {error}"
    ),
    "msg_modo_invalido_titulo": "Modo no válido",
    "msg_modo_invalido": "Selecciona un modo de Spotify válido.",
    "msg_modo_error_titulo": "No se pudo cambiar el modo",
    "msg_modo_error": (
        "No se pudo activar el modo seleccionado:\n{error}"
    ),
    "msg_modo_actualizado_titulo": "Modo actualizado",
    "msg_modo_actualizado_api": "El modo de lectura ahora es: API de Spotify.",
    "msg_modo_actualizado_sin_api": "El modo de lectura ahora es: sin API.",
    "msg_scraping_titulo": "Spotify API no disponible",
    "msg_scraping_pregunta": (
        "No se pudo leer la playlist con la API de Spotify.\n\n"
        "Detalle: {error}\n\n"
        "¿Quieres cambiar al modo sin API e intentar leer la página "
        "pública? Este modo funciona con playlists o álbumes públicos y "
        "puede obtener solo una parte de las canciones."
    ),
    "msg_scraping_error_modo": (
        "No se pudo activar el modo sin API:\n{error}"
    ),
    "msg_tema_seleccionado_titulo": "Tema ya seleccionado",
    "msg_tema_seleccionado": "El tema {nombre} ya está seleccionado.",
    "msg_tema_reiniciar_titulo": "Reiniciar para aplicar tema",
    "msg_tema_reiniciar": (
        "La aplicación se reiniciará y la descarga activa podría "
        "interrumpirse. ¿Quieres continuar?"
    ),
    "msg_tema_error_titulo": "Error al aplicar tema",
    "msg_tema_error": (
        "No se pudo reiniciar para aplicar el tema:\n{error}"
    ),
    "msg_tema_error_rollback": (
        "\nTampoco se pudo restaurar la preferencia anterior: {error}"
    ),

    # --- Bandeja del sistema ---
    "tray_abrir": "Abrir",
    "tray_pausar": "Pausar",
    "tray_reanudar": "Reanudar",
    "tray_salir": "Salir",
    "tray_tooltip_espera": "Mei's Player - En espera",
    "tray_tooltip_descargando": "Descargando: {actual}/{total}",
    "tray_minimizado_titulo": "Mei's Player minimizado",
    "tray_minimizado_msg": (
        "El programa sigue ejecutándose en segundo plano."
    ),

    # --- Notificaciones ---
    "notif_descarga_titulo": "Descarga finalizada",
    "notif_descarga_con_errores": (
        "Se procesaron {exitos} canciones.\nHubo {fallos} errores."
    ),
    "notif_descarga_ok": (
        "¡Todas las {exitos} canciones se descargaron correctamente!"
    ),

    # --- Main / splash ---
    "splash_aplicando_cambios": "Aplicando cambios",
    "splash_cargando_backup": "Cargando archivos backup...",
    "splash_abriendo": "Abriendo programa...",
    "msg_error_tema_titulo": "Error de tema",
    "msg_error_tema": (
        "No se pudo cargar el tema seleccionado:\n{error}"
    ),
    "msg_error_config_titulo": "Error de configuración",
    "msg_error_config": "No se pudo leer {ruta}:\n{error}",
        # --- Barra lateral / navegación ---
    "nav_inicio": "Inicio",
    "nav_reportes": "Reportes",
    "nav_apoyar": "Apoyar",
    "nav_temas": "Temas",
    "nav_configuracion": "Configuración",
    "nav_acerca": "Acerca de",
    "nav_cerrar": "Cerrar",
    "nav_cerrar_tooltip": "Cerrar aplicación",

    # --- Inicio (home page) ---
    "home_subtitulo": "Descarga tu música favorita de Spotify y YouTube",
    "home_placeholder": "Pega aquí el enlace de Spotify o YouTube",
    "home_formato_label": "Formato:",
    "home_lista_header": "Lista de canciones",
    "home_marcar_todo": "Marcar Todo",
    "home_descargar_sel": "Descargar seleccionadas",
    "home_estado_listo": "Listo.",

    # --- Configuración (página) ---
    "configuracion_titulo": "Configuración",
    "configuracion_descripcion": (
        "El Modo con API requiere llaves y permite leer playlists completas. "
        "El Modo sin API no las necesita; admite playlists públicas de hasta "
        "100 canciones y álbumes públicos, aunque algunas carátulas pueden "
        "fallar."
    ),
    "configuracion_modo_label": "Modo de lectura de Spotify:",
    "configuracion_fuente_label": "Fuente de la aplicación:",
    "configuracion_aplicar_modo": "Aplicar modo",
    "configuracion_cambiar_api": "Cambiar API Keys",
    "configuracion_idioma_label": "Idioma de la aplicación:",
    "configuracion_idioma_esp": "Español",
    "configuracion_idioma_eng": "English",
    "configuracion_idioma_itl": "Italian",
    "configuracion_idioma_prt": "Portuguese",
    "configuracion_idioma_reiniciar_titulo": "Reiniciar para aplicar idioma",
    "configuracion_idioma_reiniciar_msg": (
        "La aplicación se reiniciará para aplicar el nuevo idioma. "
        "¿Quieres continuar?"
    ),
    "configuracion_error_fuente_titulo": "No se pudo cambiar la fuente",
    "configuracion_egg_tooltip": "Huevo de Pascua",
    "configuracion_egg_info_titulo": "Huevo de Pascua",
    "configuracion_egg_faltan": "Aún faltan estos recursos: {nombres}.",
    "configuracion_egg_error_anim": "No se pudo cargar la animación: {ruta}",
    "configuracion_error_audio_titulo": "Error de audio",
    "configuracion_error_audio_msg": (
        "No se pudo reproducir Foxy.mp3 ({error}):\n{mensaje}"
    ),
        # --- Reportes ---
    "reportes_titulo": "Reportes de descargas",
    "reportes_fallidas": "Canciones fallidas: {n}",
    "reportes_col_cancion": "Canción",
    "reportes_col_artista": "Artista",
    "reportes_col_motivo": "Motivo del fallo",
    "reportes_sin_fallos": "No hay canciones fallidas.",
    "reportes_cancion_desconocida": "Desconocida",
    "reportes_artista_desconocido": "Desconocido",
    "reportes_error_generico": "El descargador no indicó el motivo del fallo.",

    # --- Apoyar ---
    "apoyar_titulo": "Apoya Mei's Player",
    "apoyar_mensaje": (
        "Si te gusta la app y quieres invitarme un café, ¡puedes hacerlo aquí! "
        "Cada propina me ayuda a seguir mejorando. ¡Muah lov u!"
    ),
    "apoyar_kofi_tooltip": "Apóyame en Ko-fi",
    "apoyar_contacto": (
        "Si tienes sugerencias, dudas o inconvenientes, puedes contactarme en "
        "Discord como: <b style='color: {color};'>mermer45</b>"
    ),

    # --- Temas ---
    "temas_titulo": "Temas",
    "temas_descripcion": "Selecciona el tema de la interfaz.",
    "temas_actual": "Tema actual",
    "temas_seleccionar": "Seleccionar tema",
    "temas_preview_no_disp": "Vista previa no disponible",
    "temas_cambiar_tema": "Cambiar tema",

    # --- Vinyl player ---
    "vinyl_anterior": "↑ Anterior",
    "vinyl_siguiente": "Siguiente ↓",
    "vinyl_minimizar": "Minimizar",
    "vinyl_cerrar": "Cerrar",

    # --- Progress bar ---
    "progreso_pendiente": "Pendiente",
    "progreso_descargando": "Descargando{puntos}",
    "progreso_completado": "Completado",
    "progreso_error": "Error",

        # --- Historial ---
    "nav_historial": "Historial",
    "historial_titulo": "Historial",
    "historial_vacio": "Aún no has cargado ninguna playlist, álbum o canción.",
    "historial_abrir": "Abrir",
    "historial_eliminar_tooltip": "Quitar del historial",
    "historial_borrar_todo": "Borrar historial",
    "historial_borrar_titulo": "Borrar historial",
    "historial_borrar_pregunta": "¿Seguro que quieres borrar todo el historial?",
    "historial_tipo_playlist": "Playlist",
    "historial_tipo_album": "Álbum",
    "historial_tipo_track": "Canción",
    "historial_tipo_youtube": "YouTube",
    "historial_playlist_spotify": "Playlist de Spotify",
    "historial_album_spotify": "Álbum de Spotify",
    "historial_track_spotify": "Canción de Spotify",
    "historial_playlist_yt": "Playlist de YouTube",
}