//! `*.ui.json` and `manifest.ui.json` as Bevy assets.

use bevy::asset::io::Reader;
use bevy::asset::{AssetLoader, AssetPath, LoadContext};
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
use figcraft_bevy_schema::{BridgeManifest, DocumentDeps, Rect, SCHEMA_VERSION, UiTree};
use serde::{Deserialize, Serialize};
use serde_json::from_slice;

/// A screen, a component or a component set. It has loaded with its dependencies when its images
/// are here too.
#[derive(Asset, TypePath, Debug, Clone)]
pub struct UiTreeAsset {
    pub tree: UiTree,
    /// By `asset_path`.
    #[dependency]
    pub images: HashMap<String, Handle<Image>>,
    /// Files of the component sets in it, by `component_set_path`. They load when a state first asks
    /// for them: a set may hold itself, and a load that waits for itself never ends.
    pub sets: HashMap<String, AssetPath<'static>>,
}

impl UiTreeAsset {
    /// See [`UiTree::area`]. `key` means the layer that [`spawn_ui_subtree`](crate::spawn_ui_subtree)
    /// spawns for it.
    pub fn area(&self, key: &str) -> Option<Rect> {
        self.tree.area(key)
    }

    /// See [`UiTree::child_areas`].
    pub fn child_areas(&self, key: &str) -> Vec<(&str, Rect)> {
        self.tree.child_areas(key)
    }
}

/// Everything one export holds, or the part that [`UiManifestSettings`] asks for.
#[derive(Asset, TypePath, Debug, Clone)]
pub struct UiManifestAsset {
    /// The whole one, also for a part.
    pub manifest: BridgeManifest,
    /// Screens and component sets, by name.
    #[dependency]
    pub trees: HashMap<String, Handle<UiTreeAsset>>,
    /// By path in the manifest.
    #[dependency]
    pub images: HashMap<String, Handle<Image>>,
}

#[derive(Default, TypePath)]
pub(crate) struct UiTreeLoader;

impl AssetLoader for UiTreeLoader {
    type Asset = UiTreeAsset;
    type Settings = ();
    type Error = BevyError;

    async fn load(
        &self,
        reader: &mut dyn Reader,
        _: &(),
        context: &mut LoadContext<'_>,
    ) -> Result<UiTreeAsset, BevyError> {
        let tree: UiTree = from_slice(&read(reader).await?)?;
        let deps = DocumentDeps::of_tree(&tree);
        let images = load_all(context, deps.images.iter().map(|path| (&**path, &**path)))?;
        let sets = deps.trees.into_iter().map(|path| {
            let file = resolve(context, &path)?;
            Ok((path, file))
        });
        let sets = sets.collect::<Result<_, BevyError>>()?;
        Ok(UiTreeAsset { tree, images, sets })
    }
}

/// Which files a manifest loads.
#[derive(Default, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct UiManifestSettings {
    /// Names or paths of documents: these and all that they reach. `None` loads the whole export.
    pub roots: Option<Vec<String>>,
}

#[derive(Default, TypePath)]
pub(crate) struct UiManifestLoader;

impl AssetLoader for UiManifestLoader {
    type Asset = UiManifestAsset;
    type Settings = UiManifestSettings;
    type Error = BevyError;

    async fn load(
        &self,
        reader: &mut dyn Reader,
        settings: &UiManifestSettings,
        context: &mut LoadContext<'_>,
    ) -> Result<UiManifestAsset, BevyError> {
        let manifest: BridgeManifest = from_slice(&read(reader).await?)?;
        let version = manifest.schema_version;
        if version != SCHEMA_VERSION {
            return Err(format!("schema {version}, this build reads {SCHEMA_VERSION}").into());
        }
        let files = match &settings.roots {
            Some(roots) => manifest.select_roots(roots)?,
            None => manifest.select_all(),
        };
        let trees = files.trees.iter();
        let trees = load_all(context, trees.map(|entry| (&*entry.name, &*entry.path)))?;
        let images = load_all(context, files.images.iter().map(|path| (*path, *path)))?;
        Ok(UiManifestAsset {
            manifest,
            trees,
            images,
        })
    }
}

async fn read(reader: &mut dyn Reader) -> Result<Vec<u8>, BevyError> {
    let mut bytes = Vec::new();
    reader.read_to_end(&mut bytes).await?;
    Ok(bytes)
}

/// `path` is relative to the file that names it; one that starts with `/` is relative to the asset
/// root.
fn resolve(context: &LoadContext, path: &str) -> Result<AssetPath<'static>, BevyError> {
    Ok(context.path().resolve_embed_str(path)?)
}

/// Loads every `(key, path)`.
fn load_all<'a, A: Asset>(
    context: &mut LoadContext,
    paths: impl Iterator<Item = (&'a str, &'a str)>,
) -> Result<HashMap<String, Handle<A>>, BevyError> {
    paths
        .map(|(key, path)| {
            let path = resolve(context, path)?;
            Ok((key.into(), context.load(path)))
        })
        .collect()
}
