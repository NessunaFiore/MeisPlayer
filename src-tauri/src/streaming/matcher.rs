//! Emparejado de un resultado de búsqueda con la pista pedida.

/// Diferencia máxima de duración admitida.
const TOLERANCE_MS: u32 = 6000;

pub struct Candidate {
    pub id: String,
    pub title: String,
    pub duration_ms: Option<u32>,
}

fn words(title: &str) -> Vec<String> {
    let mut depth = 0u32;
    let plain: String = title
        .chars()
        .filter(|&c| {
            match c {
                '(' | '[' => depth += 1,
                ')' | ']' => depth = depth.saturating_sub(1),
                _ => return depth == 0,
            }
            false
        })
        .collect();
    plain
        .to_lowercase()
        .split(|c: char| !c.is_alphanumeric())
        .filter(|word| !word.is_empty())
        .map(str::to_owned)
        .collect()
}

/// Ids ordenados por parecido; descarta los que no cuadran en duración o título.
pub fn rank(title: &str, duration_ms: Option<u32>, candidates: Vec<Candidate>) -> Vec<String> {
    let wanted = words(title);
    let mut scored: Vec<(usize, u32, String)> = candidates
        .into_iter()
        .filter_map(|candidate| {
            let difference = match (duration_ms, candidate.duration_ms) {
                (Some(a), Some(b)) => a.abs_diff(b),
                (Some(_), None) => return None,
                (None, _) => 0,
            };
            let found = words(&candidate.title);
            let shared = wanted.iter().filter(|word| found.contains(word)).count();
            let score = (shared * 100).checked_div(wanted.len()).unwrap_or(0);
            (difference <= TOLERANCE_MS && score >= 60).then_some((score, difference, candidate.id))
        })
        .collect();
    scored.sort_by(|a, b| b.0.cmp(&a.0).then(a.1.cmp(&b.1)));
    scored.into_iter().map(|(_, _, id)| id).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn candidate(id: &str, title: &str, seconds: u32) -> Candidate {
        Candidate {
            id: id.to_owned(),
            title: title.to_owned(),
            duration_ms: Some(seconds * 1000),
        }
    }

    #[test]
    fn respects_duration_tolerance_and_title() {
        let ranked = rank(
            "Luz de Abril (Remastered)",
            Some(200_000),
            vec![
                candidate("lejos", "Luz de abril", 207),
                candidate("otra", "Marea baja", 200),
                candidate("cerca", "Luz de abril [Video]", 205),
                candidate("exacta", "Ana - Luz de abril", 200),
            ],
        );
        assert_eq!(ranked, ["exacta", "cerca"]);
    }
}
