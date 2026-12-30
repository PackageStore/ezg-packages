//! What a game does with the nodes of a key, each time one spawns.

use std::fmt;
use std::sync::Arc;

use bevy::prelude::*;

use crate::nodes::Nodes;
use crate::trail::Key;

pub(crate) type Hook = Arc<dyn Fn(&mut EntityCommands) + Send + Sync>;

/// All of them count, in the order in which the game gave them.
#[derive(Clone, Default)]
pub(crate) struct Hooks(Vec<Given>);

#[derive(Clone)]
struct Given {
    key: String,
    is_bind: bool,
    hook: Hook,
}

/// Hooks and the nodes they are for.
pub(crate) type Calls = Vec<(Hook, Entity)>;

pub(crate) fn call(calls: Calls, commands: &mut Commands) {
    for (hook, node) in calls {
        hook(&mut commands.entity(node));
    }
}

impl Hooks {
    pub fn keep(&mut self, key: Key, hook: Hook) {
        self.0.push(Given {
            key: key.text.into(),
            is_bind: key.is_bind,
            hook,
        });
    }

    pub fn sort_keys(&mut self, is_bound: impl Fn(&str) -> bool) {
        for given in &mut self.0 {
            given.is_bind = is_bound(&given.key);
        }
    }

    /// For `new` nodes.
    pub fn calls(&self, new: &Nodes) -> Calls {
        let calls = self.0.iter().flat_map(|given| {
            let nodes = new.meant_by(Key {
                text: &given.key,
                is_bind: given.is_bind,
            });
            nodes.into_iter().map(|node| (given.hook.clone(), node))
        });
        calls.collect()
    }
}

impl fmt::Debug for Hooks {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.debug_list()
            .entries(self.0.iter().map(|given| &given.key))
            .finish()
    }
}
