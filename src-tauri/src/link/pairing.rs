//! Código de un solo uso: caduca a los cinco minutos o al quinto intento fallido.

use std::time::{Duration, Instant};

use super::crypto::{self, Key};
use super::protocol::{Named, PairRequest};
use crate::error::{AppError, AppResult};

/// Sin letras ni números que se confundan entre sí.
const ALPHABET: &[u8; 32] = b"ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const LENGTH: usize = 8;
const LIFE: Duration = Duration::from_secs(5 * 60);
const ATTEMPTS: u8 = 5;

pub struct Pairing {
    pub code: String,
    born: Instant,
    left: u8,
}

/// Letras y números al azar, fáciles de leer.
pub fn random_code<const N: usize>() -> AppResult<String> {
    let pick = |b: &u8| char::from(ALPHABET[usize::from(b % 32)]);
    Ok(crypto::random::<N>()?.iter().map(pick).collect())
}

impl Pairing {
    pub fn new() -> AppResult<Self> {
        Ok(Self {
            code: random_code::<LENGTH>()?,
            born: Instant::now(),
            left: ATTEMPTS,
        })
    }

    pub fn alive(&self) -> bool {
        self.left > 0 && self.born.elapsed() < LIFE
    }

    /// Clave temporal y nombre del teléfono; `extra_salt` añade el secreto ECDH en emparejamiento online.
    pub fn check_with_extra(
        &mut self,
        request: &PairRequest,
        extra_salt: &[u8],
    ) -> AppResult<(Key, String)> {
        if !self.alive() {
            return Err(AppError::AuthRequired);
        }
        self.left -= 1;
        let mut salt = crypto::decode(&request.salt)?;
        if salt.len() < 16 || request.device.is_empty() || request.device.len() > 64 {
            return Err(AppError::InvalidInput("vinculación incompleta"));
        }
        salt.extend_from_slice(extra_salt);
        let key = crypto::from_code(&self.code, &salt);
        let named: Named = crypto::open(&key, "phone", &request.r#box)?;
        Ok((key, named.name.chars().take(40).collect()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn request(code: &str) -> PairRequest {
        let salt = [3u8; 16];
        let named = Named {
            name: "Teléfono".to_owned(),
        };
        PairRequest {
            device: "abc".to_owned(),
            salt: crypto::encode(&salt),
            r#box: crypto::seal(&crypto::from_code(code, &salt), "phone", &named).expect("seal"),
        }
    }

    #[test]
    fn accepts_the_code_and_stops_guessing() {
        let mut pairing = Pairing::new().expect("code");
        assert_eq!(pairing.code.len(), LENGTH);
        let right = request(&pairing.code);
        assert_eq!(
            pairing.check_with_extra(&right, &[]).expect("paired").1,
            "Teléfono"
        );
        let wrong = request("AAAAAAAA");
        for _ in 0..4 {
            assert!(pairing.check_with_extra(&wrong, &[]).is_err());
        }
        assert!(!pairing.alive() && pairing.check_with_extra(&right, &[]).is_err());
    }
}
