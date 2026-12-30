//! Writes screens and components as `*.ui.json`, their pictures as PNGs, and the manifest that lists both.

mod needed;

use std::collections::{BTreeMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, bail, ensure};
use figcraft_bevy_schema::{
    BridgeManifest, DocumentDeps, DocumentEntry, SCHEMA_VERSION, UiTreeKind, document_file_name,
    document_slug,
};

use crate::archive::FigCraftArchive;
use crate::assets::Assets;
use crate::convert::{Converter, Notes};
use crate::files::{create_dir, sha256_hex, way_between, write, write_if_changed};
use crate::raw::{NodeId, RawDocument, RawNode};

pub use figcraft_bevy_schema::{MANIFEST, TOKENS};

pub struct Options {
    pub out_layout: PathBuf,
    pub out_assets: PathBuf,
    /// Width and height of the screens. A game has one, upright or not.
    pub frame: [f32; 2],
    /// Names of the screens to export. Every screen when empty.
    pub screens: Vec<String>,
    /// Components and component sets too. With `screens` only the sets that these point to, for all else is in them.
    pub components: bool,
    /// Names of layers to leave out, with all that is in them, wherever they stand.
    pub exclude_layers: Vec<String>,
    /// Writes files again that are as they should be.
    pub force: bool,
}

impl Options {
    fn excluded(&self) -> HashSet<String> {
        let names = self.exclude_layers.iter().map(|name| name.trim());
        names
            .filter(|name| !name.is_empty())
            .map(String::from)
            .collect()
    }
}

#[derive(Debug, Default)]
pub struct Exported {
    /// Names of the files written now, without those that were as they should be.
    pub written: Vec<String>,
    pub screens: usize,
    pub components: usize,
    pub images: usize,
    pub images_written: usize,
    pub notes: Notes,
    /// Frames that stand where screens do and have another size.
    pub other_frames: Vec<String>,
    /// Files of the last export that this one does not list.
    pub left_over: Vec<String>,
}

/// A screen or component to export.
struct Job {
    id: NodeId,
    name: String,
    kind: UiTreeKind,
}

pub fn export(archive: &FigCraftArchive, source_file: &str, options: &Options) -> Result<Exported> {
    create_dir(&options.out_layout)?;
    create_dir(&options.out_assets)?;
    let last = Last::read(&options.out_layout, options.force)?;
    let folder = way_between(&options.out_layout, &options.out_assets)?;
    let mut converter = Converter::new(archive, Assets::new(folder));
    let mut exported = Exported::default();
    let mut manifest = BridgeManifest {
        design_frame: options.frame,
        ..BridgeManifest::new(source_file)
    };

    converter.exclude_layers = options.excluded();
    let jobs = jobs(&archive.document, options, &mut exported.other_frames)?;
    let sets = jobs
        .iter()
        .filter(|(_, job)| job.kind == UiTreeKind::ComponentSet);
    converter.set_files = sets.map(|(file, job)| (job.id, file.clone())).collect();
    for (file, job) in &jobs {
        let tree = converter.tree(job.id, job.kind);
        let Some(tree) = tree.with_context(|| job.name.clone())? else {
            continue;
        };
        let mut json = serde_json::to_vec(&tree)?;
        json.push(b'\n');
        let entry = DocumentEntry {
            deps: DocumentDeps::of_tree(&tree),
            id: tree.id,
            name: tree.name,
            path: file.clone(),
            content_hash: sha256_hex(&json),
        };
        if !last.has_document(&entry) {
            write(&options.out_layout.join(file), &json)?;
            exported.written.push(file.clone());
        }
        list(&mut manifest, job.kind).push(entry);
    }

    let Converter {
        mut store,
        assets,
        notes,
        fonts,
        exclude_layers,
        ..
    } = converter;
    exported.notes = notes;
    exported.images = assets.entries().count();
    exported.images_written =
        assets.write(&options.out_assets, &mut store, |path| last.has_image(path))?;
    manifest.assets = assets.entries().cloned().collect();
    manifest.fonts = fonts.into_iter().collect();
    exported.screens = manifest.screens.len();
    exported.components = manifest.component_sets.len();

    last.keep_the_rest(&mut manifest, &archive.document, &exclude_layers);
    exported.left_over = last.left_over(&manifest);
    let tokens = serde_json::to_vec_pretty(&archive.document.token_set()?)?;
    if write_if_changed(&options.out_layout.join(TOKENS), &tokens)? {
        exported.written.push(TOKENS.to_string());
    }
    let json = serde_json::to_vec_pretty(&manifest)?;
    write_if_changed(&options.out_layout.join(MANIFEST), &json)?;
    Ok(exported)
}

