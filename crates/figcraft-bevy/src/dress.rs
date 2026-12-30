//! What a game gives a tree before it spawns.

use std::sync::Arc;

use bevy::log::warn;
use bevy::prelude::*;

use crate::asset::UiTreeAsset;
use crate::gifts::Gifts;
use crate::picture::GivenPicture;
use crate::spawn::Part;
use crate::trail::Key;

/// States, words, pictures and components for a tree that is not here yet, see
/// [`spawn_ui_tree_with`](crate::spawn_ui_tree_with).
///
/// A key means the nodes it means for the [`SpawnedUi`](crate::SpawnedUi), those that spawn later
/// included, and of two that mean one node the one given last counts, but every
/// [`with`](Self::with) and [`insert`](Self::insert). The calls of the `SpawnedUi` go on where the
/// dress ends.
#[derive(Debug, Clone, Default)]
pub struct UiDress(Gifts);

impl UiDress {
    /// Hosts of `key` show the variant `state`, written as a [`UiVariantState`](crate::UiVariantState).
    /// It does not reach those that stand in a host of the same key.
    pub fn state(&mut self, key: &str, state: &str) -> &mut Self {
        self.0.states.keep(unsorted(key), state);
        self
    }

    pub fn text(&mut self, key: &str, value: &str) -> &mut Self {
        self.0.words.keep(unsorted(key), value);
        self
    }

    pub fn visible(&mut self, key: &str, shown: bool) -> &mut Self {
        self.0.shown.keep(unsorted(key), &shown);
        self
    }

    /// `picture` takes the place of the one in the design file, in the same box.
    pub fn picture(&mut self, key: &str, picture: &Handle<Image>) -> &mut Self {
        self.give(key, picture, false)
    }

    /// `picture` stands whole in the middle, see
    /// [`SpawnedUi::set_bound_picture_contained`](crate::SpawnedUi::set_bound_picture_contained).
    pub fn picture_contained(&mut self, key: &str, picture: &Handle<Image>) -> &mut Self {
        self.give(key, picture, true)
    }

    fn give(&mut self, key: &str, picture: &Handle<Image>, is_whole: bool) -> &mut Self {
        let image = picture.clone();
        let given = GivenPicture { image, is_whole };
        self.0.pictures.keep(unsorted(key), &given);
        self
    }

    /// Arcs of `key` go between two shares of a turn from 12 o'clock, see
    /// [`ArcSpec::set_turns`](crate::schema::ArcSpec::set_turns).
    pub fn arc_turns(&mut self, key: &str, turns: [f32; 2]) -> &mut Self {
        self.0.turns.keep(unsorted(key), &turns);
        self
    }

    /// All of `asset` stands in the nodes of `key`, see [`UiDress::subtree`].
    pub fn instance(&mut self, key: &str, asset: &UiTreeAsset) -> &mut Self {
        self.subtree(key, asset, None)
    }

    /// `part` of `asset`, or all of it, stands in the nodes of `key` instead of their own paint and
    /// content, whole and as large as fits. They keep their place, their size and their binds.
    pub fn subtree(&mut self, key: &str, asset: &UiTreeAsset, part: Option<&str>) -> &mut Self {
        match Part::of(asset, part) {
            Some(part) => self.0.parts.keep(unsorted(key), &part),
            None => warn!("`{}` has no {part:?}", asset.tree.name),
        }
        self
    }

    /// Runs `hook` on each node of `key` when it spawns with all that the design gives it: to `observe`
    /// a button in every variant, those that spawn later included.
    pub fn with(
        &mut self,
        key: &str,
        hook: impl Fn(&mut EntityCommands) + Send + Sync + 'static,
    ) -> &mut Self {
        self.0.hooks.keep(unsorted(key), Arc::new(hook));
        self
    }

    /// Nodes of `key` have a `bundle` of the game from their first frame, see [`UiDress::with`].
    pub fn insert<B: Bundle + Clone>(&mut self, key: &str, bundle: B) -> &mut Self {
        self.with(key, inserts(bundle))
    }

    pub(crate) fn gifts(&self) -> &Gifts {
        &self.0
    }
}

pub(crate) fn inserts<B: Bundle + Clone>(bundle: B) -> impl Fn(&mut EntityCommands) {
    move |node| {
        node.insert(bundle.clone());
    }
}

/// Only the tree that spawns tells whether `key` is a bind.
fn unsorted(text: &str) -> Key<'_> {
    Key {
        text,
        is_bind: false,
    }
}
