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

fn title(c: &Controller) -> String {
    c.state().item.map(|i| i.track.title).unwrap_or_default()
}

fn fail(c: &mut Controller) -> Vec<Effect> {
    c.failed(c.generation, "source_unavailable")
}

#[test]
fn skips_a_track_that_cannot_play() {
    let mut c = controller(3);
    let effects = fail(&mut c);
    assert_eq!(title(&c), "1");
    assert_eq!(c.state().status, PlayerStatus::Loading);
    assert!(effects.contains(&Effect::Queue));
}

#[test]
fn stops_after_too_many_failures_in_a_row() {
    let mut c = controller(10);
    for _ in 0..4 {
        fail(&mut c);
    }
    assert_eq!(title(&c), "3");
    assert_eq!(c.state().status, PlayerStatus::Error);
}

#[test]
fn a_track_that_plays_restores_the_skip_budget() {
    let mut c = controller(10);
    for _ in 0..3 {
        fail(&mut c);
    }
    c.report(c.generation, PlayerStatus::Playing, 100, None);
    fail(&mut c);
    assert_eq!(title(&c), "4");
}

#[test]
fn keeps_the_error_on_the_last_track() {
    let mut c = controller(1);
    fail(&mut c);
    assert_eq!(c.state().status, PlayerStatus::Error);
}

#[test]
fn does_not_skip_while_paused() {
    let mut c = controller(3);
    c.pause();
    fail(&mut c);
    assert_eq!(title(&c), "0");
    assert_eq!(c.state().status, PlayerStatus::Error);
}
