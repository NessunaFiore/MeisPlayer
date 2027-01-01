//! Recordar cómo quedó una lista cuando el teléfono confirma los cambios.

use super::merge::{arrange, Pair};
use super::session::Flight;
use super::store::{self, Row};
use super::ListSync;
use crate::error::AppResult;

impl ListSync {
    /// El teléfono ya aplicó los cambios: se recuerda cómo quedó.
    pub(super) async fn confirm(
        &self,
        device: &str,
        flight: Flight,
        id: i64,
        before: String,
        digest: String,
        keys: Vec<Option<String>>,
    ) -> AppResult<()> {
        if id == 0 || keys.len() != flight.added.len() {
            return Ok(());
        }
        let device = device.to_owned();
        self.finder
            .db
            .call(move |c| {
                let mut pairs = store::pairs(c, &device, flight.list)?;
                let gone = &flight.dropped;
                pairs.retain(|p| !p.phone.as_ref().is_some_and(|k| gone.contains(k)));
                let mut failed = false;
                for (pc, key) in flight.added.into_iter().zip(keys) {
                    if key.as_deref() == Some("") {
                        failed = true;
                        continue;
                    }
                    pairs.push(Pair {
                        pc: Some(pc),
                        phone: key,
                    });
                }
                arrange(&mut pairs, &flight.order);
                store::save_pairs(c, &device, flight.list, &pairs)?;
                let whole = before == flight.based && !flight.incomplete;
                let row = Row {
                    pc_list: flight.list,
                    phone_list: id,
                    name: flight.name,
                    pc_digest: if failed {
                        String::new()
                    } else {
                        flight.pc_digest
                    },
                    // Si cambió entre medias, se vuelven a pedir sus canciones.
                    phone_digest: if whole { digest } else { String::new() },
                };
                store::save_row(c, &device, &row)
            })
            .await
    }
}
