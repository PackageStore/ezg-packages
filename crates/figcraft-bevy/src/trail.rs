//! Paths of layer names, `Bar-EnemyKeep/Value`: they tell apart layers that share a name.

use std::iter;
use std::sync::Arc;

use bevy::prelude::Entity;
use figcraft_bevy_schema::{LayerAbove, UiNode, path_means};

/// What a game calls nodes by: a bind, a name or a path.
#[derive(Debug, Clone, Copy)]
pub(crate) struct Key<'a> {
    pub text: &'a str,
    /// A node is bound to it, so it does not mean those of that name.
    pub is_bind: bool,
}

impl Key<'_> {
    /// Whether it means a node `name`, bound to `bind`, with this `trail`.
    pub fn means(&self, name: &str, bind: Option<&str>, trail: &Trail) -> bool {
        bind == Some(self.text) || (!self.is_bind && trail.leads_to(name, self.text))
    }
}

/// The names of all that a node stands in.
#[derive(Debug, Clone, Default)]
pub(crate) struct Trail(Option<Arc<Step>>);

#[derive(Debug)]
struct Step {
    entity: Entity,
    name: String,
    bind: Option<String>,
    /// Whether what stands right in it are variants.
    is_host: bool,
    above: Trail,
}

static TOP: Trail = Trail(None);

impl Trail {
    /// The trail of what stands in `node`, which has this one and is `entity`.
    pub fn below(&self, node: &UiNode, is_host: bool, entity: Entity) -> Self {
        Self(Some(Arc::new(Step {
            entity,
            name: node.name.clone(),
            bind: node.bind_id().map(String::from),
            is_host,
            above: self.clone(),
        })))
    }

    /// The trail of the node that this one leads into.
    pub fn above(&self) -> &Self {
        self.0.as_ref().map_or(&TOP, |step| &step.above)
    }

    /// Whether `path` means a node `name` with this trail.
    pub fn leads_to(&self, name: &str, path: &str) -> bool {
        path_means(path, name, self.0.as_deref())
    }

    pub fn stands_in(&self, entity: Entity) -> bool {
        self.steps().any(|step| step.entity == entity)
    }

    /// Whether `key` means a node on it.
    pub fn has(&self, key: Key) -> bool {
        self.steps().any(|step| step.is_meant_by(key))
    }

    /// Whether `key` means a host on it.
    pub fn has_host(&self, key: Key) -> bool {
        self.steps()
            .any(|step| step.is_host && step.is_meant_by(key))
    }

    fn steps(&self) -> impl Iterator<Item = &Step> {
        iter::successors(self.0.as_deref(), |step| step.above.0.as_deref())
    }
}

impl LayerAbove for Step {
    fn name(&self) -> &str {
        &self.name
    }

    fn is_host(&self) -> bool {
        self.is_host
    }

    fn above(&self) -> Option<&Self> {
        self.above.0.as_deref()
    }
}

impl Step {
    fn is_meant_by(&self, key: Key) -> bool {
        key.means(&self.name, self.bind.as_deref(), &self.above)
    }
}
