use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::Duration;

use crate::cache::AudioCache;
use crate::db::{legacy, Db};
use crate::downloader::{Downloads, SavedFiles, Tools};
use crate::error::AppResult;
use crate::events::EventSink;
use crate::innertube::Client;
use crate::library::Scanner;
use crate::link::{Finder, Hub};
use crate::model::{Language, Settings, Skin};
use crate::paths::DataDir;
use crate::player::{Controller, PlayQueue, PlayerService};
use crate::session::SessionManager;
use crate::streaming::proxy::Media;
use crate::streaming::Resolver;
use crate::ytdlp::YtDlp;

/// Estado compartido por los comandos.
pub struct AppState {
    pub db: Db,
    /// Cliente HTTP del actualizador.
    pub updates: reqwest::Client,
    pub cache: Arc<AudioCache>,
    pub media: Arc<Media>,
    pub player: Arc<PlayerService>,
    pub innertube: Arc<Client>,
    pub session: Arc<SessionManager>,
    pub resolver: Arc<Resolver>,
    pub scanner: Arc<Scanner>,
    pub downloads: Arc<Downloads>,
    pub spotify: crate::spotify::Account,
    pub lyrics: crate::lyrics::Store,
    pub covers: PathBuf,
    pub playlist_covers: PathBuf,
    pub web_covers: PathBuf,
    pub artists: Arc<crate::artists::Photos>,
    pub auto_renew: AtomicBool,
    pub link: Arc<Hub>,
    pub sync: crate::sync::Engine,
    pub party: Arc<crate::party::Party>,
    pub online: Arc<crate::online::Online>,
}

impl AppState {
    pub async fn open(data: &DataDir, sink: Arc<dyn EventSink>) -> AppResult<Self> {
        let db = Db::open(&data.database())?;
        let covers = data.covers();
        std::fs::create_dir_all(&covers)?;
        // Antes de restaurar la cola: puede venir de la versión 5.
        let (root, scratch) = (data.root(), data.session_temp().join("migration"));
        let migrated = db.call(move |c| legacy::run(c, &root, &scratch)).await;
        if let Err(error) = migrated {
            tracing::warn!(
                code = error.code(),
                "no se pudieron importar los datos de v5"
            );
        }
        let settings = db.call(crate::settings::load).await?;
        // Los temas personalizados son solo un reproductor de la biblioteca.
        crate::net::set_closed(settings.skin != Skin::Standard);
        let http = crate::net::client()
            .connect_timeout(Duration::from_secs(10))
            .read_timeout(Duration::from_secs(30))
            .build()?;
        let updates = http.clone();
        let session = Arc::new(SessionManager::open(data, sink.clone()));
        let innertube = Arc::new(Client::new(
            http.clone(),
            session.clone(),
            language_code(settings.language),
        ));
        let ytdlp = Arc::new(YtDlp::new(data.tool_cache()));
        let tools = Tools {
            ytdlp: ytdlp.clone(),
            innertube: innertube.clone(),
            session: session.clone(),
            http: http.clone(),
            scratch: data.downloads_temp(),
        };
        let scanner = Arc::new(Scanner::new(db.clone(), covers.clone(), sink.clone()));
        let batch = db.call(crate::downloader::batch::load).await?;
        let started = batch.clone();
        let saved = db.call(move |c| SavedFiles::load(c, &started)).await?;
        let saved = Arc::new(saved);
        let downloads = Arc::new(Downloads::new(
            tools,
            saved.clone(),
            scanner.clone(),
            db.clone(),
            sink.clone(),
            batch,
        ));
        let spotify = crate::spotify::Account::open(&data.spotify());
        let resolver = Arc::new(Resolver::new(
            ytdlp,
            innertube.clone(),
            session.clone(),
            db.clone(),
            settings.youtube_music_enabled,
        ));
        let cache = Arc::new(AudioCache::new(
            db.clone(),
            data.audio_cache(),
            settings.cache_limit_mb,
        )?);
        let http_for_photos = http.clone();
        let media = Media::start(cache.clone(), resolver.clone(), http, saved.clone()).await?;

        let mut controller = Controller::new(PlayQueue::new(fastrand::Rng::new()));
        if let Some(saved) = db.call(crate::player::load).await? {
            saved.apply(&mut controller);
        }
        let player = Arc::new(PlayerService::new(
            controller,
            media.clone(),
            innertube.clone(),
            sink.clone(),
            db.clone(),
            &settings,
        ));
        let artists = crate::artists::Photos::new(
            data.artist_photos(),
            db.clone(),
            innertube.clone(),
            http_for_photos,
            sink.clone(),
        );
        let finder = || Finder {
            db: db.clone(),
            covers: covers.clone(),
            client: innertube.clone(),
        };
        let online = crate::online::Online::new(finder(), player.clone(), sink.clone())?;
        let lists = crate::link::ListSync::new(finder(), saved, sink.clone());
        let link = Hub::open(data.links(), finder(), lists, player.clone(), sink.clone())?;
        link.set_alone(settings.skin != Skin::Standard);
        if let Err(error) = link.set_enabled(links(&settings)).await {
            tracing::warn!(%error, "no se pudo abrir la vinculación");
        }
        let party = crate::party::Party::new(
            innertube.clone(),
            covers.clone(),
            player.clone(),
            link.clone(),
            sink.clone(),
        );
        let sync = crate::sync::Engine::new(
            db.clone(),
            player.clone(),
            crate::net::client().build()?,
            crate::sync::Group::open(data.sync())?,
        );
        link.set_mailbox(sync.link().ok());
        Ok(Self {
            auto_renew: AtomicBool::new(settings.auto_renew_session),
            link,
            sync,
            party,
            online,
            updates,
            downloads,
            spotify,
            lyrics: crate::lyrics::Store::new(data.lyrics()),
            scanner,
            playlist_covers: data.playlist_covers(),
            web_covers: data.web_covers(),
            artists,
            covers,
            db,
            cache,
            media,
            player,
            innertube,
            session,
            resolver,
        })
    }

