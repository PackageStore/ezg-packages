//! Spawns a tree as `bevy_ui` nodes, one for one.

mod host;
mod part;
mod scaled;
mod sets;
mod spawner;

use std::{iter, ptr};

use bevy::prelude::*;
use figcraft_bevy_schema::UiNode;

use self::sets::{Binds, Sets};
use self::spawner::{Overlay, Spawner};
use crate::asset::UiTreeAsset;
use crate::bind::SpawnedUi;
use crate::dress::UiDress;
use crate::gifts::Later;

pub(crate) use self::host::spawn_variant;
pub(crate) use self::part::{Part, swap};

/// What a tree has before it spawns, and the files that may hold its variants.
type Worn<'a> = Option<(&'a Assets<UiTreeAsset>, &'a UiDress)>;

/// Spawns `asset`. A screen covers its parent, or the window; a component stands where its parent
/// puts it.
pub fn spawn_ui_tree(commands: &mut Commands, asset: &UiTreeAsset) -> SpawnedUi {
    spawn_whole(commands, asset, None, None)
}

/// Spawns `asset` as [`spawn_ui_tree`] does, with all that `dress` gives it. A host whose set is in
/// `trees` holds the variant of its state right away, so [`SpawnedUi::get`] finds the nodes in it; the
/// variant of the design file does not spawn. Any other host shows it once the file of its set is here.
pub fn spawn_ui_tree_with(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    trees: &Assets<UiTreeAsset>,
    dress: &UiDress,
) -> SpawnedUi {
    spawn_whole(commands, asset, None, Some((trees, dress)))
}

/// Spawns `asset` as [`spawn_ui_tree`] does, but without the fills, the stroke and the shadows of its
/// root frame: a screen over a 3D view, whose root only stands in for that view in the design file.
pub fn spawn_ui_overlay(commands: &mut Commands, asset: &UiTreeAsset) -> SpawnedUi {
    spawn_whole(commands, asset, Some(overlay(asset)), None)
}

/// [`spawn_ui_overlay`] with a dress, as in [`spawn_ui_tree_with`].
pub fn spawn_ui_overlay_with(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    trees: &Assets<UiTreeAsset>,
    dress: &UiDress,
) -> SpawnedUi {
    spawn_whole(commands, asset, Some(overlay(asset)), Some((trees, dress)))
}

/// Spawns `asset` as [`spawn_ui_overlay`] does, but of the children of its root only those whose name
/// or bind is one of `layers`: a popup and its veil without the screen below them.
pub fn spawn_ui_overlay_layers<S: AsRef<str>>(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    layers: &[S],
) -> SpawnedUi {
    spawn_whole(commands, asset, Some(overlay_of(asset, layers)), None)
}

/// [`spawn_ui_overlay_layers`] with a dress, as in [`spawn_ui_tree_with`].
pub fn spawn_ui_overlay_layers_with<S: AsRef<str>>(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    layers: &[S],
    trees: &Assets<UiTreeAsset>,
    dress: &UiDress,
) -> SpawnedUi {
    let overlay = overlay_of(asset, layers);
    spawn_whole(commands, asset, Some(overlay), Some((trees, dress)))
}

/// Spawns one part of `asset` alone, as if it were a component: the node bound to `key`, or else the
/// first one of that name or path, as in [`SpawnedUi::get`], also in a variant of a component set. It
/// shows even where the design file hides it, and [`UiTreeAsset::area`] tells where it stands there.
/// `None` when there is none.
pub fn spawn_ui_subtree(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    key: &str,
) -> Option<SpawnedUi> {
    spawn_part(commands, asset, key, None)
}

/// [`spawn_ui_subtree`] with a dress, as in [`spawn_ui_tree_with`]. Paths start at the part.
pub fn spawn_ui_subtree_with(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    key: &str,
    trees: &Assets<UiTreeAsset>,
    dress: &UiDress,
) -> Option<SpawnedUi> {
    spawn_part(commands, asset, key, Some((trees, dress)))
}

fn overlay(asset: &UiTreeAsset) -> Overlay<'_> {
    Overlay {
        root: &asset.tree.root,
        layers: None,
    }
}

fn overlay_of<'a, S: AsRef<str>>(asset: &'a UiTreeAsset, layers: &'a [S]) -> Overlay<'a> {
    Overlay {
        layers: Some(layers.iter().map(S::as_ref).collect()),
        ..overlay(asset)
    }
}

fn spawn_whole(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    overlay: Option<Overlay>,
    worn: Worn,
) -> SpawnedUi {
    let sets = worn.map(|(trees, _)| Sets::of(trees));
    let root = &asset.tree.root;
    let mut spawner = Spawner::new(commands, asset, later_for(asset, root, sets.as_ref(), worn));
    spawner.sets = sets.as_ref();
    spawner.overlay = overlay;
    let root = spawner.tree(&asset.tree);
    spawner.finish(root)
}

fn spawn_part(
    commands: &mut Commands,
    asset: &UiTreeAsset,
    key: &str,
    worn: Worn,
) -> Option<SpawnedUi> {
    let part = asset.tree.find(key)?;
    let sets = worn.map(|(trees, _)| Sets::of(trees));
    let mut spawner = Spawner::new(commands, asset, later_for(asset, part, sets.as_ref(), worn));
    spawner.sets = sets.as_ref();
    let root = spawner.part(part);
    Some(spawner.finish(root))
}

/// What the dress gives, with keys that mean binds or names in `root` of `asset`.
fn later_for(asset: &UiTreeAsset, root: &UiNode, sets: Option<&Sets>, worn: Worn) -> Later {
    let (Some((_, dress)), Some(sets)) = (worn, sets) else {
        return Later::default();
    };
    let mut gifts = dress.gifts().clone();
    let mut binds = Binds::new(sets);
    let variants = asset.tree.variants.iter();
    let variants = variants.filter(|_| ptr::eq(root, &asset.tree.root));
    let roots = iter::once(root).chain(variants.map(|variant| &variant.root));
    let parts = dress.gifts().parts.values().map(Part::root);
    roots.chain(parts).for_each(|node| binds.add(node));
    gifts.sort_keys(|key| binds.has(key));
    Later::new(gifts)
}
