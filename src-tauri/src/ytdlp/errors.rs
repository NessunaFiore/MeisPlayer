//! Traduce la salida de error de yt-dlp a un error de la aplicación.

use crate::error::AppError;

pub fn classify(stderr: &str) -> AppError {
    let text = stderr.to_lowercase();
    let has = |needles: &[&str]| needles.iter().any(|needle| text.contains(needle));
    if has(&["confirm your age", "age-restricted", "age restricted"]) {
        AppError::AgeRestricted
    } else if has(&[
        "sign in to confirm",
        "login required",
        "members-only",
        "private video",
    ]) {
        AppError::AuthRequired
    } else if has(&["video unavailable", "not available", "has been removed"]) {
        AppError::SourceUnavailable
    } else if has(&[
        "nsig",
        "signature extraction",
        "please update",
        "unable to extract",
    ]) {
        AppError::YtdlpOutdated
    } else {
        AppError::Network("yt-dlp no pudo resolver el audio".to_owned())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn classifies_known_messages() {
        let code = |s| classify(s).code();
        assert_eq!(code("Sign in to confirm your age"), "age_restricted");
        assert_eq!(code("Sign in to confirm you're not a bot"), "auth_required");
        assert_eq!(code("ERROR: Video unavailable"), "source_unavailable");
        assert_eq!(code("connection reset"), "network");
    }
}
