//! Cabecera `Authorization` que exige InnerTube con sesión.

use sha1::{Digest, Sha1};

pub const ORIGIN: &str = "https://music.youtube.com";

pub fn authorization(sapisid: &str, timestamp: u64) -> String {
    let digest = Sha1::digest(format!("{timestamp} {sapisid} {ORIGIN}"));
    let hex: String = digest.iter().map(|b| format!("{b:02x}")).collect();
    format!("SAPISIDHASH {timestamp}_{hex}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn has_timestamp_and_sha1() {
        let header = authorization("abc", 1_700_000_000);
        assert!(header.starts_with("SAPISIDHASH 1700000000_"));
        assert_eq!(header.len(), "SAPISIDHASH 1700000000_".len() + 40);
    }
}
