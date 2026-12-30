//! Where an export differs from its design: what the files cannot say yet, and what the design leaves open.

use std::collections::BTreeMap;
use std::fmt;

use crate::raw::RawNode;

/// Every difference with the number of layers and the first of them.
#[derive(Debug, Default)]
pub struct Notes {
    /// Name of the screen or component that is read now.
    pub tree: String,
    found: BTreeMap<&'static str, (usize, String)>,
}

impl Notes {
    pub fn add(&mut self, property: &'static str, node: &RawNode) {
        let first = || format!("{} in {}", node.name(), self.tree);
        let entry = self.found.entry(property);
        entry.or_insert_with(|| (0, first())).0 += 1;
    }

    pub fn add_all(&mut self, node: &RawNode, lost: &[(&'static str, bool)]) {
        for (property, is_lost) in lost {
            if *is_lost {
                self.add(property, node);
            }
        }
    }

    pub fn is_empty(&self) -> bool {
        self.found.is_empty()
    }

    pub fn count(&self, property: &str) -> usize {
        self.found.get(property).map_or(0, |(count, _)| *count)
    }
}

impl fmt::Display for Notes {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        for (property, (count, first)) in &self.found {
            writeln!(f, "  {property}: {count} layers, first {first}")?;
        }
        Ok(())
    }
}
