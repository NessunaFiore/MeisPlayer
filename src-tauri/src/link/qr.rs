//! QR de vinculación: dirección y código, para no escribirlos.

use qrcodegen::{QrCode, QrCodeEcc};

/// Filas de unos y ceros. Con la corrección más alta, el icono del centro no estorba.
pub fn rows(address: &str, code: &str) -> Option<Vec<String>> {
    web(&format!("MEIS:{address}:{code}"))
}

/// QR de cualquier texto, por ejemplo la dirección de una party.
pub fn web(text: &str) -> Option<Vec<String>> {
    let qr = QrCode::encode_text(text, QrCodeEcc::High).ok()?;
    let row = |y| {
        (0..qr.size())
            .map(|x| if qr.get_module(x, y) { '1' } else { '0' })
            .collect()
    };
    Some((0..qr.size()).map(row).collect())
}

#[cfg(test)]
mod tests {
    #[test]
    fn the_longest_address_stays_small() {
        let rows = super::rows("192.168.100.200:47813", "ABCD2345").expect("qr");
        assert_eq!(rows.len(), 29);
        assert!(rows.iter().all(|r| r.len() == 29));
    }
}
