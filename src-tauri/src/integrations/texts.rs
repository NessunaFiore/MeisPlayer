//! Lo poco que Windows muestra fuera de la interfaz web.

use crate::model::Language;

pub struct Texts {
    pub show: &'static str,
    pub toggle: &'static str,
    pub next: &'static str,
    pub previous: &'static str,
    pub pause_download: &'static str,
    pub resume_download: &'static str,
    pub exit: &'static str,
    pub downloading: &'static str,
    pub downloads_done: &'static str,
    pub listening: &'static str,
    pub minimized: &'static str,
    pub still_running: &'static str,
}

const ES: Texts = Texts {
    show: "Abrir MeisPlayer",
    toggle: "Reproducir o pausar",
    next: "Siguiente",
    previous: "Anterior",
    pause_download: "Pausar descarga",
    resume_download: "Reanudar descarga",
    exit: "Salir",
    downloading: "Descargando",
    downloads_done: "Descargas terminadas",
    listening: "Escuchando música",
    minimized: "MeisPlayer minimizado",
    still_running: "El programa sigue ejecutándose en segundo plano.",
};

const EN: Texts = Texts {
    show: "Open MeisPlayer",
    toggle: "Play or pause",
    next: "Next",
    previous: "Previous",
    pause_download: "Pause download",
    resume_download: "Resume download",
    exit: "Exit",
    downloading: "Downloading",
    downloads_done: "Downloads finished",
    listening: "Listening to music",
    minimized: "MeisPlayer minimized",
    still_running: "The program is still running in the background.",
};

const PT: Texts = Texts {
    show: "Abrir MeisPlayer",
    toggle: "Tocar ou pausar",
    next: "Próxima",
    previous: "Anterior",
    pause_download: "Pausar download",
    resume_download: "Retomar download",
    exit: "Sair",
    downloading: "Baixando",
    downloads_done: "Downloads concluídos",
    listening: "Ouvindo música",
    minimized: "MeisPlayer minimizado",
    still_running: "O programa continua em execução em segundo plano.",
};

const IT: Texts = Texts {
    show: "Apri MeisPlayer",
    toggle: "Riproduci o pausa",
    next: "Successivo",
    previous: "Precedente",
    pause_download: "Metti in pausa il download",
    resume_download: "Riprendi il download",
    exit: "Esci",
    downloading: "Download in corso",
    downloads_done: "Download completati",
    listening: "Ascoltando musica",
    minimized: "MeisPlayer minimizzato",
    still_running: "Il programma è ancora in esecuzione in background.",
};

pub fn of(language: Option<Language>) -> &'static Texts {
    match language {
        Some(Language::En) => &EN,
        Some(Language::Pt) => &PT,
        Some(Language::It) => &IT,
        _ => &ES,
    }
}