    /// Las tres órdenes de los botones de Windows, donde esté la música.
    pub fn toggle(&self) {
        if !self.link.steer_toggle() {
            self.player.apply(Controller::toggle);
        }
    }

    pub fn next(&self) {
        if !self.link.steer(crate::link::Action::Next, None) {
            self.player.skip();
        }
    }

    pub fn previous(&self) {
        if !self.link.steer(crate::link::Action::Previous, None) {
            self.player.apply(Controller::previous);
        }
    }

    /// Aplica en caliente los ajustes que afectan al audio.
    pub async fn settings_changed(&self, settings: &Settings) -> AppResult<()> {
        self.resolver
            .music_enabled
            .store(settings.youtube_music_enabled, Ordering::Relaxed);
        self.player
            .history_enabled
            .store(settings.history_enabled, Ordering::Relaxed);
        self.player
            .youtube_history
            .store(settings.youtube_history, Ordering::Relaxed);
        self.auto_renew
            .store(settings.auto_renew_session, Ordering::Relaxed);
        self.player
            .auto_queue
            .store(settings.extends_queue(), Ordering::Relaxed);
        if !settings.extends_queue() {
            self.player.apply(Controller::drop_suggestions);
        }
        self.innertube
            .set_language(language_code(settings.language));
        self.link.set_alone(settings.skin != Skin::Standard);
        self.link.set_enabled(links(settings)).await?;
        self.cache.set_limit(settings.cache_limit_mb);
        self.cache.trim(self.media.pinned()).await
    }
}

/// También la red de casa queda cerrada sin internet.
fn links(settings: &Settings) -> bool {
    settings.link_enabled && !crate::net::closed()
}

fn language_code(language: Option<Language>) -> &'static str {
    match language {
        Some(Language::En) => "en",
        Some(Language::Pt) => "pt",
        Some(Language::It) => "it",
        _ => "es",
    }
}
