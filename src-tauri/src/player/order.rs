//! Secuencia de reproducción. En aleatorio no repite hasta agotar el ciclo.

pub struct Order {
    shuffle: bool,
    ids: Vec<String>,
    rng: fastrand::Rng,
}

impl Order {
    pub fn new(rng: fastrand::Rng) -> Self {
        Self {
            shuffle: false,
            ids: Vec::new(),
            rng,
        }
    }

    pub fn shuffle(&self) -> bool {
        self.shuffle
    }

    pub fn ids(&self) -> &[String] {
        &self.ids
    }

    /// Reconstruye desde la cola; en aleatorio el actual queda primero.
    pub fn rebuild(&mut self, shuffle: bool, queue: Vec<String>, current: Option<&str>) {
        self.shuffle = shuffle;
        self.ids = queue;
        if !shuffle {
            return;
        }
        self.rng.shuffle(&mut self.ids);
        if let Some(index) = current.and_then(|id| self.position(id)) {
            self.ids.swap(0, index);
        }
    }

    /// Añadidos al final: en aleatorio caen en un punto al azar de lo pendiente.
    pub fn append(&mut self, added: Vec<String>, current: Option<&str>) {
        for id in added {
            let first = current
                .and_then(|c| self.position(c))
                .map_or(0, |index| index + 1);
            let at = if self.shuffle {
                self.rng.usize(first..=self.ids.len())
            } else {
                self.ids.len()
            };
            self.ids.insert(at, id);
        }
    }

    pub fn insert_after(&mut self, added: Vec<String>, anchor: Option<&str>) {
        let at = anchor
            .and_then(|id| self.position(id))
            .map_or(0, |index| index + 1);
        self.ids.splice(at..at, added);
    }

    pub fn remove(&mut self, id: &str) {
        self.ids.retain(|other| other != id);
    }

    /// Nuevo ciclo aleatorio que no empieza por el que acaba de sonar.
    pub fn new_cycle(&mut self, last: Option<&str>) {
        if !self.shuffle {
            return;
        }
        self.rng.shuffle(&mut self.ids);
        if self.ids.len() > 1 && self.ids.first().map(String::as_str) == last {
            let end = self.ids.len() - 1;
            self.ids.swap(0, end);
        }
    }

    fn position(&self, id: &str) -> Option<usize> {
        self.ids.iter().position(|other| other == id)
    }

    pub fn after(&self, id: &str) -> Option<&String> {
        self.ids.get(self.position(id)? + 1)
    }

    pub fn before(&self, id: &str) -> Option<&String> {
        self.ids.get(self.position(id)?.checked_sub(1)?)
    }

    pub fn first(&self) -> Option<&String> {
        self.ids.first()
    }

    pub fn last(&self) -> Option<&String> {
        self.ids.last()
    }
}
