use std::path::Path;
use std::time::Duration;

use crate::error::{AppError, AppResult};

/// Convierte sin pérdida los formatos que el motor de audio no reproduce.
pub async fn to_flac(source: &Path, target: &Path) -> AppResult<()> {
    let mut command = crate::process::command("ffmpeg")?;
    command
        .args(["-v", "error", "-y", "-i"])
        .arg(source)
        .args(["-vn", "-c:a", "flac", "-f", "flac"])
        .arg(target);
    let output = crate::process::run(command, Duration::from_secs(300)).await?;
    if !output.status.success() {
        return Err(AppError::Ffmpeg("no se pudo convertir".to_owned()));
    }
    Ok(())
}
