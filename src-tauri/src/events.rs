//! Salida de eventos; la ventana es una implementación entre otras.

use serde_json::Value;

pub trait EventSink: Send + Sync {
    fn emit(&self, event: &str, payload: Value);
}
