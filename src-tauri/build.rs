fn main() {
    // La beta se compila con `tauri.beta.conf.json`; aquí se avisa al código (ver `channel.rs`).
    println!("cargo:rerun-if-env-changed=TAURI_CONFIG");
    let config = std::env::var("TAURI_CONFIG").unwrap_or_default();
    if config.contains("com.nessunafiore.meisplayer.beta") {
        println!("cargo:rustc-env=MEIS_BETA=1");
    }
    tauri_build::build()
}
