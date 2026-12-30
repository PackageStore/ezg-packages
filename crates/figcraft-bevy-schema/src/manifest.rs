//! `manifest.ui.json`: what an export holds, with the hashes that let the next one skip unchanged
//! work.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::image_filter::ImageFilterSpec;
use crate::layout::DESIGN_FRAME;
use crate::node::{UiNode, UiTree};
use crate::paint::FillSpec;

pub const SCHEMA_VERSION: u32 = 1;
/// The file of the [`BridgeManifest`].
pub const MANIFEST: &str = "manifest.ui.json";

/// `Btn-Surge` is `btn-surge`. Empty for a name without letters and digits.
pub fn document_slug(name: &str) -> String {
    let words = name.split(|c: char| !c.is_alphanumeric());
    let words = words.filter(|word| !word.is_empty());
    words.map(str::to_lowercase).collect::<Vec<_>>().join("-")
}

/// The file that an export writes the document `name` to.
pub fn document_file_name(name: &str) -> String {
    format!("{}.ui.json", document_slug(name))
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BridgeManifest {
    pub schema_version: u32,
    pub source_file: String,
    #[serde(default = "design_frame")]
    pub design_frame: [f32; 2],
    #[serde(default)]
    pub screens: Vec<DocumentEntry>,
    #[serde(default)]
    pub component_sets: Vec<DocumentEntry>,
    #[serde(default)]
    pub assets: Vec<AssetEntry>,
    /// Fonts of the texts by family and style, `Baloo 2 ExtraBold`. The design holds no font files.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub fonts: Vec<String>,
}

impl BridgeManifest {
    pub fn new(source_file: impl Into<String>) -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            source_file: source_file.into(),
            design_frame: DESIGN_FRAME,
            screens: Vec::new(),
            component_sets: Vec::new(),
            assets: Vec::new(),
            fonts: Vec::new(),
        }
    }

    pub fn select_all(&self) -> SelectedManifest<'_> {
        let images = self.assets.iter().map(|asset| &*asset.image.path);
        SelectedManifest {
            trees: self.documents().collect(),
            images: images.collect(),
        }
    }

    /// The documents that `roots` name, by name or path, with all that they reach, sorted by path.
    /// An error says which root is not here.
    pub fn select_roots<S: AsRef<str>>(&self, roots: &[S]) -> Result<SelectedManifest<'_>, String> {
        let mut waiting = Vec::new();
        for root in roots.iter().map(S::as_ref) {
            let entry = self.document(root);
            waiting.push(entry.ok_or_else(|| format!("the manifest has no document {root:?}"))?);
        }
        let mut reached = BTreeMap::new();
        while let Some(entry) = waiting.pop() {
            if reached.insert(&*entry.path, entry).is_none() {
                let sets = entry.deps.trees.iter();
                waiting.extend(sets.filter_map(|path| self.document(path)));
            }
        }
        let images = reached.values().flat_map(|entry| &entry.deps.images);
        let images: BTreeSet<&str> = images.map(String::as_str).collect();
        Ok(SelectedManifest {
            images: images.into_iter().collect(),
            trees: reached.into_values().collect(),
        })
    }

    fn documents(&self) -> impl Iterator<Item = &DocumentEntry> {
        self.screens.iter().chain(&self.component_sets)
    }

    fn document(&self, key: &str) -> Option<&DocumentEntry> {
        self.documents()
            .find(|entry| entry.name == key || entry.path == key)
    }
}

/// Files of a [`BridgeManifest`] to load, each once.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SelectedManifest<'a> {
    pub trees: Vec<&'a DocumentEntry>,
    pub images: Vec<&'a str>,
}

fn design_frame() -> [f32; 2] {
    DESIGN_FRAME
}

/// One exported `*.ui.json`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct DocumentEntry {
    pub id: String,
    pub name: String,
    /// Relative to the manifest.
    pub path: String,
    pub content_hash: String,
    /// Empty in a manifest of an older version.
    #[serde(default, skip_serializing_if = "DocumentDeps::is_empty")]
    pub deps: DocumentDeps,
}

/// Files that a document names, each once and sorted.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct DocumentDeps {
    /// By `component_set_path`. A set may name itself.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub trees: Vec<String>,
    /// By `asset_path`.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub images: Vec<String>,
}

impl DocumentDeps {
    pub fn is_empty(&self) -> bool {
        self.trees.is_empty() && self.images.is_empty()
    }

    pub fn of_tree(tree: &UiTree) -> Self {
        let mut deps = Self::default();
        let variants = tree.variants.iter().map(|variant| &variant.root);
        for root in variants.chain([&tree.root]) {
            deps.collect(root);
        }
        for files in [&mut deps.trees, &mut deps.images] {
            files.sort_unstable();
            files.dedup();
        }
        deps
    }

    fn collect(&mut self, node: &UiNode) {
        for fill in &node.fills {
            if let FillSpec::Image { asset_path, .. } | FillSpec::NineSlice { asset_path, .. } =
                fill
            {
                self.images.push(asset_path.clone());
            }
        }
        self.trees.extend(node.component_set_path.clone());
        for child in &node.children {
            self.collect(child);
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AssetEntry {
    pub image: ImageAsset,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub nine_slice: Option<NineSliceSpec>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ImageAsset {
    pub sha256: String,
    /// Relative to the manifest.
    pub path: String,
    pub pixel_size: [u32; 2],
    /// Filters already in the pixels of the file; the file name carries their `cache_suffix`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub baked_filters: Option<ImageFilterSpec>,
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct NineSliceSpec {
    /// Texture pixels: `[left, top, right, bottom]`.
    pub border: [f32; 4],
    pub max_corner_scale: f32,
}

impl NineSliceSpec {
    /// The same border left and right, and top and bottom.
    pub const fn axes(x: f32, y: f32) -> Self {
        Self {
            border: [x, y, x, y],
            max_corner_scale: 1.0,
        }
    }
}
