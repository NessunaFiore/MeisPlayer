//! What an old mailbox still has to say when the group changes its key.

use std::sync::Mutex;

use super::client::Client;
use super::engine::{lock, now_ms};
use super::group::Group;
use super::state::Shared;
use crate::error::AppResult;

/// Leaves the notice in the old mailboxes. Without internet it is tried again next time.
pub async fn tell(group: &Mutex<Group>, client: &Client) -> AppResult<()> {
    loop {
        let owed = lock(group).owed();
        let Some((old, owed)) = owed else {
            return Ok(());
        };
        let mut notice = Shared {
            moved: owed.boxes.clone(),
            ..Shared::default()
        };
        // Also read by the one that was removed: an empty notice would not look like one.
        notice.moved.insert(String::new(), String::new());
        let copy = old.seal(&notice)?;
        client.close(&old.keys, &old.device, copy, now_ms()).await?;
        lock(group).told(&owed)?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sync::testing::{group, stand_in};

    fn owes(group: &Mutex<Group>) -> bool {
        lock(group).owed().is_some()
    }

    #[tokio::test]
    async fn a_notice_without_internet_waits_and_is_told_later() {
        let (client, mailbox) = stand_in().await;
        let mut one = group("owed");
        one.create().expect("create");
        let first = one.link().expect("link");
        one.renew(|key| [("phone".to_owned(), key.to_owned())].into())
            .expect("renew");
        assert_ne!(
            first,
            one.link().expect("link"),
            "new data never goes to the old key"
        );
        let one = Mutex::new(one);
        mailbox.refuse(true);
        assert!(tell(&one, &client).await.is_err());
        assert!(owes(&one));
        // Another phone is removed before the first notice got out.
        lock(&one)
            .renew(|key| [("phone".to_owned(), key.to_owned())].into())
            .expect("renew");
        let link = lock(&one).link().expect("link");
        let (_, owed) = lock(&one).owed().expect("owed");
        assert_eq!(
            owed.boxes["phone"], link,
            "the oldest notice has the latest key"
        );
        mailbox.refuse(false);
        let (client, _) = stand_in().await;
        tell(&one, &client).await.expect("told");
        assert!(!owes(&one));
    }

    /// Needs `npm run dev` in `party-server`.
    #[tokio::test]
    #[ignore = "needs a local sync server"]
    async fn a_removed_phone_cannot_undo_it_on_a_real_server() {
        let client = Client::new(reqwest::Client::new());
        let (mut one, mut gone) = (group("closing"), group("gone"));
        one.create().expect("create");
        gone.join(&one.link().expect("link")).expect("join");
        let gone = gone.session().expect("session");
        one.renew(|_| [("phone".to_owned(), "box".to_owned())].into())
            .expect("renew");
        tell(&Mutex::new(one), &client).await.expect("told");
        let (keys, device, at) = (&gone.keys, &gone.device, now_ms());
        client.delete(keys, device, at).await.expect("ignored");
        let copy = Some(gone.seal(&Shared::default()).expect("seal"));
        let reply = client
            .exchange(keys, device, &Default::default(), copy, at)
            .await
            .expect("notice");
        assert_eq!(reply.slots.len(), 1);
        let data = reply.slots[0].data.as_ref().expect("data");
        let notice: Shared = gone.unseal(&reply.slots[0].device, data).expect("open");
        assert_eq!(notice.moved["phone"], "box");
    }
}
