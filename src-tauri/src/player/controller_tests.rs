use super::*;
use crate::model::TrackRef;

fn controller(count: usize) -> Controller {
    let tracks = (0..count)
        .map(|n| Track {
            id: format!("ytmusic:{n}"),
            source: TrackRef::Stream {
                video_id: n.to_string(),
            },
            title: n.to_string(),
            artists: vec![],
            album: None,
            duration_ms: Some(200_000),
            cover_url: None,
            cover_key: None,
        })
        .collect();
    let mut controller = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
    controller.replace(tracks, 0, true);
    controller
}

#[test]
fn duration_is_known_before_playing() {
    let c = controller(2);
    assert_eq!(c.state().duration_ms, Some(200_000));
    assert_eq!(c.state().status, PlayerStatus::Loading);
}

#[test]
fn ignores_reports_from_an_older_load() {
    let mut c = controller(2);
    let old = c.generation;
    c.next();
    assert!(c.report(old, PlayerStatus::Playing, 5000, None).is_empty());
    assert!(c.ended(old).is_empty());
}

#[test]
fn preloads_next_once_and_advances_at_end() {
    let mut c = controller(2);
    let preloads = |effects: &[Effect]| {
        effects
            .iter()
            .filter(|e| matches!(e, Effect::Preload(_)))
            .count()
    };
    let first = c.report(c.generation, PlayerStatus::Playing, 100, None);
    let second = c.report(c.generation, PlayerStatus::Playing, 200, None);
    assert_eq!((preloads(&first), preloads(&second)), (1, 0));
    c.ended(c.generation);
    assert_eq!(c.state().item.map(|i| i.track.title), Some("1".to_owned()));
    assert!(c.ended(c.generation).contains(&Effect::Stop));
}

#[test]
fn previous_seeks_to_start_when_advanced() {
    let mut c = controller(2);
    c.report(c.generation, PlayerStatus::Playing, 4000, None);
    assert!(c.previous().contains(&Effect::Seek(0)));
}

#[test]
fn restored_session_loads_only_on_play() {
    let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
    c.playlist.replace(
        controller(1)
            .state()
            .item
            .into_iter()
            .map(|i| i.track)
            .collect(),
        0,
    );
    c.restored(42_000);
    assert!(!c.ready().iter().any(|e| matches!(e, Effect::Load { .. })));
    assert!(c.play().contains(&Effect::Load {
        start_ms: 42_000,
        autoplay: true
    }));
}

#[test]
fn removing_the_current_track_loads_the_next() {
    let mut c = controller(3);
    let id = c.state().item.map(|i| i.item_id).unwrap_or_default();
    let effects = c.edit(|q| {
        q.remove(&id);
    });
    assert!(effects.iter().any(|e| matches!(e, Effect::Load { .. })));
}

#[test]
fn skips_failed_track_up_to_three_times_and_stops() {
    let mut c = controller(5);
    for expected in ["1", "2", "3"] {
        let effects = c.failed(c.generation, "not_found", false);
        assert!(effects
            .iter()
            .any(|e| matches!(e, Effect::Load { autoplay: true, .. })));
        assert_eq!(
            c.state().item.map(|i| i.track.title),
            Some(expected.to_owned())
        );
    }
    // Cuarto fallo seguido: se detiene en error para no recorrer toda la cola sin conexión.
    c.failed(c.generation, "not_found", false);
    assert_eq!(c.state().status, PlayerStatus::Error);
    assert_eq!(c.state().item.map(|i| i.track.title), Some("3".to_owned()));
}

#[test]
fn does_not_skip_when_paused_repeat_one_or_in_room() {
    let mut paused = controller(3);
    paused.pause();
    paused.failed(paused.generation, "not_found", false);
    assert_eq!(paused.state().status, PlayerStatus::Error);
    assert_eq!(
        paused.state().item.map(|i| i.track.title),
        Some("0".to_owned())
    );

    let mut repeat_one = controller(3);
    repeat_one.edit(|q| q.set_repeat(crate::model::RepeatMode::One));
    repeat_one.failed(repeat_one.generation, "not_found", false);
    assert_eq!(repeat_one.state().status, PlayerStatus::Error);
    assert_eq!(
        repeat_one.state().item.map(|i| i.track.title),
        Some("0".to_owned())
    );

    let mut party = controller(3);
    party.failed(party.generation, "not_found", true);
    assert_eq!(party.state().status, PlayerStatus::Error);
    assert_eq!(
        party.state().item.map(|i| i.track.title),
        Some("0".to_owned())
    );
}

#[test]
fn resets_error_skip_counter_after_playing() {
    let mut c = controller(6);
    c.failed(c.generation, "not_found", false);
    c.failed(c.generation, "not_found", false);
    assert_eq!(c.state().item.map(|i| i.track.title), Some("2".to_owned()));
    c.report(c.generation, PlayerStatus::Playing, 1000, None);
    // Tras reproducir bien, vuelve a tener 3 saltos disponibles.
    for expected in ["3", "4", "5"] {
        c.failed(c.generation, "not_found", false);
        assert_eq!(
            c.state().item.map(|i| i.track.title),
            Some(expected.to_owned())
        );
    }
}

#[test]
fn skipping_while_paused_does_not_start_the_music() {
    let mut c = controller(3);
    c.pause();
    c.pass(true);
    let state = c.state();
    assert_eq!(state.item.map(|i| i.track.title), Some("1".to_owned()));
    assert_eq!((state.status, state.position_ms), (PlayerStatus::Paused, 0));
    c.pass(false);
    assert_eq!(c.state().status, PlayerStatus::Paused);
    assert!(c.play().contains(&Effect::Load {
        start_ms: 0,
        autoplay: true
    }));
    // Sonando, la siguiente también suena.
    c.pass(true);
    assert_eq!(c.state().status, PlayerStatus::Loading);
}
