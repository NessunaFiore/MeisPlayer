//! AES-256-GCM. `side` separa los dos sentidos: un mensaje no sirve devuelto a su autor.

use std::num::NonZeroU32;

use base64::engine::general_purpose::STANDARD;
use base64::Engine as _;
use ring::aead::{Aad, LessSafeKey, Nonce, UnboundKey, AES_256_GCM, NONCE_LEN};
use ring::agreement::{self, EphemeralPrivateKey, UnparsedPublicKey, ECDH_P256};
use ring::pbkdf2;
use ring::rand::SystemRandom;
use serde::de::DeserializeOwned;
use serde::Serialize;

use crate::error::{AppError, AppResult};

pub type Key = [u8; 32];
const ROUNDS: u32 = 100_000;
const BAD: AppError = AppError::InvalidInput("mensaje cifrado no válido");

pub fn random<const N: usize>() -> AppResult<[u8; N]> {
    let mut bytes = [0u8; N];
    getrandom::fill(&mut bytes).map_err(|e| AppError::Internal(e.to_string()))?;
    Ok(bytes)
}

pub fn encode(bytes: &[u8]) -> String {
    STANDARD.encode(bytes)
}

pub fn decode(text: &str) -> AppResult<Vec<u8>> {
    STANDARD.decode(text.trim()).map_err(|_| BAD)
}

/// Canal de emparejamiento (32 hex). Se deriva despacio, como la clave, para que
/// quien vea el canal no pueda probar todos los códigos mientras el suyo sigue vivo.
pub fn pair_channel_id(code: &str) -> String {
    use std::fmt::Write;
    let key = from_code(code, b"meis-pair-channel");
    key[..16].iter().fold(String::new(), |mut out, b| {
        let _ = write!(out, "{b:02x}");
        out
    })
}

/// Par efímero ECDH P-256 para que el servidor jamás pueda derivar la clave de emparejamiento.
pub struct EcdhPair {
    private: EphemeralPrivateKey,
    public: Vec<u8>,
}

impl EcdhPair {
    pub fn generate() -> AppResult<Self> {
        let rng = SystemRandom::new();
        let private = EphemeralPrivateKey::generate(&ECDH_P256, &rng).map_err(|_| BAD)?;
        let public = private
            .compute_public_key()
            .map_err(|_| BAD)?
            .as_ref()
            .to_vec();
        Ok(Self { private, public })
    }

    pub fn public_b64(&self) -> String {
        encode(&self.public)
    }

    pub fn agree(self, peer_pub_b64: &str) -> AppResult<Key> {
        let peer_bytes = decode(peer_pub_b64)?;
        if peer_bytes.len() != 65 || peer_bytes[0] != 0x04 {
            return Err(BAD);
        }
        let peer = UnparsedPublicKey::new(&ECDH_P256, &peer_bytes);
        agreement::agree_ephemeral(self.private, &peer, |shared| {
            let mut key = [0u8; 32];
            if shared.len() != 32 {
                return Err(BAD);
            }
            key.copy_from_slice(shared);
            Ok(key)
        })
        .map_err(|_| BAD)?
    }
}

/// Clave a partir del código que se escribe a mano.
pub fn from_code(code: &str, salt: &[u8]) -> Key {
    let mut key = [0; 32];
    let rounds = NonZeroU32::new(ROUNDS).unwrap_or(NonZeroU32::MIN);
    let algorithm = pbkdf2::PBKDF2_HMAC_SHA256;
    pbkdf2::derive(algorithm, rounds, salt, code.as_bytes(), &mut key);
    key
}

fn cipher(key: &Key) -> AppResult<LessSafeKey> {
    UnboundKey::new(&AES_256_GCM, key)
        .map(LessSafeKey::new)
        .map_err(|_| BAD)
}

/// Base64 de nonce, texto cifrado y etiqueta.
pub fn seal(key: &Key, side: &str, message: &impl Serialize) -> AppResult<String> {
    seal_bytes(key, side, serde_json::to_vec(message)?)
}

pub fn seal_bytes(key: &Key, side: &str, mut data: Vec<u8>) -> AppResult<String> {
    let nonce: [u8; NONCE_LEN] = random()?;
    cipher(key)?
        .seal_in_place_append_tag(
            Nonce::assume_unique_for_key(nonce),
            Aad::from(side.as_bytes()),
            &mut data,
        )
        .map_err(|_| BAD)?;
    let mut sealed = nonce.to_vec();
    sealed.append(&mut data);
    Ok(encode(&sealed))
}

pub fn open<T: DeserializeOwned>(key: &Key, side: &str, sealed: &str) -> AppResult<T> {
    Ok(serde_json::from_slice(&open_bytes(key, side, sealed)?)?)
}

pub fn open_bytes(key: &Key, side: &str, sealed: &str) -> AppResult<Vec<u8>> {
    let mut bytes = decode(sealed)?;
    if bytes.len() < NONCE_LEN {
        return Err(BAD);
    }
    let mut data = bytes.split_off(NONCE_LEN);
    let nonce = Nonce::try_assume_unique_for_key(&bytes).map_err(|_| BAD)?;
    let plain = cipher(key)?
        .open_in_place(nonce, Aad::from(side.as_bytes()), &mut data)
        .map_err(|_| BAD)?;
    Ok(plain.to_vec())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_opens_with_the_same_key_and_side() {
        let key = [7; 32];
        let sealed = seal(&key, "pc", &"hola").expect("seal");
        assert_eq!(open::<String>(&key, "pc", &sealed).expect("open"), "hola");
        assert!(open::<String>(&key, "phone", &sealed).is_err());
        assert!(open::<String>(&[8; 32], "pc", &sealed).is_err());
        assert!(open::<String>(&key, "pc", "AAAA").is_err());
    }

    /// El mismo caso está en las pruebas de Android: las dos apps deben coincidir.
    #[test]
    fn matches_the_phone() {
        let key = from_code("ABCD2345", b"0123456789abcdef");
        assert_eq!(encode(&key), "lPDrnj+nfHDFxuaVF2xKxSr7W7FSj6LCC4CbDapWtOU=");
        let sealed = "YWJjZGVmZ2hpamtse1R3I5hqq+Tt17urjUFkEgGY33WT";
        assert_eq!(open::<String>(&key, "pc", sealed).expect("open"), "mei");
    }

    #[test]
    fn ecdh_and_opaque_channel_id() {
        let ch = pair_channel_id("ABCD2345");
        // El mismo valor está en las pruebas de Android.
        assert_eq!(ch, "04c16bf305dd9866f64648eee7fd62dc");
        let a = EcdhPair::generate().expect("a");
        let b = EcdhPair::generate().expect("b");
        let (a_pub, b_pub) = (a.public_b64(), b.public_b64());
        assert_eq!(a.agree(&b_pub).expect("ab"), b.agree(&a_pub).expect("ba"));
    }
}
