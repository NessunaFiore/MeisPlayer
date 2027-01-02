//! El grupo de este equipo, guardado cifrado con la cuenta de Windows.

use std::collections::BTreeMap;
use std::path::PathBuf;

use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};

use super::keys::{from_link, hex, to_link, Keys};
use super::pack;
use crate::error::{AppError, AppResult};
use crate::link::crypto::{random, Key};
use crate::session::vault;

#[derive(Clone, Serialize, Deserialize)]
struct Saved {
    /// Nombre del espacio que escribe este equipo.
    device: String,
    secret: Option<Key>,
    /// Old mailboxes that still have to be told where the group went.
    #[serde(default)]
    owed: Vec<Owed>,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Owed {
    secret: Key,
    /// The new key, sealed for each linked phone.
    pub boxes: BTreeMap<String, String>,
}

pub struct Group {
    file: PathBuf,
    saved: Saved,
    /// El archivo no se pudo leer: se guarda una copia antes de reemplazarlo.
    unreadable: bool,
}

const ALONE: AppError = AppError::InvalidInput("este equipo no está sincronizado");

pub struct Session {
    pub keys: Keys,
    pub device: String,
}

impl Session {
    /// How this device signs its changes.
    pub fn short(&self) -> &str {
        self.device.get(..8).unwrap_or(&self.device)
    }

    /// Seals what this device is going to upload.
    pub fn seal(&self, state: &impl Serialize) -> AppResult<String> {
        pack::seal(&self.keys.cipher, &self.device, state)
    }

    /// Opens what `device` uploaded.
    pub fn unseal<T: DeserializeOwned>(&self, device: &str, sealed: &str) -> AppResult<T> {
        pack::open(&self.keys.cipher, device, sealed)
    }
}

impl Group {
    pub fn open(file: PathBuf) -> AppResult<Self> {
        let read = file.exists().then(|| {
            vault::read(&file)
                .and_then(|bytes| Ok(serde_json::from_slice::<Saved>(&bytes)?))
                .inspect_err(|error| tracing::warn!(code = error.code(), "sincronización ilegible"))
                .ok()
        });
        let unreadable = matches!(read, Some(None));
        let saved = match read.flatten() {
            Some(saved) => saved,
            None => Saved {
                device: hex(&random::<16>()?),
                secret: None,
                owed: Vec::new(),
            },
        };
        Ok(Self {
            file,
            saved,
            unreadable,
        })
    }

    pub fn linked(&self) -> bool {
        self.saved.secret.is_some()
    }

    pub fn create(&mut self) -> AppResult<()> {
        self.enter(random()?)
    }

    pub fn join(&mut self, link: &str) -> AppResult<()> {
        self.enter(from_link(link)?)
    }

    /// Cambiar de grupo exige salir antes: no se pierde un secreto sin querer.
    fn enter(&mut self, secret: Key) -> AppResult<()> {
        if self.linked() {
            return Err(AppError::InvalidInput("este equipo ya está sincronizado"));
        }
        self.save(Some(secret))
    }

    /// Same group, another key: the old one stops being enough. What the old mailbox has to say
    /// is kept until the server takes it, even if the app closes.
    pub fn renew(&mut self, boxes: impl FnOnce(&str) -> BTreeMap<String, String>) -> AppResult<()> {
        let old = self.saved.secret.ok_or(ALONE)?;
        let secret: Key = random()?;
        let boxes = boxes(&to_link(&secret));
        let mut owed = self.saved.owed.clone();
        owed.push(Owed { secret: old, boxes });
        // Whoever is still in an older mailbox needs the latest key, not the one in between.
        if let Some(last) = owed.last().map(|o| o.boxes.clone()) {
            owed.iter_mut().for_each(|o| o.boxes.clone_from(&last));
        }
        self.write(Saved {
            device: self.saved.device.clone(),
            secret: Some(secret),
            owed,
        })
    }

    pub fn owed(&self) -> Option<(Session, Owed)> {
        let owed = self.saved.owed.first()?.clone();
        let session = Session {
            keys: Keys::of(&owed.secret),
            device: self.saved.device.clone(),
        };
        Some((session, owed))
    }

