//! The component sets that the screens of an export point to.

use std::collections::HashSet;

use anyhow::Result;

use crate::raw::{NodeId, RawDocument};
use crate::resolve::Layer;

impl RawDocument {
    /// The sets whose variants show in `roots`, and those whose variants show in any variant of these.
    pub(super) fn sets_in(
        &self,
        roots: Vec<NodeId>,
        exclude_layers: &HashSet<String>,
    ) -> Result<HashSet<NodeId>> {
        let mut found = HashSet::new();
        let mut open = roots;
        while let Some(id) = open.pop() {
            let mut shown = Vec::new();
            self.add_sets(&self.layer_tree(id)?, exclude_layers, &mut shown);
            open.extend(shown.into_iter().filter(|set| found.insert(*set)));
        }
        Ok(found)
    }

    /// Finds a set where the converter makes a host of it.
    fn add_sets(&self, layer: &Layer, exclude_layers: &HashSet<String>, sets: &mut Vec<NodeId>) {
        let bind = layer.node.bind().unwrap_or_default();
        let is_excluded = exclude_layers.contains(layer.node.name());
        if is_excluded || bind.is_placeholder_skipped() || bind.rect_only {
            return;
        }
        let variant = self.variant_of(&layer.node);
        sets.extend(variant.map(|(_, set)| set.id));
        if layer.is_plate() {
            return;
        }
        for child in &layer.children {
            self.add_sets(child, exclude_layers, sets);
        }
    }
}
