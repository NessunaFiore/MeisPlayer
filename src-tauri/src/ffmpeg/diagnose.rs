//! Comprueba que ffmpeg y ffprobe empaquetados arrancan (con sus DLL).

use std::time::Duration;

use serde::Serialize;
use ts_rs::TS;

#[derive(Debug, Serialize, TS)]
#[ts(export)]
pub struct ToolStatus {
    pub name: String,
    pub ok: bool,
    pub version: Option<String>,
}

pub async fn diagnose() -> Vec<ToolStatus> {
    let mut statuses = Vec::new();
    for name in ["ffmpeg", "ffprobe"] {
        let version = version_line(name).await;
        statuses.push(ToolStatus {
            name: name.to_owned(),
            ok: version.is_some(),
            version,
        });
    }
    statuses
}

async fn version_line(name: &str) -> Option<String> {
    let mut command = crate::process::command(name).ok()?;
    command.args(["-hide_banner", "-version"]);
    let output = crate::process::run(command, Duration::from_secs(10))
        .await
        .ok()?;
    if !output.status.success() {
        return None;
    }
    String::from_utf8_lossy(&output.stdout)
        .lines()
        .next()
        .map(str::to_owned)
}
