//! El árbol de respuesta cambia a menudo: los nodos se buscan por nombre.

mod items;
mod page;

pub use items::panel_track;
pub use page::{entries, page};

use serde_json::Value;

/// Todos los valores bajo cualquiera de esas claves, respetando el orden de las listas.
pub fn collect<'a>(node: &'a Value, names: &[&str], found: &mut Vec<(&'a str, &'a Value)>) {
    match node {
        Value::Object(map) => {
            for (key, value) in map {
                if names.contains(&key.as_str()) {
                    found.push((key, value));
                } else {
                    collect(value, names, found);
                }
            }
        }
        Value::Array(list) => list.iter().for_each(|value| collect(value, names, found)),
        _ => {}
    }
}

pub fn first<'a>(node: &'a Value, name: &str) -> Option<&'a Value> {
    let mut found = Vec::new();
    collect(node, &[name], &mut found);
    found.first().map(|(_, value)| *value)
}

pub fn runs(node: &Value) -> &[Value] {
    node["runs"].as_array().map_or(&[], Vec::as_slice)
}

pub fn text(node: &Value) -> String {
    runs(node)
        .iter()
        .filter_map(|run| run["text"].as_str())
        .collect()
}

pub fn page_type(endpoint: &Value) -> &str {
    endpoint["browseEndpoint"]["browseEndpointContextSupportedConfigs"]
        ["browseEndpointContextMusicConfig"]["pageType"]
        .as_str()
        .unwrap_or_default()
}

/// La miniatura mayor de cualquier envoltorio.
pub fn cover(node: &Value) -> Option<String> {
    first(node, "thumbnails")?.as_array()?.last()?["url"]
        .as_str()
        .map(str::to_owned)
}

pub fn duration_ms(text: &str) -> Option<u32> {
    if !text.contains(':') {
        return None;
    }
    text.split(':')
        .try_fold(0u32, |total, part| {
            Some(total * 60 + part.parse::<u32>().ok()?)
        })
        .map(|seconds| seconds * 1000)
}
