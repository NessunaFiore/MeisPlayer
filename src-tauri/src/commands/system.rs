use serde::Serialize;
use ts_rs::TS;

use crate::ffmpeg::ToolStatus;

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct AppInfo {
    pub version: String,
    pub os: String,
    pub arch: String,
    pub webview: Option<String>,
}

#[tauri::command]
pub fn app_info() -> AppInfo {
    AppInfo {
        version: env!("CARGO_PKG_VERSION").to_owned(),
        os: std::env::consts::OS.to_owned(),
        arch: std::env::consts::ARCH.to_owned(),
        webview: tauri::webview_version().ok(),
    }
}

#[tauri::command]
pub async fn ffmpeg_diagnose() -> Vec<ToolStatus> {
    crate::ffmpeg::diagnose().await
}
