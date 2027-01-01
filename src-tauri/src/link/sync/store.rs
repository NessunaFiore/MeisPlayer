//! Lo que se recuerda de cada lista igualada.

use std::hash::{DefaultHasher, Hash, Hasher};

use rusqlite::{params, Connection, OptionalExtension};

use super::merge::Pair;
use crate::error::AppResult;
use crate::library::playlists;
use crate::model::Track;

/// Una lista del PC y su gemela en un teléfono.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Row {
    pub pc_list: u32,
    pub phone_list: i64,
    /// El nombre que tenían las dos.
    pub name: String,
    pub pc_digest: String,
    /// Vacía: hay que volver a pedir sus canciones.
    pub phone_digest: String,
}

#[derive(Debug, Clone)]
pub struct PcList {
    pub id: u32,
    pub name: String,
    pub favorites: bool,
    pub source: Option<String>,
    pub tracks: Vec<String>,
}

impl PcList {
    pub fn digest(&self) -> String {
        digest(&self.name, &self.tracks)
    }
}

pub fn digest(name: &str, tracks: &[String]) -> String {
    let mut hasher = DefaultHasher::new();
    (name, tracks).hash(&mut hasher);
    format!("{:016x}", hasher.finish())
}

pub fn pc_lists(c: &mut Connection) -> AppResult<Vec<PcList>> {
    let mut statement =
        c.prepare("SELECT id, name, system_kind, ytmusic_playlist_id FROM playlists ORDER BY id")?;
    let rows = statement.query_map([], |r| {
        Ok(PcList {
            id: r.get(0)?,
            name: r.get(1)?,
            favorites: r.get::<_, Option<String>>(2)?.as_deref() == Some("favorites"),
            source: r.get(3)?,
            tracks: Vec::new(),
        })
    })?;
    let mut lists = rows.collect::<Result<Vec<_>, _>>()?;
    let mut items =
        c.prepare("SELECT track_id FROM playlist_items WHERE playlist_id = ?1 ORDER BY pos")?;
    for list in &mut lists {
        list.tracks = items
            .query_map([list.id], |r| r.get(0))?
            .collect::<Result<_, _>>()?;
    }
    Ok(lists)
}

pub fn rows(c: &mut Connection, device: &str) -> AppResult<Vec<Row>> {
    let mut statement = c.prepare(
        "SELECT pc_list, phone_list, name, pc_digest, phone_digest FROM link_lists WHERE device = ?1",
    )?;
    let rows = statement.query_map([device], |r| {
        Ok(Row {
            pc_list: r.get(0)?,
            phone_list: r.get(1)?,
            name: r.get(2)?,
            pc_digest: r.get(3)?,
            phone_digest: r.get(4)?,
        })
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn save_row(c: &mut Connection, device: &str, row: &Row) -> AppResult<()> {
    c.execute(
        "INSERT OR REPLACE INTO link_lists VALUES(?1, ?2, ?3, ?4, ?5, ?6)",
        params![
            device,
            row.pc_list,
            row.phone_list,
            row.name,
            row.pc_digest,
            row.phone_digest
        ],
    )?;
    Ok(())
}

pub fn remove_row(c: &mut Connection, device: &str, pc_list: u32) -> AppResult<()> {
    let key = params![device, pc_list];
    c.execute(
        "DELETE FROM link_lists WHERE device = ?1 AND pc_list = ?2",
        key,
    )?;
    c.execute(
        "DELETE FROM link_items WHERE device = ?1 AND pc_list = ?2",
        key,
    )?;
    Ok(())
}

pub fn pairs(c: &mut Connection, device: &str, pc_list: u32) -> AppResult<Vec<Pair>> {
    let mut statement = c.prepare(
        "SELECT pc_track, phone_track FROM link_items WHERE device = ?1 AND pc_list = ?2 ORDER BY pos",
    )?;
    let rows = statement.query_map(params![device, pc_list], |r| {
        Ok(Pair {
            pc: r.get(0)?,
            phone: r.get(1)?,
        })
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn save_pairs(c: &mut Connection, device: &str, list: u32, pairs: &[Pair]) -> AppResult<()> {
    let transaction = c.transaction()?;
    transaction.execute(
        "DELETE FROM link_items WHERE device = ?1 AND pc_list = ?2",
        params![device, list],
    )?;
    for (position, pair) in (0u32..).zip(pairs) {
        transaction.execute(
            "INSERT INTO link_items VALUES(?1, ?2, ?3, ?4, ?5)",
            params![device, list, position, pair.pc, pair.phone],
        )?;
    }
    transaction.commit()?;
    Ok(())
}

/// Al desvincular un teléfono las listas se quedan como están.
pub fn forget(c: &mut Connection, device: &str) -> AppResult<()> {
    c.execute("DELETE FROM link_lists WHERE device = ?1", [device])?;
    c.execute("DELETE FROM link_items WHERE device = ?1", [device])?;
    Ok(())
}

/// Crea aquí una lista del teléfono, con su origen si aún no lo tiene otra.
pub fn create(c: &mut Connection, name: &str, source: Option<&str>) -> AppResult<u32> {
    let name = if name.trim().is_empty() {
        "MeisPlayer"
    } else {
        name
    };
    let id = playlists::create(c, name)?;
    c.execute(
        "UPDATE OR IGNORE playlists SET ytmusic_playlist_id = ?2 WHERE id = ?1",
        params![id, source],
    )?;
    Ok(id)
}

/// Aplica en el PC lo que cambió en el teléfono, sobre la lista tal como esté ahora.
pub fn apply(
    c: &mut Connection,
    list: u32,
    name: &str,
    drop: &[String],
    add: Vec<Track>,
) -> AppResult<()> {
    let current: Option<String> = c
        .query_row("SELECT name FROM playlists WHERE id = ?1", [list], |r| {
            r.get(0)
        })
        .optional()?;
    let Some(current) = current else {
        return Ok(());
    };
    if current != name {
        playlists::rename(c, list, name)?;
    }
    if drop.is_empty() && add.is_empty() {
        return Ok(());
    }
    let mut all = playlists::tracks(c, list)?;
    all.retain(|t| !drop.contains(&t.id));
    all.extend(add);
    playlists::replace(c, list, &all)
}
