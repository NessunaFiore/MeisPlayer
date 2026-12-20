//! Ejecución de sidecars sin ventana de consola y con tiempo límite.

use std::path::PathBuf;
use std::process::{Output, Stdio};
use std::time::Duration;

use tokio::io::{AsyncBufReadExt, AsyncReadExt, BufReader};
use tokio::process::Command;

use crate::error::{AppError, AppResult};

#[cfg(windows)]
mod job;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// Los sidecars se instalan junto al ejecutable de la aplicación.
pub fn sidecar(name: &str) -> AppResult<PathBuf> {
    let exe = std::env::current_exe()?;
    let dir = exe
        .parent()
        .ok_or_else(|| AppError::Internal("ejecutable sin carpeta".to_owned()))?;
    Ok(dir.join(format!("{name}.exe")))
}

pub fn command(name: &str) -> AppResult<Command> {
    Ok(at(&sidecar(name)?))
}

/// Orden sin consola para un ejecutable concreto.
pub fn at(program: &std::path::Path) -> Command {
    let mut command = Command::new(program);
    command.stdin(Stdio::null()).kill_on_drop(true);
    #[cfg(windows)]
    command.creation_flags(CREATE_NO_WINDOW);
    command
}

/// Ejecuta hasta el final. Si vence el plazo o se cierra la aplicación,
/// muere el sidecar junto con los procesos que haya lanzado.
pub async fn run(mut command: Command, limit: Duration) -> AppResult<Output> {
    command.stdout(Stdio::piped()).stderr(Stdio::piped());
    let child = command.spawn()?;
    #[cfg(windows)]
    let _tree = job::Job::adopt(&child)?;
    Ok(tokio::time::timeout(limit, child.wait_with_output())
        .await
        .map_err(|_| AppError::Network("el proceso tardó demasiado".to_owned()))??)
}

/// Como `run`, pero entrega la salida línea a línea mientras el proceso trabaja.
/// Devuelve si terminó bien y lo que escribió por el canal de errores.
pub async fn stream(
    mut command: Command,
    limit: Duration,
    mut line: impl FnMut(&str),
) -> AppResult<(bool, String)> {
    command.stdout(Stdio::piped()).stderr(Stdio::piped());
    let mut child = command.spawn()?;
    #[cfg(windows)]
    let _tree = job::Job::adopt(&child)?;
    let missing = || AppError::Internal("proceso sin salida".to_owned());
    let output = child.stdout.take().ok_or_else(missing)?;
    let mut errors = child.stderr.take().ok_or_else(missing)?;
    let work = async {
        let mut lines = BufReader::new(output).lines();
        let read_lines = async {
            while let Ok(Some(text)) = lines.next_line().await {
                line(&text);
            }
        };
        let mut failure = String::new();
        let ((), read) = tokio::join!(read_lines, errors.read_to_string(&mut failure));
        // Salida no válida como UTF-8: basta con saber cómo terminó.
        drop(read);
        AppResult::Ok((child.wait().await?.success(), failure))
    };
    tokio::time::timeout(limit, work)
        .await
        .map_err(|_| AppError::Network("el proceso tardó demasiado".to_owned()))?
}
