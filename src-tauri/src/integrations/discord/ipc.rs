//! Tubería local de Discord: cabecera de 8 bytes (orden y longitud) y JSON.

use std::fs::{File, OpenOptions};
use std::io::{self, Read, Write};

use serde_json::{json, Value};

pub struct Pipe(File);

impl Pipe {
    pub fn connect(client_id: &str) -> io::Result<Self> {
        let file = (0..10)
            .find_map(|n| {
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .open(format!(r"\\.\pipe\discord-ipc-{n}"))
                    .ok()
            })
            .ok_or_else(|| io::Error::from(io::ErrorKind::NotFound))?;
        let mut pipe = Self(file);
        pipe.exchange(0, &json!({ "v": 1, "client_id": client_id }))?;
        Ok(pipe)
    }

    /// Envía y consume la respuesta, para no llenar la tubería.
    fn exchange(&mut self, op: u32, body: &Value) -> io::Result<()> {
        self.0.write_all(&frame(op, body))?;
        let mut header = [0u8; 8];
        self.0.read_exact(&mut header)?;
        let length = u32::from_le_bytes([header[4], header[5], header[6], header[7]]);
        io::copy(&mut (&mut self.0).take(u64::from(length)), &mut io::sink())?;
        Ok(())
    }

    /// `None` borra la actividad.
    pub fn set(&mut self, activity: Option<&Value>, nonce: u64) -> io::Result<()> {
        let body = json!({
            "cmd": "SET_ACTIVITY",
            "args": { "pid": std::process::id(), "activity": activity },
            "nonce": nonce.to_string(),
        });
        self.exchange(1, &body)
    }
}

fn frame(op: u32, body: &Value) -> Vec<u8> {
    let text = body.to_string().into_bytes();
    let mut out = op.to_le_bytes().to_vec();
    out.extend((text.len() as u32).to_le_bytes());
    out.extend(text);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frames_carry_length() {
        let bytes = frame(1, &json!({ "a": 1 }));
        assert_eq!(&bytes[..8], &[1, 0, 0, 0, 7, 0, 0, 0]);
    }
}
