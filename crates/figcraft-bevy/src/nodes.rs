//! The nodes of a tree, by what a game calls them.

use std::iter;

use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::picking::hover::Hovered;
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use bevy::ui_widgets::Button;
use figcraft_bevy_schema::{AxisSizing, UiNode};

use crate::bind::UiBind;
use crate::flow::sizing;
use crate::paint::Above;
use crate::picture::Room;
use crate::trail::{Key, Trail};

type Lists = HashMap<String, Vec<Entity>>;

/// Nodes by bind and by name, bottom first.
#[derive(Debug, Clone, Default)]
pub(crate) struct Nodes {
    binds: Lists,
    names: Lists,
    known: EntityHashMap<Known>,
}

#[derive(Debug, Clone)]
pub(crate) struct Known {
    /// The trail of what stands in it.
    pub inside: Trail,
    pub slot: Slot,
    pub room: Room,
}

/// The box a node has for a part of another file.
#[derive(Debug, Clone, Copy)]
pub(crate) struct Slot {
    /// In the design file.
    pub size: Vec2,
    /// Whether its content sets its width and its height.
    pub hugs: [bool; 2],
    /// With its own opacity.
    pub above: Above,
}

impl Slot {
    pub fn of(spec: &UiNode, above: Above) -> Self {
        let rect = spec.layout.rect();
        let (width, height) = sizing(&spec.layout);
        Self {
            size: Vec2::new(rect.width, rect.height),
            hugs: [width, height].map(|sizing| sizing == AxisSizing::Hug),
            above,
        }
    }
}

impl Nodes {
    /// Notes `entity` and attaches what the game reads from `spec`.
    pub fn tag(&mut self, commands: &mut Commands, entity: Entity, spec: &UiNode, known: Known) {
        note(&mut self.names, &spec.name, [entity]);
        self.known.insert(entity, known);
        let mut entity_commands = commands.entity(entity);
        entity_commands.insert(Name::new(spec.name.clone()));
        let Some(bind) = &spec.bind else {
            entity_commands.insert(Pickable::IGNORE);
            return;
        };
        if let Some(id) = spec.bind_id() {
            note(&mut self.binds, id, [entity]);
        }
        if bind.interactive || bind.control.is_some() {
            entity_commands.insert((Button, Hovered::default(), Pickable::default()));
        } else {
            entity_commands.insert(Pickable::IGNORE);
        }
        entity_commands.insert(UiBind(bind.clone()));
    }

    pub fn known(&self, node: Entity) -> Option<&Known> {
        self.known.get(&node)
    }

    pub fn bound(&self, id: &str) -> impl Iterator<Item = Entity> {
        self.binds.get(id).into_iter().flatten().copied()
    }

    /// Those of the name or the path `key`.
    pub fn named(&self, key: &str) -> impl Iterator<Item = Entity> {
        let ends = key.match_indices('/').map(|(slash, _)| &key[slash + 1..]);
        let names = iter::once(key).chain(ends);
        names.flat_map(move |name| {
            let nodes = self.names.get(name).into_iter().flatten().copied();
            nodes.filter(move |node| self.known[node].inside.above().leads_to(name, key))
        })
    }

    /// Those that `key` means.
    pub fn meant_by(&self, key: Key) -> Vec<Entity> {
        let bound: Vec<Entity> = self.bound(key.text).collect();
        if key.is_bind {
            return bound;
        }
        let named = self.named(key.text).filter(|node| !bound.contains(node));
        bound.iter().copied().chain(named).collect()
    }

    /// The first node of each bind and of each name.
    pub fn firsts(&self) -> [HashMap<String, Entity>; 2] {
        [&self.binds, &self.names].map(|lists| {
            let firsts = lists
                .iter()
                .filter_map(|(key, list)| Some((key.clone(), *list.first()?)));
            firsts.collect()
        })
    }

    pub fn add(&mut self, nodes: Nodes) {
        for (key, entities) in nodes.binds {
            note(&mut self.binds, &key, entities);
        }
        for (key, entities) in nodes.names {
            note(&mut self.names, &key, entities);
        }
        self.known.extend(nodes.known);
    }

    /// All that stands in `node`.
    pub fn inside(&self, node: Entity) -> EntityHashSet {
        let all = self.known.iter();
        let inside = all.filter(|(it, known)| **it != node && known.inside.stands_in(node));
        inside.map(|(it, _)| *it).collect()
    }

    pub fn forget(&mut self, gone: &EntityHashSet) {
        for list in self.binds.values_mut().chain(self.names.values_mut()) {
            list.retain(|node| !gone.contains(node));
        }
        self.known.retain(|node, _| !gone.contains(node));
    }
}

fn note(lists: &mut Lists, key: &str, entities: impl IntoIterator<Item = Entity>) {
    lists.entry_ref(key).or_default().extend(entities);
}
