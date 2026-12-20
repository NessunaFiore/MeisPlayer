//! Qué expulsar: lo usado hace más tiempo, nunca lo que está en uso.

pub struct Candidate {
    pub key: String,
    pub size: u64,
    pub last_access: i64,
}

pub fn evictions(mut entries: Vec<Candidate>, limit: u64, pinned: &[String]) -> Vec<String> {
    let mut total: u64 = entries.iter().map(|entry| entry.size).sum();
    entries.sort_by_key(|entry| entry.last_access);
    let mut removed = Vec::new();
    for entry in entries {
        if total <= limit {
            break;
        }
        if pinned.contains(&entry.key) {
            continue;
        }
        total -= entry.size;
        removed.push(entry.key);
    }
    removed
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entry(key: &str, size: u64, last_access: i64) -> Candidate {
        Candidate {
            key: key.to_owned(),
            size,
            last_access,
        }
    }

    #[test]
    fn removes_oldest_until_it_fits_and_keeps_pinned() {
        let gib = 1024 * 1024 * 1024;
        let entries = vec![entry("b", gib, 2), entry("a", gib, 1), entry("c", gib, 3)];
        assert_eq!(evictions(entries, 2 * gib, &[]), ["a"]);
        let entries = vec![entry("a", gib, 1), entry("b", gib, 2), entry("c", gib, 3)];
        assert_eq!(evictions(entries, gib, &["a".to_owned()]), ["b", "c"]);
    }

    #[test]
    fn nothing_to_do_under_the_limit() {
        assert!(evictions(vec![entry("a", 10, 1)], 10, &[]).is_empty());
    }
}
