use serde_json::Value;
use tauri::{AppHandle, Emitter};

use crate::events::EventSink;

pub struct WindowEvents(pub AppHandle);

impl EventSink for WindowEvents {
    fn emit(&self, event: &str, payload: Value) {
        if let Err(error) = self.0.emit(event, payload) {
            tracing::warn!(%error, event, "no se pudo emitir");
        }
    }
}