    pub fn told(&mut self, told: &Owed) -> AppResult<()> {
        let mut next = self.saved.clone();
        next.owed.retain(|o| o.secret != told.secret);
        self.write(next)
    }

    pub fn leave(&mut self) -> AppResult<()> {
        self.save(None)
    }

    pub fn link(&self) -> AppResult<String> {
        self.saved.secret.as_ref().map(to_link).ok_or(ALONE)
    }

    /// What a round needs, so the group is not held while talking to the server.
    pub fn session(&self) -> AppResult<Session> {
        let keys = self.saved.secret.as_ref().map(Keys::of).ok_or(ALONE)?;
        Ok(Session {
            keys,
            device: self.saved.device.clone(),
        })
    }

    fn save(&mut self, secret: Option<Key>) -> AppResult<()> {
        let next = Saved {
            device: self.saved.device.clone(),
            secret,
            owed: self.saved.owed.clone(),
        };
        self.write(next)
    }

    fn write(&mut self, next: Saved) -> AppResult<()> {
        if self.unreadable {
            std::fs::copy(&self.file, self.file.with_extension("bad"))?;
            self.unreadable = false;
        }
        vault::write(&self.file, &serde_json::to_vec(&next)?)?;
        self.saved = next;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn file(name: &str) -> PathBuf {
        let path =
            std::env::temp_dir().join(format!("meis-sync-{name}-{}.bin", std::process::id()));
        let _ = std::fs::remove_file(&path);
        path
    }

    #[test]
    fn a_second_computer_joins_with_the_link_and_reads_what_the_first_sealed() {
        let (first_file, second_file) = (file("first"), file("second"));
        let mut first = Group::open(first_file.clone()).expect("first");
        let mut second = Group::open(second_file.clone()).expect("second");
        assert!(!first.linked() && first.link().is_err() && first.session().is_err());

        first.create().expect("create");
        second.join(&first.link().expect("link")).expect("join");
        let (first, second) = (
            first.session().expect("first"),
            second.session().expect("second"),
        );
        assert_ne!(first.device, second.device);

        let sealed = first.seal(&"cola").expect("seal");
        assert_eq!(
            second
                .unseal::<String>(&first.device, &sealed)
                .expect("unseal"),
            "cola"
        );
        // Un espacio no puede hacerse pasar por el de otro equipo.
        assert!(second.unseal::<String>(&second.device, &sealed).is_err());
        std::fs::remove_file(first_file).expect("clean");
        std::fs::remove_file(second_file).expect("clean");
    }

    #[test]
    fn an_unreadable_file_is_kept_before_being_replaced() {
        let path = file("broken");
        let aside = path.with_extension("bad");
        std::fs::write(&path, b"damaged").expect("write");
        let mut group = Group::open(path.clone()).expect("open");
        assert!(!group.linked() && !aside.exists());
        group.create().expect("create");
        assert_eq!(std::fs::read(&aside).expect("aside"), b"damaged");
        // Solo se guarda una vez: no se pisa con un archivo sano.
        group.leave().expect("leave");
        assert_eq!(std::fs::read(&aside).expect("aside"), b"damaged");
        std::fs::remove_file(path).expect("clean");
        std::fs::remove_file(aside).expect("clean");
    }

    #[test]
    fn it_is_remembered_encrypted_until_leaving() {
        let path = file("remember");
        let mut group = Group::open(path.clone()).expect("open");
        let device = group.saved.device.clone();
        assert_eq!(device.len(), 32);
        group.create().expect("create");
        let link = group.link().expect("link");
        assert!(
            group.create().is_err() && group.join(&link).is_err(),
            "leave first"
        );

        let raw = std::fs::read(&path).expect("raw");
        assert!(!raw.windows(6).any(|w| w == b"secret"));
        let mut again = Group::open(path.clone()).expect("reopen");
        assert_eq!(
            (again.link().expect("link"), again.saved.device.as_str()),
            (link, device.as_str())
        );

        again.leave().expect("leave");
        assert!(!Group::open(path.clone()).expect("reopen").linked());
        std::fs::remove_file(path).expect("clean");
    }
}
