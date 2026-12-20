//! Cookies de YouTube y formato Netscape. El valor nunca aparece en `Debug`.

use std::fmt;

use serde::{Deserialize, Serialize};

#[derive(Clone, Serialize, Deserialize, PartialEq)]
pub struct Cookie {
    pub name: String,
    pub value: String,
    #[serde(default)]
    pub domain: String,
    #[serde(default)]
    pub path: String,
    #[serde(default)]
    pub secure: bool,
    /// Segundos Unix; 0 o negativo si es de sesión.
    #[serde(default)]
    pub expires: f64,
}

impl fmt::Debug for Cookie {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Cookie({}, oculto)", self.name)
    }
}

const SAPISID: [&str; 3] = ["SAPISID", "__Secure-3PAPISID", "__Secure-1PAPISID"];
const SID: [&str; 4] = ["SID", "__Secure-3PSID", "__Secure-1PSID", "HSID"];

fn belongs_to(domain: &str, site: &str) -> bool {
    let domain = domain.trim_start_matches('.').to_ascii_lowercase();
    domain == site || domain.ends_with(&format!(".{site}"))
}

/// Cookies de una cuenta, limitadas a YouTube y Google.
#[derive(Clone, Default, Debug, Serialize, Deserialize, PartialEq)]
pub struct Jar(Vec<Cookie>);

impl Jar {
    pub fn new(cookies: impl IntoIterator<Item = Cookie>) -> Self {
        let clean = |text: &str| !text.contains(['\t', '\r', '\n']);
        Self(
            cookies
                .into_iter()
                .filter(|c| {
                    belongs_to(&c.domain, "youtube.com") || belongs_to(&c.domain, "google.com")
                })
                .filter(|c| !c.name.is_empty() && clean(&c.name) && clean(&c.value))
                .collect(),
        )
    }

    fn youtube(&self) -> impl Iterator<Item = &Cookie> {
        self.0
            .iter()
            .filter(|c| belongs_to(&c.domain, "youtube.com"))
    }

    fn value_of(&self, names: &[&str]) -> Option<&str> {
        names.iter().find_map(|name| {
            let found = self.youtube().find(|c| c.name == *name)?;
            (!found.value.is_empty()).then_some(found.value.as_str())
        })
    }

    /// Hace falta la pareja SAPISID y SID de YouTube.
    pub fn is_signed_in(&self) -> bool {
        self.sapisid().is_some() && self.value_of(&SID).is_some()
    }

    pub fn sapisid(&self) -> Option<&str> {
        self.value_of(&SAPISID)
    }

    /// Cabecera `Cookie` para music.youtube.com.
    pub fn header(&self) -> String {
        self.youtube()
            .map(|c| format!("{}={}", c.name, c.value))
            .collect::<Vec<_>>()
            .join("; ")
    }

    pub fn to_netscape(&self) -> String {
        let mut text = String::from("# Netscape HTTP Cookie File\n");
        let flag = |value: bool| if value { "TRUE" } else { "FALSE" };
        for c in &self.0 {
            let path = if c.path.is_empty() { "/" } else { &c.path };
            text.push_str(&format!(
                "{}\t{}\t{path}\t{}\t{}\t{}\t{}\n",
                c.domain,
                flag(c.domain.starts_with('.')),
                flag(c.secure),
                c.expires.max(0.0) as u64,
                c.name,
                c.value
            ));
        }
        text
    }

    pub fn from_netscape(text: &str) -> Self {
        let parsed = text.lines().filter_map(|line| {
            // Las cookies HttpOnly van comentadas con este prefijo.
            let line = line.strip_prefix("#HttpOnly_").unwrap_or(line);
            if line.starts_with('#') {
                return None;
            }
            let fields: Vec<&str> = line.trim_end_matches('\r').split('\t').collect();
            let [domain, _, path, secure, expires, name, value] = fields[..] else {
                return None;
            };
            Some(Cookie {
                name: name.to_owned(),
                value: value.to_owned(),
                domain: domain.to_owned(),
                path: path.to_owned(),
                secure: secure.eq_ignore_ascii_case("true"),
                expires: expires.parse().unwrap_or(0.0),
            })
        });
        Self::new(parsed)
    }
}

#[cfg(test)]
pub fn fake_jar() -> Jar {
    let cookie = |name: &str, domain: &str| Cookie {
        name: name.to_owned(),
        value: format!("falso-{name}"),
        domain: domain.to_owned(),
        path: "/".to_owned(),
        secure: true,
        expires: 2_000_000_000.0,
    };
    Jar::new([
        cookie("SAPISID", ".youtube.com"),
        cookie("SID", ".youtube.com"),
        cookie("NID", ".google.com"),
        cookie("ajena", ".example.com"),
    ])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_only_youtube_and_google_and_round_trips() {
        let jar = fake_jar();
        assert!(jar.is_signed_in());
        assert!(!jar.header().contains("ajena"));
        assert!(!jar.header().contains("NID"));
        assert_eq!(Jar::from_netscape(&jar.to_netscape()), jar);
    }

    #[test]
    fn reads_httponly_lines_and_requires_both_cookies() {
        let text = "# comentario\n#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t0\tSID\tabc\n";
        let jar = Jar::from_netscape(text);
        assert_eq!(jar.header(), "SID=abc");
        assert!(!jar.is_signed_in());
    }

    #[test]
    fn debug_never_shows_values() {
        assert!(!format!("{:?}", fake_jar()).contains("falso-"));
    }
}
