use super::*;

#[test]
fn finds_the_watched_folder_of_a_download() {
    let folders = [r"C:\Musica".to_owned()];
    let found = owner(&folders, Path::new(r"c:\musica\Nuevas\a.mp3")).expect("dentro");
    assert_eq!(found.0, folders[0]);
    assert_eq!(found.1, Path::new(r"C:\Musica\Nuevas\a.mp3"));
    // Un nombre parecido no es la misma carpeta.
    assert!(owner(&folders, Path::new(r"C:\Musica 2\a.mp3")).is_none());
}

#[derive(Default)]
struct Heard(std::sync::Mutex<Vec<serde_json::Value>>);
impl EventSink for Heard {
    fn emit(&self, _: &str, payload: serde_json::Value) {
        self.0.lock().expect("avisos").push(payload);
    }
}

#[tokio::test]
async fn a_scan_that_fails_still_reports_that_it_ended() {
    let root = std::env::temp_dir().join(format!("meis-scan-{}", std::process::id()));
    std::fs::create_dir_all(&root).expect("carpeta");
    let db = Db::open(&root.join("test.db")).expect("db");
    // Una fila ilegible hace fallar el repaso de portadas, al final del recorrido.
    db.call(|c| {
        c.execute(
            "INSERT INTO tracks VALUES('x', 'x', x'00', '', '', '', 0, 0, 0, '')",
            [],
        )?;
        Ok(())
    })
    .await
    .expect("fila");
    let heard = Arc::new(Heard::default());
    let scanner = Scanner::new(db, root.clone(), heard.clone());
    let result = scanner.scan(root.to_string_lossy().into_owned()).await;
    assert!(result.is_err());
    let events = heard.0.lock().expect("avisos");
    assert_eq!(events.last().map(|e| e["done"] == true), Some(true));
    let _ = std::fs::remove_dir_all(&root);
}
