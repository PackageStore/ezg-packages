//! What a game gives the nodes of a tree by key, also those that are not here yet.

use std::borrow::Borrow;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use figcraft_bevy_schema::UiNode;

use crate::hooks::{Hooks, call};
use crate::nodes::Nodes;
use crate::picture::GivenPicture;
use crate::spawn::Part;
use crate::trail::{Key, Trail};

/// What a tree shares with the variants that spawn after it.
#[derive(Debug, Clone, Default)]
pub(crate) struct Later(Arc<Mutex<Shared>>);

#[derive(Debug, Default)]
pub(crate) struct Shared {
    /// Those that came after the tree.
    pub nodes: Nodes,
    /// Those that came with the tree and are no more.
    pub gone: EntityHashSet,
    /// What stands in a node instead of its own content.
    pub fitted: EntityHashMap<Part>,
    pub gifts: Gifts,
}

#[derive(Debug, Clone, Default)]
pub(crate) struct Gifts {
    pub words: Given<String>,
    pub shown: Given<bool>,
    pub states: Given<String>,
    pub pictures: Given<GivenPicture>,
    pub turns: Given<[f32; 2]>,
    pub parts: Given<Part>,
    pub hooks: Hooks,
}

/// What the game gave, by key.
#[derive(Debug, Clone)]
pub(crate) struct Given<T> {
    last: HashMap<String, Gift<T>>,
    /// How often it gave.
    count: u64,
}

#[derive(Debug, Clone)]
struct Gift<T> {
    value: T,
    is_bind: bool,
    /// The count when it was given.
    at: u64,
}

impl Later {
    pub fn new(gifts: Gifts) -> Self {
        let shared = Shared { gifts, ..default() };
        Self(Arc::new(Mutex::new(shared)))
    }

    pub fn lock(&self) -> MutexGuard<'_, Shared> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Keeps `new` nodes, which came after the tree, and hands them to the game.
    pub fn add(&self, new: Nodes, commands: &mut Commands) {
        let calls = self.lock().gifts.hooks.calls(&new);
        self.lock().nodes.add(new);
        call(calls, commands);
    }

    /// The words the game has given the text `spec` before it was here.
    pub fn words(&self, spec: &UiNode, trail: &Trail) -> Option<String> {
        self.lock().gifts.words.to(spec, trail, |_| false)
    }

    pub fn is_shown(&self, spec: &UiNode, trail: &Trail) -> bool {
        let shown = self.lock().gifts.shown.to(spec, trail, |_| false);
        shown.unwrap_or(spec.visible)
    }

    pub fn picture(&self, spec: &UiNode, trail: &Trail) -> Option<GivenPicture> {
        self.lock().gifts.pictures.to(spec, trail, |_| false)
    }

    /// Where the arc of `spec` goes from and to, in turns.
    pub fn turns(&self, spec: &UiNode, trail: &Trail) -> Option<[f32; 2]> {
        self.lock().gifts.turns.to(spec, trail, |_| false)
    }

    /// A set may hold itself. A key that means a host does not mean those in it, or they would never
    /// end.
    pub fn state(&self, spec: &UiNode, trail: &Trail) -> Option<String> {
        let is_spent = |key: Key| trail.has_host(key);
        self.lock().gifts.states.to(spec, trail, is_spent)
    }

    /// What stands in `spec` instead of its own content. A part may hold a node of the same key, which
    /// keeps its content.
    pub fn part(&self, spec: &UiNode, trail: &Trail) -> Option<Part> {
        let is_spent = |key: Key| trail.has(key);
        self.lock().gifts.parts.to(spec, trail, is_spent)
    }
}

impl Gifts {
    /// Asks of each key whether a node is bound to it.
    pub fn sort_keys(&mut self, is_bound: impl Fn(&str) -> bool) {
        self.words.sort_keys(&is_bound);
        self.shown.sort_keys(&is_bound);
        self.states.sort_keys(&is_bound);
        self.pictures.sort_keys(&is_bound);
        self.turns.sort_keys(&is_bound);
        self.parts.sort_keys(&is_bound);
        self.hooks.sort_keys(&is_bound);
    }
}

impl<T> Default for Given<T> {
    fn default() -> Self {
        Self {
            last: HashMap::default(),
            count: 0,
        }
    }
}

impl<T: Clone> Given<T> {
    pub fn keep<V>(&mut self, key: Key, value: &V)
    where
        V: ToOwned<Owned = T> + PartialEq + ?Sized,
        T: Borrow<V>,
    {
        self.count += 1;
        let (at, is_bind) = (self.count, key.is_bind);
        let known = self.last.get_mut(key.text);
        if let Some(known) = known.filter(|it| it.value.borrow() == value) {
            (known.is_bind, known.at) = (is_bind, at);
            return;
        }
        let value = value.to_owned();
        self.last
            .insert(key.text.into(), Gift { value, is_bind, at });
    }

    /// Several keys may mean `spec`. The one given last counts, as for a node that is here.
    fn to(&self, spec: &UiNode, trail: &Trail, is_spent: impl Fn(Key) -> bool) -> Option<T> {
        let bind = spec.bind_id();
        let gifts = self.last.iter().filter(|(text, gift)| {
            let is_bind = gift.is_bind;
            let key = Key { text, is_bind };
            key.means(&spec.name, bind, trail) && !is_spent(key)
        });
        let last = gifts.max_by_key(|(_, gift)| gift.at);
        last.map(|(_, gift)| gift.value.clone())
    }

    pub fn values(&self) -> impl Iterator<Item = &T> {
        self.last.values().map(|gift| &gift.value)
    }

    fn sort_keys(&mut self, is_bound: &impl Fn(&str) -> bool) {
        for (key, gift) in &mut self.last {
            gift.is_bind = is_bound(key);
        }
    }
}
