use super::*;
use crate::session::cookies::fake_jar;

struct Silent;
impl EventSink for Silent {
    fn emit(&self, _: &str, _: serde_json::Value) {}
}

#[test]
fn persists_across_restarts_and_signs_out() {
    let dir = std::env::temp_dir().join(format!("meis-session-{}", std::process::id()));
    let data = DataDir::at(dir.clone()).expect("data");
    let session = SessionManager::open(&data, Arc::new(Silent));
    assert!(session.sign_in(Jar::default()).is_err());
    session.sign_in(fake_jar()).expect("sign in");
    session
        .set_account("Prueba".to_owned(), Some("foto".to_owned()))
        .expect("name");

    let again = SessionManager::open(&data, Arc::new(Silent));
    assert_eq!(again.status().account_name.as_deref(), Some("Prueba"));
    assert_eq!(again.status().photo_url.as_deref(), Some("foto"));
    assert!(again.headers().is_some());
    again.mark_expired();
    assert!(again.status().expired && again.headers().is_none());
    again.retry();
    assert!(again.headers().is_some());
    again.select_profile("123".to_owned()).expect("profile");
    let third = SessionManager::open(&data, Arc::new(Silent));
    assert_eq!(third.page_id().as_deref(), Some("123"));
    assert!(third.status().profile_chosen && third.status().account_name.is_none());
    // Renovar conserva el canal; entrar de nuevo recuerda el último.
    again.mark_expired();
    again.renew(fake_jar()).expect("renew");
    assert!(!again.status().expired);
    assert_eq!(again.page_id().as_deref(), Some("123"));
    assert!(again.profile_to_settle().is_none());
    again.sign_out().expect("sign out");
    again.sign_in(fake_jar()).expect("sign in again");
    assert!(again.status().profile_chosen && again.page_id().is_none());
    let last = again.profile_to_settle().expect("last profile");
    again.settle_profile(last.clone(), false).expect("foreign");
    assert!(!again.status().profile_chosen);
    again.sign_in(fake_jar()).expect("sign in once more");
    again.settle_profile(last, true).expect("own");
    assert_eq!(again.page_id().as_deref(), Some("123"));
    again.sign_out().expect("sign out");
    assert!(!again.status().connected && !data.session().exists());
    std::fs::remove_dir_all(dir).expect("clean");
}
