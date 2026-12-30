//! Capa fina: validar, delegar y emitir.

mod artists;
mod audio;
mod cache;
mod downloads;
mod explore;
mod history;
mod library;
mod link;
mod lyrics;
mod online;
mod party;
mod player;
mod playlists;
mod queue;
mod search;
mod session;
mod settings;
mod spotify;
mod spotify_import;
mod system;
mod system_integration;
mod update;
mod windows;

pub fn handler() -> impl Fn(tauri::ipc::Invoke) -> bool + Send + Sync + 'static {
    tauri::generate_handler![
        settings::settings_get,
        settings::settings_patch,
        settings::app_set_skin,
        system::app_info,
        system::ffmpeg_diagnose,
        player::player_state,
        player::player_play,
        player::player_pause,
        player::player_toggle,
        player::player_stop,
        player::player_next,
        player::player_previous,
        player::player_seek,
        player::player_set_volume,
        player::player_set_muted,
        queue::queue_snapshot,
        queue::queue_replace,
        queue::queue_add,
        queue::queue_play_now,
        queue::queue_remove,
        queue::queue_move,
        queue::queue_jump,
        queue::queue_play_suggestion,
        queue::queue_clear,
        queue::queue_set_shuffle,
        queue::queue_set_repeat,
        queue::queue_open_files,
        audio::audio_ready,
        audio::audio_report,
        audio::audio_ended,
        audio::audio_failed,
        search::search_tracks,
        search::search_collections,
        search::stream_warm,
        cache::cache_stats,
        cache::cache_clear,
        cache::cache_tracks,
        session::session_status,
        session::session_login_open,
        session::session_import_file,
        session::session_import_browser,
        session::session_validate,
        session::session_logout,
        session::session_profiles,
        session::session_select_profile,
        explore::explore_home,
        explore::explore_browse,
        explore::explore_artist,
        explore::explore_mix,
        explore::queue_start_radio,
        playlists::account_playlists,
        playlists::playlist_import,
        playlists::playlists_list,
        playlists::playlist_tracks,
        playlists::playlist_delete,
        playlists::playlist_create,
        playlists::playlist_rename,
        playlists::playlist_add,
        playlists::playlist_remove,
        playlists::playlist_move,
        playlists::playlist_set_cover,
        playlists::favorite_toggle,
        playlists::playlist_export,
        library::library_folders,
        library::library_add_folder,
        library::library_remove_folder,
        library::library_rescan,
        library::library_songs,
        library::library_remove_track,
        library::show_in_folder,
        history::history_count,
        history::history_clear,
        downloads::download_state,
        downloads::download_has,
        downloads::download_add,
        downloads::download_tracks,
        downloads::download_select,
        downloads::download_preview,
        downloads::download_start,
        downloads::download_pause,
        downloads::download_resume,
        downloads::download_stop,
        downloads::download_clear,
        downloads::download_history,
        downloads::download_history_remove,
        downloads::download_retry,
        lyrics::lyrics_get,
        lyrics::lyrics_search,
        lyrics::lyrics_import,
        lyrics::lyrics_import_bytes,
        lyrics::lyrics_save,
        spotify::spotify_status,
        spotify::spotify_set_mode,
        spotify::spotify_set_keys,
        spotify::spotify_authorize,
        spotify::spotify_forget,
        spotify::ytdlp_update,
        artists::artist_photos,
        spotify_import::spotify_playlists,
        spotify_import::spotify_import,
        windows::app_quit,
        windows::mini_open,
        windows::mini_close,
        system_integration::autostart_get,
        system_integration::autostart_set,
        link::link_status,
        link::link_pair,
        link::link_forget,
        link::link_command,
        link::link_push,
        link::link_pull,
        link::link_open_wrapped,
        online::online_status,
        online::online_create,
        online::online_join,
        online::online_ask,
        online::online_leave,
        party::party_status,
        party::party_start,
        party::party_stop,
        party::party_open,
        update::update_check,
        update::update_download,
        update::update_install,
    ]
}
