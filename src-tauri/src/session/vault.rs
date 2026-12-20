//! Cifrado DPAPI ligado al usuario de Windows y escritura atómica.

use std::path::Path;

use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Cryptography::{
    CryptProtectData, CryptUnprotectData, CRYPTPROTECT_UI_FORBIDDEN, CRYPT_INTEGER_BLOB,
};

use crate::error::{AppError, AppResult};

fn transform(data: &[u8], encrypt: bool) -> AppResult<Vec<u8>> {
    let input = CRYPT_INTEGER_BLOB {
        cbData: u32::try_from(data.len())
            .map_err(|_| AppError::InvalidInput("demasiado grande"))?,
        pbData: data.as_ptr().cast_mut(),
    };
    let mut output = CRYPT_INTEGER_BLOB {
        cbData: 0,
        pbData: std::ptr::null_mut(),
    };
    let null = std::ptr::null();
    // SAFETY: `input` describe un búfer vivo y DPAPI no lo modifica; `output` lo rellena el sistema.
    let done = unsafe {
        if encrypt {
            CryptProtectData(
                &input,
                std::ptr::null(),
                null,
                null.cast(),
                null.cast(),
                CRYPTPROTECT_UI_FORBIDDEN,
                &mut output,
            )
        } else {
            CryptUnprotectData(
                &input,
                std::ptr::null_mut(),
                null,
                null.cast(),
                null.cast(),
                CRYPTPROTECT_UI_FORBIDDEN,
                &mut output,
            )
        }
    };
    if done == 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    // SAFETY: el sistema devolvió `cbData` bytes reservados con LocalAlloc.
    let result =
        unsafe { std::slice::from_raw_parts(output.pbData, output.cbData as usize).to_vec() };
    // SAFETY: se libera una sola vez lo que reservó DPAPI.
    unsafe { LocalFree(output.pbData.cast()) };
    Ok(result)
}

pub fn write(path: &Path, plain: &[u8]) -> AppResult<()> {
    let temporary = path.with_extension("tmp");
    std::fs::write(&temporary, transform(plain, true)?)?;
    std::fs::rename(temporary, path)?;
    Ok(())
}

pub fn read(path: &Path) -> AppResult<Vec<u8>> {
    transform(&std::fs::read(path)?, false)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stores_encrypted_and_reads_back() {
        let path = std::env::temp_dir().join(format!("meis-vault-{}.bin", std::process::id()));
        write(&path, b"secreto-de-prueba").expect("write");
        let raw = std::fs::read(&path).expect("raw");
        assert!(!raw.windows(7).any(|w| w == b"secreto"));
        assert_eq!(read(&path).expect("read"), b"secreto-de-prueba");
        std::fs::remove_file(path).expect("clean");
    }
}
