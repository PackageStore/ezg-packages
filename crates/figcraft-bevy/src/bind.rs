//! How a game finds the nodes of a tree and what it gives them.

use std::sync::Arc;

use bevy::log::warn;
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use figcraft_bevy_schema::BindSpec;

use crate::arc::UiArc;
use crate::asset::UiTreeAsset;
use crate::dress::inserts;
use crate::gifts::Later;
use crate::nodes::{Known, Nodes};
use crate::picture::{GivenPicture, UiPictures};
use crate::spawn::{Part, swap};
use crate::text::UiText;
use crate::trail::Key;
use crate::variant::UiVariantState;

/// `plugin_data` of the node.
#[derive(Component, Debug, Clone, PartialEq, Eq, Deref)]
pub struct UiBind(pub BindSpec);

/// The nodes of a spawned tree.
#[derive(Debug, Clone)]
pub struct SpawnedUi {
    /// Move, scale or fade the whole tree by its `UiTransform` and `UiOpacity`.
    pub root: Entity,
    /// By `plugin_data["bind"]`: the first node, bottom first, of those that came with the tree.
    pub binds: HashMap<String, Entity>,
    /// By name: the first node, bottom first, of those that came with the tree.
    pub by_name: HashMap<String, Entity>,
    nodes: Nodes,
    later: Later,
}

impl SpawnedUi {
    pub(crate) fn new(root: Entity, nodes: Nodes, later: Later) -> Self {
        let [binds, by_name] = nodes.firsts();
        Self {
            root,
            binds,
            by_name,
            nodes,
            later,
        }
    }

    /// The node bound to `key`, or else the one of that name. A path tells apart those that share one:
    /// `Bar-EnemyKeep/Value` is a `Value` right in a `Bar-EnemyKeep`. It may start at any layer above and
    /// leave out the name of a variant.
    pub fn get(&self, key: &str) -> Option<Entity> {
        self.all(key).next()
    }

    /// Every node bound to `key`, or else every one of that name or path. The variants of a component set
    /// repeat their names; one that has not shown yet may have no nodes.
    pub fn all(&self, key: &str) -> impl Iterator<Item = Entity> + use<> {
        self.find(key).0.into_iter()
    }