fn list(manifest: &mut BridgeManifest, kind: UiTreeKind) -> &mut Vec<DocumentEntry> {
    match kind {
        UiTreeKind::Screen => &mut manifest.screens,
        UiTreeKind::Component | UiTreeKind::ComponentSet => &mut manifest.component_sets,
    }
}

/// What to export, by the name of the file it goes to.
fn jobs(
    document: &RawDocument,
    options: &Options,
    other_frames: &mut Vec<String>,
) -> Result<BTreeMap<String, Job>> {
    let mut jobs = BTreeMap::new();
    for screen in screens(document, options, other_frames)? {
        add_job(&mut jobs, screen)?;
    }
    if options.components {
        let exclude_layers = options.excluded();
        let needed = if options.screens.is_empty() {
            None
        } else {
            let screens = jobs.values().map(|job| job.id).collect();
            Some(document.sets_in(screens, &exclude_layers)?)
        };
        let is_needed = |master: &&RawNode| match &needed {
            _ if exclude_layers.contains(master.name()) => false,
            Some(needed) => needed.contains(&master.id),
            None => document.set_of(master).is_none(),
        };
        for (type_name, kind) in [
            ("component", UiTreeKind::Component),
            ("componentSet", UiTreeKind::ComponentSet),
        ] {
            let masters = document.nodes_of_type(type_name);
            for master in masters.filter(is_needed) {
                add_job(&mut jobs, Job::new(master, kind))?;
            }
        }
    }
    Ok(jobs)
}

impl Job {
    fn new(node: &RawNode, kind: UiTreeKind) -> Self {
        Self {
            id: node.id,
            name: node.name().to_string(),
            kind,
        }
    }
}

/// The frames on a page as large as the design frame, or the ones with these names, whatever their size.
fn screens(
    document: &RawDocument,
    options: &Options,
    other_frames: &mut Vec<String>,
) -> Result<Vec<Job>> {
    let wanted = &options.screens;
    let mut frames = Vec::new();
    for root in document.roots()? {
        let node = document.node(root.id)?;
        if node.type_name() == "frame" {
            frames.push(node);
        }
    }
    let missing = |name: &&String| !frames.iter().any(|frame| frame.name() == **name);
    if let Some(name) = wanted.iter().find(missing) {
        bail!("the design has no screen {name:?}");
    }
    let mut screens = Vec::new();
    for frame in frames {
        let is_named = wanted.iter().any(|name| name == frame.name());
        let is_screen = frame.size().map(|side| side as f32) == options.frame;
        if is_named || wanted.is_empty() && is_screen {
            screens.push(Job::new(frame, UiTreeKind::Screen));
        } else if wanted.is_empty() {
            other_frames.push(frame.name().to_string());
        }
    }
    Ok(screens)
}

fn add_job(jobs: &mut BTreeMap<String, Job>, job: Job) -> Result<()> {
    let name = job.name.clone();
    ensure!(
        !document_slug(&name).is_empty(),
        "{name:?} is no name for a file"
    );
    let file = document_file_name(&name);
    ensure!(
        file != MANIFEST && file != TOKENS,
        "{name:?} would overwrite {file}: rename it"
    );
    if let Some(other) = jobs.insert(file.clone(), job) {
        bail!(
            "{:?} and {name:?} would both be {file}: rename one",
            other.name
        );
    }
    Ok(())
}

