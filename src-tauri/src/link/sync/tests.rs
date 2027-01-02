//! Un teléfono simulado habla con el sincronizador por los mismos mensajes que el de verdad.

mod phone;

use self::phone::{keys, song, track, Phone};
use super::session::Session;
use super::store::{self, PcList};
use super::*;
use crate::db::Db;
use crate::library::playlists;
use crate::link::tracks::Finder;

struct Silent;
impl EventSink for Silent {
    fn emit(&self, _: &str, _: serde_json::Value) {}
}

struct Desk {
    sync: ListSync,
    db: Db,
    session: Session,
}

impl Desk {
    fn new(name: &str) -> Self {
        let dir = std::env::temp_dir().join(format!("meis-sync-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("carpeta");
        let db = Db::open(&dir.join("a.db")).expect("db");
        let data = crate::paths::DataDir::at(dir.clone()).expect("datos");
        let session = Arc::new(crate::session::SessionManager::open(
            &data,
            Arc::new(Silent),
        ));
        let client = crate::innertube::Client::new(reqwest::Client::new(), session, "es");
        let finder = Finder {
            db: db.clone(),
            covers: dir,
            client: Arc::new(client),
        };
        Self {
            sync: ListSync::new(finder, Arc::default(), Arc::new(Silent)),
            db,
            session: Session::default(),
        }
    }

    /// Conversa hasta que ninguno tiene nada que decir.
    async fn talk(&mut self, phone: &mut Phone, first: bool) {
        let mut heard = VecDeque::from([phone.index(first)]);
        for _ in 0..40 {
            while let Some(message) = heard.pop_front() {
                let heard = self.sync.hear("p", &mut self.session, message).await;
                heard.expect("oír");
            }
            let pass = self.sync.reconcile("p", &mut self.session).await;
            pass.expect("igualar");
            let out = std::mem::take(&mut self.session.out);
            if out.is_empty() && !std::mem::take(&mut self.session.dirty) {
                return;
            }
            self.session.dirty = false;
            heard.extend(out.into_iter().flat_map(|m| phone.obey(m)));
            if phone.mute {
                return;
            }
        }
        panic!("no termina de igualarse");
    }

    async fn lists(&self) -> Vec<PcList> {
        self.db.call(store::pc_lists).await.expect("listas")
    }

    async fn songs(&self, name: &str) -> String {
        let id = self.id(name).await;
        let tracks = self.db.call(move |c| playlists::tracks(c, id)).await;
        let titles: Vec<String> = tracks
            .expect("canciones")
            .into_iter()
            .map(|t| t.title)
            .collect();
        titles.join(" ")
    }

    async fn id(&self, name: &str) -> u32 {
        let lists = self.lists().await;
        lists.iter().find(|l| l.name == name).expect("lista").id
    }

    async fn add(&self, name: &str, songs: &str) {
        let (name, songs) = (
            name.to_owned(),
            songs.split_whitespace().map(track).collect(),
        );
        let done = self.db.call(move |c| {
            let id = playlists::create(c, &name)?;
            playlists::add(c, id, songs)
        });
        done.await.expect("crear");
    }

    async fn remove(&self, name: &str, title: &str) {
        let (id, gone) = (self.id(name).await, track(title).id);
        let done = self.db.call(move |c| playlists::remove(c, id, &gone));
        done.await.expect("quitar");
    }
}

fn there(phone: &mut Phone, name: &str) -> String {
    keys(phone.list(name)).join(" ")
}

#[tokio::test]
async fn the_first_time_both_keep_everything() {
    let (mut desk, mut phone) = (Desk::new("first"), Phone::new());
    desk.add("Viaje", "a b").await;
    desk.add("Solo PC", "x").await;
    phone.add("viaje", "b c");
    phone.add("Solo teléfono", "y");
    phone.list("favorites").push(song("f"));
    desk.talk(&mut phone, true).await;
    let pc = desk.lists().await;
    assert_eq!((pc.len(), phone.lists.len()), (4, 4));
    let name = pc[1].name.clone();
    assert_eq!(desk.songs(&name).await, "a b c");
    assert_eq!(there(&mut phone, &name), "a b c");
    assert_eq!(there(&mut phone, "Solo PC"), "x");
    assert_eq!(desk.songs("Solo teléfono").await, "y");
    assert_eq!(
        pc.iter().find(|l| l.favorites).expect("fav").tracks.len(),
        1
    );
}

#[tokio::test]
async fn what_is_deleted_on_one_side_goes_from_the_other() {
    let (mut desk, mut phone) = (Desk::new("delete"), Phone::new());
    desk.add("A", "a b c").await;
    desk.add("B", "x").await;
    desk.add("C", "y").await;
    desk.talk(&mut phone, true).await;
    // Cambios de los dos lados sin conexión.
    phone.list("A").remove(0);
    desk.remove("A", "c").await;
    phone.list("A").push(song("d"));
    phone.lists.retain(|l| l.1 != "B");
    let gone = desk.id("C").await;
    desk.db
        .call(move |c| playlists::delete(c, gone))
        .await
        .expect("borrar");
    desk.talk(&mut phone, true).await;
    assert_eq!(desk.songs("A").await, "b d");
    assert_eq!(there(&mut phone, "A"), "b d");
    assert_eq!((desk.lists().await.len(), phone.lists.len()), (2, 2));
}

#[tokio::test]
async fn a_lost_answer_neither_repeats_nor_deletes() {
    let (mut desk, mut phone) = (Desk::new("lost"), Phone::new());
    desk.add("A", "a b").await;
    phone.mute = true;
    for _ in 0..4 {
        desk.talk(&mut phone, true).await;
    }
    phone.mute = false;
    desk.talk(&mut phone, true).await;
    assert_eq!((desk.lists().await.len(), phone.lists.len()), (2, 2));
    assert_eq!(
        (desk.songs("A").await, there(&mut phone, "A")),
        ("a b".into(), "a b".into())
    );
    // Un borrado cuya confirmación se pierde tampoco vuelve.
    desk.remove("A", "a").await;
    phone.mute = true;
    desk.talk(&mut phone, true).await;
    phone.mute = false;
    desk.talk(&mut phone, true).await;
    assert_eq!(
        (desk.songs("A").await, there(&mut phone, "A")),
        ("b".into(), "b".into())
    );
}

#[tokio::test]
async fn a_song_the_phone_cannot_find_stays_here() {
    let (mut desk, mut phone) = (Desk::new("unknown"), Phone::new());
    phone.unknown = vec!["b".to_owned()];
    desk.add("A", "a b c").await;
    desk.talk(&mut phone, true).await;
    assert_eq!(there(&mut phone, "A"), "a c");
    phone.list("A").push(song("d"));
    desk.talk(&mut phone, false).await;
    assert_eq!(desk.songs("A").await, "a b c d");
}

#[tokio::test]
async fn names_and_order_follow() {
    let (mut desk, mut phone) = (Desk::new("order"), Phone::new());
    desk.add("A", "a b c").await;
    desk.talk(&mut phone, true).await;
    let id = desk.id("A").await;
    let moved = desk.db.call(move |c| playlists::move_track(c, id, 2, 0));
    moved.await.expect("mover");
    desk.talk(&mut phone, false).await;
    assert_eq!(there(&mut phone, "A"), "c a b");
    phone.lists[1].1 = "Nueva".to_owned();
    desk.talk(&mut phone, false).await;
    assert_eq!(desk.songs("Nueva").await, "c a b");
    let renamed = desk.db.call(move |c| playlists::rename(c, id, "Otra"));
    renamed.await.expect("nombre");
    desk.talk(&mut phone, false).await;
    assert_eq!(phone.lists[1].1, "Otra");
}

#[tokio::test]
async fn an_incomplete_index_deletes_nothing() {
    let (mut desk, mut phone) = (Desk::new("partial"), Phone::new());
    desk.add("A", "a").await;
    desk.talk(&mut phone, true).await;
    let empty = Message::ListIndex {
        first: true,
        lists: vec![],
    };
    desk.sync
        .hear("p", &mut desk.session, empty)
        .await
        .expect("oír");
    desk.sync
        .reconcile("p", &mut desk.session)
        .await
        .expect("igualar");
    assert_eq!(desk.lists().await.len(), 2);
}

#[tokio::test]
async fn swapping_a_song_for_its_file_keeps_it() {
    let (mut desk, mut phone) = (Desk::new("swap"), Phone::new());
    desk.add("A", "a b").await;
    desk.talk(&mut phone, true).await;
    // El mismo vídeo con otra clave: el archivo descargado en lugar de la canción en línea.
    phone.list("A")[0].title = "a (archivo)".to_owned();
    desk.talk(&mut phone, false).await;
    desk.talk(&mut phone, true).await;
    assert_eq!(desk.songs("A").await, "a b");
    assert_eq!(phone.list("A").len(), 2);
}

#[tokio::test]
async fn a_name_changed_on_both_waits_for_the_user_when_there_is_a_mailbox() {
    for group in [false, true] {
        let mut desk = Desk::new(if group { "nombre-buzon" } else { "nombre" });
        let mut phone = Phone::new();
        let id = desk
            .db
            .call(|c| playlists::create(c, "Antes"))
            .await
            .expect("crear");
        desk.talk(&mut phone, true).await;
        desk.db
            .call(move |c| {
                if group {
                    let sql = "INSERT INTO sync_state(id, state) VALUES(1, '{\"active\":true}')";
                    c.execute(sql, [])?;
                }
                playlists::rename(c, id, "PC")
            })
            .await
            .expect("renombrar");
        let list = phone.lists.iter_mut().find(|l| l.1 == "Antes");
        "Teléfono".clone_into(&mut list.expect("lista").1);
        desk.talk(&mut phone, false).await;
        let waiting = phone.lists.iter().any(|l| l.1 == "Teléfono");
        assert_eq!(waiting, group, "sin buzón decide el PC, como siempre");
        // Nadie lo resolvió a tiempo: el PC, como siempre.
        desk.session.waited_enough();
        desk.talk(&mut phone, false).await;
        assert!(phone.lists.iter().any(|l| l.1 == "PC"));
    }
}
