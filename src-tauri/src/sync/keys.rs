//! Todo sale del secreto del grupo. Android debe derivar exactamente lo mismo.

use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use base64::Engine as _;
use ring::{digest, hmac};

use crate::error::{AppError, AppResult};
use crate::link::crypto::Key;

const PREFIX: &str = "meisplayer-sync:1:";
/// Bytes que delatan un enlace mal copiado.
const CHECK: usize = 4;
const BAD: AppError = AppError::InvalidInput("enlace de sincronización no válido");

pub struct Keys {
    /// Nombre del almacén en el servidor.
    pub vault: String,
    /// Permiso para usarlo.
    pub token: String,
    /// Cifra los datos. No sale del equipo.
    pub cipher: Key,
}

fn derive(secret: &Key, label: &str) -> Key {
    let key = hmac::Key::new(hmac::HMAC_SHA256, secret);
    let mut out = [0; 32];
    out.copy_from_slice(hmac::sign(&key, label.as_bytes()).as_ref());
    out
}

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

impl Keys {
    pub fn of(secret: &Key) -> Self {
        Self {
            vault: hex(&derive(secret, "vault")[..16]),
            token: hex(&derive(secret, "token")),
            cipher: derive(secret, "cipher"),
        }
    }
}

fn checksum(secret: &[u8]) -> Vec<u8> {
    digest::digest(&digest::SHA256, secret).as_ref()[..CHECK].to_vec()
}

/// Quien tenga este texto entra en el grupo.
pub fn to_link(secret: &Key) -> String {
    let bytes = [secret.as_slice(), &checksum(secret)].concat();
    format!("{PREFIX}{}", URL_SAFE_NO_PAD.encode(bytes))
}

pub fn from_link(text: &str) -> AppResult<Key> {
    let body = text.trim().strip_prefix(PREFIX).ok_or(BAD)?;
    let bytes = URL_SAFE_NO_PAD.decode(body).map_err(|_| BAD)?;
    let (secret, check) = bytes.split_at_checked(32).ok_or(BAD)?;
    if check != checksum(secret) {
        return Err(BAD);
    }
    Key::try_from(secret).map_err(|_| BAD)
}

#[cfg(test)]
mod tests {
    use super::*;

    const SECRET: Key = [7; 32];
    const LINK: &str = "meisplayer-sync:1:BwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwdLsG-O";

    #[test]
    fn derives_what_the_server_and_the_phone_expect() {
        let keys = Keys::of(&SECRET);
        assert_eq!(keys.vault, "91c26b3f4ab8b4fb58121894fdc5a405");
        assert_eq!(
            keys.token,
            "61ce97a7f04f68afa6b25c6194ef81cb6b15db0bfd0edb25836ac1f76bef6c05"
        );
        let cipher = crate::link::crypto::encode(&keys.cipher);
        assert_eq!(cipher, "XlfpxP9+TPQS1eRgzuQDo11ir/2C1qmgl17yhwWutfM=");
    }

    #[test]
    fn the_link_carries_the_secret() {
        assert_eq!(to_link(&SECRET), LINK);
        assert_eq!(from_link(&format!("  {LINK}\n")).expect("link"), SECRET);
    }

    #[test]
    fn a_cut_or_mistyped_link_is_refused() {
        let mistyped = LINK.replacen("BwcH", "BwcI", 1);
        for text in [
            "",
            "meisplayer-sync:1:",
            &LINK[..LINK.len() - 2],
            &mistyped,
            "https://example.com",
        ] {
            assert!(from_link(text).is_err(), "{text}");
        }
    }
}
