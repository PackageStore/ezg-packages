//! The files of component sets that are loaded, found without the asset server.

use bevy::platform::collections::{HashMap, HashSet};
use bevy::prelude::*;
use figcraft_bevy_schema::{UiNode, document_file_name};

use crate::asset::UiTreeAsset;

/// By file name. `None` where two exports have one of that name: only the asset server tells them
/// apart.
pub(super) struct Sets<'a>(HashMap<String, Option<&'a UiTreeAsset>>);

impl<'a> Sets<'a> {
    pub fn of(trees: &'a Assets<UiTreeAsset>) -> Self {
        let mut files = HashMap::default();
        let sets = trees.iter().map(|(_, asset)| asset);
        for set in sets.filter(|asset| !asset.tree.variants.is_empty()) {
            let file = files.entry(document_file_name(&set.tree.name));
            file.and_modify(|known| *known = None).or_insert(Some(set));
        }
        Self(files)
    }

    /// `path` is the `component_set_path` of a host.
    pub fn get(&self, path: &str) -> Option<&'a UiTreeAsset> {
        let file = path.rsplit('/').next()?;
        *self.0.get(file)?
    }
}

/// The binds of all that may spawn in a tree.
pub(super) struct Binds<'a> {
    sets: &'a Sets<'a>,
    seen: HashSet<&'a str>,
    ids: HashSet<&'a str>,
}

impl<'a> Binds<'a> {
    pub fn new(sets: &'a Sets<'a>) -> Self {
        Self {
            sets,
            seen: HashSet::default(),
            ids: HashSet::default(),
        }
    }

    pub fn has(&self, id: &str) -> bool {
        self.ids.contains(id)
    }

    pub fn add(&mut self, node: &'a UiNode) {
        if node.is_skipped() {
            return;
        }
        self.ids.extend(node.bind_id());
        let path = node.component_set_path.as_deref();
        if let Some(path) = path.filter(|path| self.seen.insert(path)) {
            let set = self.sets.get(path);
            let variants = set.into_iter().flat_map(|set| &set.tree.variants);
            variants.for_each(|variant| self.add(&variant.root));
        }
        node.children.iter().for_each(|child| self.add(child));
    }
}
