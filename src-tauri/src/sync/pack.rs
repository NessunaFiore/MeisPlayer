//! Compressed, then encrypted: the history would not fit in the server's limit otherwise.

use std::io::{Read, Write};

use flate2::read::GzDecoder;
use flate2::write::GzEncoder;
use flate2::Compression;
use serde::de::DeserializeOwned;
use serde::Serialize;

use crate::error::{AppError, AppResult};
use crate::link::crypto::{self, Key};

/// Far above any real state; stops a blob that would inflate without end.
const LARGEST: u64 = 32 << 20;

pub fn seal(key: &Key, device: &str, state: &impl Serialize) -> AppResult<String> {
    let mut gzip = GzEncoder::new(Vec::new(), Compression::default());
    gzip.write_all(&serde_json::to_vec(state)?)?;
    crypto::seal_bytes(key, device, gzip.finish()?)
}

pub fn open<T: DeserializeOwned>(key: &Key, device: &str, sealed: &str) -> AppResult<T> {
    let packed = crypto::open_bytes(key, device, sealed)?;
    let mut plain = Vec::new();
    GzDecoder::new(packed.as_slice())
        .take(LARGEST)
        .read_to_end(&mut plain)?;
    serde_json::from_slice(&plain).map_err(|_| AppError::InvalidInput("estado no válido"))
}
