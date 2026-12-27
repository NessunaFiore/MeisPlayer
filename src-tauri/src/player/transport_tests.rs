use std::collections::HashSet;

use super::*;
use crate::model::TrackRef;

fn track(n: usize) -> Track {
    Track {
        id: format!("ytmusic:{n}"),
        source: TrackRef::Stream {
            video_id: n.to_string(),
        },
        title: format!("t{n}"),
        artists: vec![],
        album: None,
        duration_ms: Some(1000),
        cover_url: None,
        cover_key: None,
    }
}

fn list(count: usize) -> PlayQueue {
    let mut queue = PlayQueue::new(fastrand::Rng::with_seed(7));
    queue.replace((0..count).map(track).collect(), 0);
    queue
}

fn title(queue: &PlayQueue) -> &str {
    queue
        .queue()
        .current()
        .map_or("", |i| i.track.title.as_str())
}

#[test]
fn advances_and_stops_at_the_end() {
    let mut q = list(2);
    assert_eq!(q.advance(true), Move::Changed);
    assert_eq!(q.advance(true), Move::End);
    assert_eq!(title(&q), "t1");
}

#[test]
fn repeat_modes() {
    let mut q = list(2);
    q.set_repeat(RepeatMode::One);
    assert_eq!(q.advance(true), Move::Restart);
    assert_eq!(q.advance(false), Move::Changed);
    q.set_repeat(RepeatMode::All);
    assert_eq!(q.advance(true), Move::Changed);
    assert_eq!(title(&q), "t0");
}

#[test]
fn previous_restarts_after_three_seconds() {
    let mut q = list(3);
    q.advance(false);
    assert_eq!(q.retreat(3001), Move::Restart);
    assert_eq!(q.retreat(1000), Move::Changed);
    assert_eq!(title(&q), "t0");
    assert_eq!(q.retreat(0), Move::Restart);
    q.set_repeat(RepeatMode::All);
    assert_eq!(q.retreat(0), Move::Changed);
    assert_eq!(title(&q), "t2");
}

#[test]
fn shuffle_plays_everything_once_per_cycle() {
    let mut q = list(12);
    q.set_shuffle(true);
    q.set_repeat(RepeatMode::All);
    assert_eq!(title(&q), "t0");
    let mut seen = HashSet::from([title(&q).to_owned()]);
    for _ in 1..12 {
        q.advance(true);
        assert!(
            seen.insert(title(&q).to_owned()),
            "repetida antes de agotar"
        );
    }
    let last = title(&q).to_owned();
    q.advance(true);
    assert_ne!(title(&q), last);
}

#[test]
fn play_next_keeps_consecutive_order_even_when_shuffled() {
    for shuffle in [false, true] {
        let mut q = list(5);
        q.set_shuffle(shuffle);
        q.play_next(vec![track(10)]);
        q.play_next(vec![track(11)]);
        q.advance(true);
        assert_eq!(title(&q), "t10");
        q.advance(true);
        assert_eq!(title(&q), "t11");
    }
}

#[test]
fn play_next_forgets_what_was_skipped() {
    let mut q = list(4);
    q.play_next(vec![track(10)]);
    let last = q.queue().ids().pop().expect("última");
    q.move_item(&last, 2);
    q.jump(&last);
    q.play_next(vec![track(11)]);
    q.advance(true);
    assert_eq!(title(&q), "t11");
}

#[test]
fn play_now_goes_first_even_after_play_next() {
    let mut q = list(3);
    q.play_next(vec![track(10)]);
    q.play_now(track(11));
    assert_eq!(title(&q), "t11");
    q.advance(true);
    assert_eq!(title(&q), "t10");
}

#[test]
fn remove_and_move() {
    let mut q = list(3);
    let ids = q.queue().ids();
    assert!(q.remove(&ids[0]));
    assert_eq!(title(&q), "t1");
    assert!(q.move_item(&ids[2], 0));
    assert_eq!(q.snapshot(1).items[0].track.title, "t2");
    assert_eq!(q.advance(true), Move::End);
}

#[test]
fn add_appends_and_peek_matches_advance() {
    let mut q = list(1);
    assert_eq!(q.peek_next(), None);
    q.add(vec![track(1)]);
    let next = q.peek_next().map(str::to_owned);
    q.advance(true);
    assert_eq!(q.queue().current_id(), next.as_deref());
}
