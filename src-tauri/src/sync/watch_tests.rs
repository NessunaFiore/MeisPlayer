use super::*;
use crate::sync::local::tests::database;

#[test]
fn nothing_happening_never_asks_the_server() {
    let mut watch = Watch::default();
    watch.done(0, "a".to_owned());
    for playing in [false, true] {
        let mut all_day = (0..DAY / SECOND).step_by(3);
        assert!(!all_day.any(|s| watch.look(s * SECOND, "a", playing)));
    }
}

#[test]
fn several_changes_travel_together() {
    let mut watch = Watch::default();
    watch.done(0, "a".to_owned());
    let start = 10 * MINUTE;
    assert!(!watch.look(start, "b", false));
    assert!(!watch.look(start + 6 * SECOND, "c", false));
    assert!(!watch.look(start + 9 * SECOND, "c", false));
    assert!(watch.look(start + 12 * SECOND, "c", false));
    watch.done(start + 12 * SECOND, "c".to_owned());
    // The next one right away waits for its turn.
    assert!(!watch.look(start + 15 * SECOND, "d", false));
    assert!(!watch.look(start + 24 * SECOND, "d", false));
    assert!(watch.look(start + 27 * SECOND, "d", false));
}

#[test]
fn changing_things_without_stopping_waits_more_each_time() {
    let mut watch = Watch::default();
    let mut syncs = 0;
    // Half an hour adding a song every nine seconds.
    for s in (0..30 * 60).step_by(3) {
        let lists = (s / 9).to_string();
        if watch.look(s * SECOND, &lists, false) {
            watch.done(s * SECOND, lists);
            syncs += 1;
        }
    }
    assert!((5..=11).contains(&syncs), "{syncs}");
    // Something on its own, later, goes at once.
    let later = 60 * MINUTE;
    watch.look(later, "x", false);
    assert!(watch.look(later + 6 * SECOND, "x", false));
}

#[test]
fn a_failure_is_tried_again_a_few_times() {
    let mut watch = Watch::default();
    let mut tries = 0;
    watch.failed(0, "a".to_owned());
    for s in (0..DAY / SECOND).step_by(3) {
        if watch.look(s * SECOND, "a", false) {
            watch.failed(s * SECOND, "a".to_owned());
            tries += 1;
        }
    }
    assert_eq!(tries, 6);
    watch.merged(DAY, "a".to_owned(), false, 0);
    watch.look(DAY + MINUTE, "b", false);
    assert!(
        watch.look(DAY + MINUTE + 6 * SECOND, "b", false),
        "and then as always"
    );
}

#[test]
fn starting_always_asks_unless_it_was_seconds_ago() {
    let mut watch = Watch::default();
    assert!(watch.started(0));
    watch.restore(10 * MINUTE, 11 * MINUTE, String::new());
    assert!(!watch.started(10 * MINUTE + 5 * SECOND));
    assert!(watch.started(10 * MINUTE + 20 * SECOND));
}

#[test]
fn pausing_syncs_soon_but_not_every_time() {
    let mut watch = Watch::default();
    watch.done(0, "a".to_owned());
    let start = 20 * MINUTE;
    watch.look(start, "a", true);
    assert!(!watch.look(start + SECOND, "a", false));
    // Playing again: it was not leaving.
    assert!(!watch.look(start + 2 * SECOND, "a", true));
    assert!(!watch.look(start + 9 * SECOND, "a", true));
    watch.look(start + 10 * SECOND, "a", false);
    assert!(watch.look(start + 13 * SECOND, "a", false));
    watch.done(start + 13 * SECOND, "a".to_owned());
    watch.look(start + 15 * SECOND, "a", true);
    watch.look(start + 20 * SECOND, "a", false);
    assert!(
        watch.look(start + 30 * SECOND, "a", false),
        "pausing is often leaving"
    );
    watch.done(start + 13 * SECOND, "a".to_owned());
    watch.spent = 25;
    watch.look(start + 20 * SECOND, "a", true);
    watch.look(start + 30 * SECOND, "a", false);
    assert!(!watch.look(start + 4 * MINUTE, "a", false));
    assert!(watch.look(start + 6 * MINUTE, "a", false));
}

#[test]
fn coming_back_to_the_window_asks_at_most_every_five_minutes() {
    let mut watch = Watch::default();
    assert!(!watch.opened(0), "starting is not coming back");
    watch.done(0, String::new());
    assert!(!watch.opened(4 * MINUTE));
    assert!(watch.opened(5 * MINUTE));
}

#[test]
fn the_allowance_is_per_day_and_leaves_some_for_the_user() {
    let mut db = database();
    for _ in 0..DAILY {
        assert!(spend(&mut db, 5, false).expect("spend"));
    }
    assert!(!spend(&mut db, 6, false).expect("spend"));
    for _ in 0..EXTRA {
        assert!(spend(&mut db, 7, true).expect("spend"));
    }
    assert!(!spend(&mut db, 8, true).expect("spend"));
    assert!(spend(&mut db, DAY, false).expect("spend"));
}
