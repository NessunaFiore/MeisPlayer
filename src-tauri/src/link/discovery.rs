//! El teléfono pregunta en la red "¿hay algún MeisPlayer?" y el PC contesta dónde está.

use tokio::net::UdpSocket;

use crate::error::AppResult;

pub const PORT: u16 = 47_814 + crate::channel::PORT_SHIFT;
const QUESTION: &[u8] = b"MEISPLAYER?";

/// Contesta mientras viva la tarea. La respuesta no lleva nada privado.
pub async fn answer(info: serde_json::Value) -> AppResult<()> {
    let socket = UdpSocket::bind(("0.0.0.0", PORT)).await?;
    let info = serde_json::to_vec(&info)?;
    let mut buffer = [0u8; 64];
    loop {
        // En Windows un destino inalcanzable aparece como error de lectura: se sigue.
        let Ok((size, from)) = socket.recv_from(&mut buffer).await else {
            tokio::time::sleep(std::time::Duration::from_millis(200)).await;
            continue;
        };
        if &buffer[..size] == QUESTION {
            let _ = socket.send_to(&info, from).await;
        }
    }
}

/// Dirección en la red local. No envía nada: solo pregunta qué interfaz usaría.
pub async fn local_address() -> Option<String> {
    let socket = UdpSocket::bind(("0.0.0.0", 0)).await.ok()?;
    socket.connect(("192.0.2.1", 9)).await.ok()?;
    let address = socket.local_addr().ok()?.ip();
    (!address.is_unspecified()).then(|| address.to_string())
}