/// What the last export left in the folder.
#[derive(Default)]
struct Last {
    manifest: Option<BridgeManifest>,
    /// Paths of files that are listed, exist and need no second look.
    done: HashSet<String>,
}

impl Last {
    fn read(folder: &Path, force: bool) -> Result<Self> {
        let path = folder.join(MANIFEST);
        let Ok(json) = fs::read(&path) else {
            return Ok(Self::default());
        };
        let manifest: BridgeManifest = serde_json::from_slice(&json)
            .with_context(|| format!("{} does not parse: delete it", path.display()))?;
        if manifest.schema_version != SCHEMA_VERSION {
            return Ok(Self::default());
        }
        let is_there = |path: &&str| !force && folder.join(path).is_file();
        Ok(Self {
            done: paths(&manifest)
                .filter(is_there)
                .map(String::from)
                .collect(),
            manifest: Some(manifest),
        })
    }

    fn documents(&self) -> impl Iterator<Item = &DocumentEntry> {
        let manifest = self.manifest.iter();
        manifest.flat_map(|last| last.screens.iter().chain(&last.component_sets))
    }

    fn has_document(&self, entry: &DocumentEntry) -> bool {
        let mut documents = self.documents();
        self.done.contains(&entry.path)
            && documents
                .any(|last| last.path == entry.path && last.content_hash == entry.content_hash)
    }

    /// The name of a PNG says what it shows.
    fn has_image(&self, path: &str) -> bool {
        self.done.contains(path)
    }

    /// An export of some screens leaves the others, and all their pictures and fonts, as the last one listed them.
    fn keep_the_rest(
        &self,
        manifest: &mut BridgeManifest,
        document: &RawDocument,
        exclude_layers: &HashSet<String>,
    ) {
        let Some(last) = &self.manifest else {
            return;
        };
        let exported: HashSet<String> = paths(manifest).map(String::from).collect();
        let is_kept = |entry: &&DocumentEntry| {
            let id = entry.id.parse::<NodeId>();
            let is_in_design = id.is_ok_and(|id| document.nodes.contains_key(&id))
                && !exclude_layers.contains(&entry.name);
            is_in_design && self.done.contains(&entry.path) && !exported.contains(&entry.path)
        };
        let screens: Vec<_> = last.screens.iter().filter(is_kept).cloned().collect();
        let sets: Vec<_> = last
            .component_sets
            .iter()
            .filter(is_kept)
            .cloned()
            .collect();
        if screens.is_empty() && sets.is_empty() {
            return;
        }
        let images = last.assets.iter().filter(|entry| {
            let path = &entry.image.path;
            self.done.contains(path) && !exported.contains(path)
        });
        manifest.assets.extend(images.cloned());
        manifest.screens.extend(screens);
        manifest.component_sets.extend(sets);
        manifest.fonts.extend(last.fonts.iter().cloned());
        manifest.fonts.sort();
        manifest.fonts.dedup();
        manifest
            .assets
            .sort_by(|a, b| a.image.path.cmp(&b.image.path));
        manifest.screens.sort_by(|a, b| a.path.cmp(&b.path));
        manifest.component_sets.sort_by(|a, b| a.path.cmp(&b.path));
    }

    fn left_over(&self, manifest: &BridgeManifest) -> Vec<String> {
        let listed: HashSet<&str> = paths(manifest).collect();
        let last = self.manifest.iter().flat_map(paths);
        last.filter(|path| !listed.contains(path))
            .map(String::from)
            .collect()
    }
}

fn paths(manifest: &BridgeManifest) -> impl Iterator<Item = &str> {
    let documents = manifest.screens.iter().chain(&manifest.component_sets);
    let images = manifest.assets.iter().map(|entry| &entry.image.path);
    documents
        .map(|entry| &entry.path)
        .chain(images)
        .map(String::as_str)
}