    /// The nodes that `key` means, and how it means them.
    fn find<'a>(&self, key: &'a str) -> (Vec<Entity>, Key<'a>) {
        let later = self.later.lock();
        let all = [&self.nodes, &later.nodes];
        let is_here = |node: &Entity| !later.gone.contains(node);
        let bound = all.iter().flat_map(|nodes| nodes.bound(key));
        let bound: Vec<Entity> = bound.filter(is_here).collect();
        let is_bind = !bound.is_empty();
        let nodes = if is_bind {
            bound
        } else {
            let named = all.iter().flat_map(|nodes| nodes.named(key));
            named.filter(is_here).collect()
        };
        (nodes, Key { text: key, is_bind })
    }

    fn known(&self, node: Entity) -> Option<Known> {
        let known = self.nodes.known(node).cloned();
        known.or_else(|| self.later.lock().nodes.known(node).cloned())
    }

    /// Writes `value` on every text of `key`, in all variants, those that come later included.
    /// `false` when there is none yet.
    pub fn set_bound_text(&self, key: &str, value: &str, texts: &mut Query<&mut UiText>) -> bool {
        let (nodes, key) = self.find(key);
        let mut found = false;
        for entity in nodes {
            let Ok(mut text) = texts.get_mut(entity) else {
                continue;
            };
            found = true;
            if text.value != value {
                text.value = value.into();
            }
        }
        self.later.lock().gifts.words.keep(key, value);
        found
    }

    /// Shows or hides every node of `key`, those that come later included. A hidden one takes no
    /// room in an auto layout, as in FigCraft. `false` when there is none yet.
    pub fn set_bound_visible(&self, key: &str, shown: bool, nodes: &mut Query<&mut Node>) -> bool {
        let (entities, key) = self.find(key);
        let mut found = false;
        for entity in entities {
            let Ok(mut node) = nodes.get_mut(entity) else {
                continue;
            };
            found = true;
            show(&mut node, shown);
        }
        self.later.lock().gifts.shown.keep(key, &shown);
        found
    }

    /// Hosts of `key` show the variant `value`, those that come later included. It does not reach
    /// those that stand in a host of the same key. `false` when there is none yet.
    pub fn set_bound_state(
        &self,
        key: &str,
        value: &str,
        states: &mut Query<&mut UiVariantState>,
    ) -> bool {
        let (nodes, key) = self.find(key);
        let mut found = false;
        for entity in nodes {
            let known = self.known(entity);
            if known.is_some_and(|known| known.inside.above().has_host(key)) {
                continue;
            }
            let Ok(mut state) = states.get_mut(entity) else {
                continue;
            };
            found = true;
            if state.0 != value {
                state.0 = value.into();
            }
        }
        self.later.lock().gifts.states.keep(key, value);
        found
    }

    /// Shows `picture` instead of the one in the design file on every node of `key`, those that come
    /// later included. It fills the box as the other one did. `false` when none has a picture yet.
    pub fn set_bound_picture(
        &self,
        key: &str,
        picture: &Handle<Image>,
        pictures: &mut UiPictures,
    ) -> bool {
        self.give_picture(key, picture, false, pictures)
    }

    /// As [`SpawnedUi::set_bound_picture`], but `picture` stands whole in the middle, as large as
    /// fits. The node takes its size and still holds the same place in the layout.
    ///
    /// It fits into the box that the node has in the design file. Where the node stands alone in the
    /// middle of an auto layout, that box takes the shape of the frame around it and is as large as
    /// the picture of the design needs.
    pub fn set_bound_picture_contained(
        &self,
        key: &str,
        picture: &Handle<Image>,
        pictures: &mut UiPictures,
    ) -> bool {
        self.give_picture(key, picture, true, pictures)
    }

    fn give_picture(
        &self,
        key: &str,
        picture: &Handle<Image>,
        is_whole: bool,
        pictures: &mut UiPictures,
    ) -> bool {
        let (nodes, key) = self.find(key);
        let mut found = false;
        for entity in nodes {
            let known = self.known(entity).filter(|_| is_whole);
            found |= pictures.show(entity, picture, known.map(|it| it.room));
        }
        let image = picture.clone();
        let given = GivenPicture { image, is_whole };
        self.later.lock().gifts.pictures.keep(key, &given);
        found
    }

    /// Turns every arc of `key`, those that come later included, see
    /// [`ArcSpec::set_turns`](crate::schema::ArcSpec::set_turns). `false` when there is none yet.
    pub fn set_bound_arc_turns(
        &self,
        key: &str,
        turns: [f32; 2],
        arcs: &mut Query<&mut UiArc>,
    ) -> bool {
        let (nodes, key) = self.find(key);
        let [from, to] = turns;
        let mut found = false;
        for entity in nodes {
            let Ok(mut arc) = arcs.get_mut(entity) else {
                continue;
            };
            found = true;
            let mut turned = *arc;
            turned.set_turns(from, to);
            arc.set_if_neq(turned);
        }
        self.later.lock().gifts.turns.keep(key, &turns);
        found
    }

    /// Puts all of `asset` into the nodes of `key`, see [`SpawnedUi::set_bound_subtree`].
    pub fn set_bound_instance(
        &self,
        key: &str,
        asset: &UiTreeAsset,
        commands: &mut Commands,
    ) -> bool {
        self.set_bound_subtree(key, asset, None, commands)
    }

    /// Puts `part` of `asset`, or all of it, into every node of `key`, those that come later included,
    /// instead of its own paint and content: whole, in the middle and as large as fits. The nodes keep
    /// their place, their size and their binds. What was in them is gone, so look it up by
    /// [`SpawnedUi::get`] and not in the maps. `false` when there is no such node yet or no such part.
    pub fn set_bound_subtree(
        &self,
        key: &str,
        asset: &UiTreeAsset,
        part: Option<&str>,
        commands: &mut Commands,
    ) -> bool {
        let Some(new) = Part::of(asset, part) else {
            warn!("`{}` has no {part:?}", asset.tree.name);
            return false;
        };
        let (nodes, key) = self.find(key);
        self.later.lock().gifts.parts.keep(key, &new);
        let mut found = false;
        for entity in nodes {
            let known = self.known(entity);
            let Some(known) = known.filter(|known| !known.inside.above().has(key)) else {
                continue;
            };
            if commands.get_entity(entity).is_err() {
                continue;
            }
            found = true;
            if self.later.lock().fitted.get(&entity) != Some(&new) {
                self.forget_inside(entity);
                swap(commands, &self.later, entity, known, &new);
            }
        }
        found
    }

    /// Runs `hook` on each node of `key`, and on those that come later when they spawn: in a variant or
    /// in a part that takes a slot. Hooks of one node all run, in the order in which they were given.
    /// `false` when there is none yet.
    pub fn with_bound(
        &self,
        key: &str,
        commands: &mut Commands,
        hook: impl Fn(&mut EntityCommands) + Send + Sync + 'static,
    ) -> bool {
        let (nodes, key) = self.find(key);
        let mut found = false;
        for entity in nodes {
            if let Ok(mut node) = commands.get_entity(entity) {
                found = true;
                hook(&mut node);
            }
        }
        self.later.lock().gifts.hooks.keep(key, Arc::new(hook));
        found
    }

    /// Gives each node of `key` a `bundle` of the game, see [`SpawnedUi::with_bound`].
    pub fn insert_bound<B: Bundle + Clone>(
        &self,
        key: &str,
        bundle: B,
        commands: &mut Commands,
    ) -> bool {
        self.with_bound(key, commands, inserts(bundle))
    }

    fn forget_inside(&self, node: Entity) {
        let mut later = self.later.lock();
        let gone = later.nodes.inside(node);
        later.nodes.forget(&gone);
        later.fitted.retain(|node, _| !gone.contains(node));
        let gone = self.nodes.inside(node);
        later.fitted.retain(|node, _| !gone.contains(node));
        later.gone.extend(gone);
    }
}

pub(crate) fn show(node: &mut Mut<Node>, shown: bool) {
    let display = display(shown);
    if node.display != display {
        node.display = display;
    }
}

pub(crate) fn display(shown: bool) -> Display {
    if shown { Display::Flex } else { Display::None }
}
