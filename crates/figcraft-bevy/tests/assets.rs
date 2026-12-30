//! An export read from memory, as a `wasm32` build reads one from its server.

mod common;
#[path = "assets/roots.rs"]
mod roots;

use std::fs;
use std::io::{Cursor, Write};
use std::path::Path;
use std::time::{Duration, Instant};

use bevy::asset::{LoadState, LoadedFolder, RecursiveDependencyLoadState};
use bevy::image::{CompressedImageFormats, ImageType};
use bevy::prelude::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{UiManifestAsset, UiPreloadHandles, UiPreloadProgress, UiTreeAsset};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::export::{Options, export};
use serde_json::json as value;
use tempfile::tempdir;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

fn toast() -> UiTree {
    let mut root = frame("Toast", [0.0, 0.0, 400.0, 100.0]);
    root.fills = vec![image("img/coin.png", default())];
    component(root)
}

fn manifest() -> BridgeManifest {
    let mut manifest = BridgeManifest::new("design/ui.figcraft");
    manifest.component_sets.push(DocumentEntry {
        id: "1:1".into(),
        name: "Toast".into(),
        path: "toast.ui.json".into(),
        content_hash: "0".into(),
        deps: DocumentDeps::of_tree(&toast()),
    });
    manifest.assets.push(AssetEntry {
        image: ImageAsset {
            sha256: "0".into(),
            path: "img/coin.png".into(),
            pixel_size: [1, 1],
            baked_filters: None,
        },
        nine_slice: None,
    });
    manifest
}

const FILES: [&str; 3] = ["ui/manifest.ui.json", "ui/toast.ui.json", "ui/img/coin.png"];

/// Puts one of [`FILES`] where the app finds it, also after its start.
fn add_file(app: &App, file: &str, manifest: &BridgeManifest) {
    let bytes = match file {
        "ui/manifest.ui.json" => serde_json::to_vec(manifest).expect("a manifest"),
        "ui/toast.ui.json" => json(&toast()),
        _ => PNG.to_vec(),
    };
    embed(app, file, bytes);
}

/// `lost` is the one of [`FILES`] that is not there.
fn preload(manifest: &BridgeManifest, lost: Option<&str>) -> (App, UiPreloadHandles) {
    let app = app(1080, 2400);
    for file in FILES {
        if Some(file) != lost {
            add_file(&app, file, manifest);
        }
    }
    let server = app.world().resource::<AssetServer>();
    let handles = UiPreloadHandles::load(server, "embedded://ui/manifest.ui.json");
    (app, handles)
}

fn manifests(app: &App) -> &Assets<UiManifestAsset> {
    app.world().resource()
}

fn progress(app: &App, handles: &UiPreloadHandles) -> UiPreloadProgress {
    handles.progress(app.world().resource::<AssetServer>(), manifests(app))
}

fn retry(app: &App, handles: &UiPreloadHandles) -> usize {
    handles.retry_failed(app.world().resource::<AssetServer>(), manifests(app))
}

/// Runs the app until every file is here or has failed: `[loaded, failed, total]`.
fn settle(app: &mut App, handles: &UiPreloadHandles) -> [usize; 3] {
    let start = Instant::now();
    loop {
        app.update();
        let now = progress(app, handles);
        if now.loaded + now.failed == now.total {
            return [now.loaded, now.failed, now.total];
        }
        assert!(start.elapsed() < Duration::from_secs(20), "{now:?}");
        std::thread::sleep(Duration::from_millis(1));
    }
}

fn is_ready(app: &App, handles: &UiPreloadHandles) -> bool {
    handles.is_ready(app.world().resource::<AssetServer>(), manifests(app))
}

#[test]
fn the_png_is_one() {
    let format = ImageType::Extension("png");
    let none = CompressedImageFormats::NONE;
    let image = Image::from_buffer(PNG, format, none, true, default(), default());
    assert_eq!(image.expect("a picture").size(), UVec2::ONE);
}

#[test]
fn the_manifest_loads_the_whole_export() {
    let (mut app, handles) = preload(&manifest(), None);
    assert!(!is_ready(&app, &handles));
    let only_manifest = [handles.manifest.clone().untyped()];
    assert_eq!(handles.handles(manifests(&app)), only_manifest);
    assert_eq!(settle(&mut app, &handles), [3, 0, 3]);
    assert!(is_ready(&app, &handles));

    let world = app.world();
    let export = world
        .resource::<Assets<UiManifestAsset>>()
        .get(&handles.manifest);
    let export = export.expect("the manifest");
    let trees = world.resource::<Assets<UiTreeAsset>>();
    let tree = trees.get(&export.trees["Toast"]).expect("the tree");
    assert_eq!(tree.tree, toast());
    let coin = &tree.images["img/coin.png"];
    assert_eq!(coin, &export.images["img/coin.png"], "one file, one handle");
    let all = [
        handles.manifest.clone().untyped(),
        export.trees["Toast"].clone().untyped(),
        coin.clone().untyped(),
    ];
    assert_eq!(handles.handles(manifests(&app)), all);

    let tree = tree.clone();
    let coin = coin.clone();
    let ui = figcraft_bevy::spawn_ui_tree(&mut app.world_mut().commands(), &tree);
    app.update();
    assert_eq!(get::<ImageNode>(&app, ui.root).image, coin);
}

#[test]
fn a_lost_file_comes_with_a_retry() {
    let counts = [[0, 1, 1], [2, 1, 3], [2, 1, 3]];
    for (lost, counts) in FILES.into_iter().zip(counts) {
        let (mut app, handles) = preload(&manifest(), Some(lost));
        assert_eq!(settle(&mut app, &handles), counts, "without {lost}");
        assert!(!is_ready(&app, &handles));

        assert_eq!(retry(&app, &handles), 1);
        assert_eq!(settle(&mut app, &handles), counts, "still without {lost}");
        assert!(!is_ready(&app, &handles));

        add_file(&app, lost, &manifest());
        assert_eq!(retry(&app, &handles), 1);
        assert!(!is_ready(&app, &handles));
        assert_eq!(settle(&mut app, &handles), [3, 0, 3], "with {lost}");
        assert!(is_ready(&app, &handles));
        assert_eq!(retry(&app, &handles), 0);
    }
}

#[test]
fn a_picture_that_comes_late_shows() {
    let (mut app, handles) = preload(&manifest(), Some("ui/img/coin.png"));
    settle(&mut app, &handles);
    let export = manifests(&app).get(&handles.manifest);
    let toast = export.expect("the manifest").trees["Toast"].clone();
    let trees = app.world().resource::<Assets<UiTreeAsset>>();
    let toast = trees.get(&toast).expect("the tree").clone();
    let ui = figcraft_bevy::spawn_ui_tree(&mut app.world_mut().commands(), &toast);
    app.update();
    let shown = |app: &App| {
        let images = app.world().resource::<Assets<Image>>();
        images.contains(&get::<ImageNode>(app, ui.root).image)
    };
    assert!(!shown(&app));

    add_file(&app, "ui/img/coin.png", &manifest());
    retry(&app, &handles);
    settle(&mut app, &handles);
    assert!(shown(&app));
}

#[test]
fn another_schema_is_refused() {
    let manifest = BridgeManifest {
        schema_version: SCHEMA_VERSION + 1,
        ..manifest()
    };
    let (mut app, handles) = preload(&manifest, None);
    assert_eq!(settle(&mut app, &handles), [0, 1, 1]);
}

/// A screen with a coin, a button with two states and a colour.
fn design() -> FigCraftArchive {
    let coin = "c0".repeat(32);
    let layer = |id: u64, kind: &str, name: &str, parent: u64, children: &[u64]| {
        let size = if kind == "frame" {
            [1080.0, 2400.0]
        } else {
            [40.0, 40.0]
        };
        value!({
            "id": id, "type": kind, "name": name, "parent": parent, "children": children,
            "transform": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], "width": size[0], "height": size[1],
        })
    };
    let mut picture = layer(3, "rectangle", "Coin", 2, &[]);
    picture["fills"] = value!([{
        "type": "image", "image": coin, "scale_mode": "fill", "scale": 1.0, "rotation": 0, "crop": null,
        "filters": {"exposure": 0.0, "contrast": 0.0, "saturation": 0.0, "temperature": 0.0, "tint": 0.0,
            "highlights": 0.0, "shadows": 0.0},
        "opacity": 1.0, "visible": true, "blend": "normal",
    }]);
    let document = value!({
        "format": "figcraft", "version": 1, "name": "small", "pages": [1], "current_page": 1,
        "nodes": {
            "1": {"id": 1, "type": "page", "name": "Page", "children": [2, 4], "width": 0.0, "height": 0.0},
            "2": layer(2, "frame", "Screen-Home", 1, &[3]),
            "3": picture,
            "4": layer(4, "componentSet", "Btn", 1, &[5, 6]),
            "5": layer(5, "component", "State=Ready", 4, &[]),
            "6": layer(6, "component", "State=Pressed", 4, &[]),
        },
        "next_id": 7, "styles": [], "variables": {"collections": [], "variables": []},
        "imageIndex": [{"hash": coin, "width": 1, "height": 1}],
    });
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let picture = format!("images/{coin}");
    let files = [
        ("document.json", document.to_string().into_bytes()),
        (&picture, PNG.to_vec()),
    ];
    for (name, bytes) in files {
        let started = zip.start_file(name, SimpleFileOptions::default());
        started.expect("a file in the archive");
        zip.write_all(&bytes).expect("room for it");
    }
    let bytes = zip.finish().expect("an archive").into_inner();
    FigCraftArchive::from_bytes(bytes).expect("a design")
}

fn export_to(assets: &Path) {
    let options = Options {
        out_layout: assets.join("ui"),
        out_assets: assets.join("ui/img"),
        frame: DESIGN_FRAME,
        screens: Vec::new(),
        components: true,
        exclude_layers: Vec::new(),
        force: false,
    };
    export(&design(), "small.figcraft", &options).expect("an export");
}

/// Files of the folder `ui` in `assets`, by their path in it.
fn files(assets: &Path) -> Vec<(String, Vec<u8>)> {
    let mut files = Vec::new();
    for folder in ["ui", "ui/img"] {
        for entry in fs::read_dir(assets.join(folder)).expect("a folder") {
            let name = entry.expect("an entry").file_name();
            let path = format!("{folder}/{}", name.display());
            if assets.join(&path).is_file() {
                files.push((path.clone(), fs::read(assets.join(path)).expect("a file")));
            }
        }
    }
    files.sort();
    files
}

/// Loads `ui` as one folder, with all that its files need.
fn load_folder(files: &[(String, Vec<u8>)]) -> Result<(App, Handle<LoadedFolder>), String> {
    let files = files.iter().map(|(path, bytes)| (&**path, bytes.clone()));
    let mut app = app_with_files(files.collect());
    let folder = app.world().resource::<AssetServer>().load_folder("ui");
    let start = Instant::now();
    loop {
        app.update();
        let server = app.world().resource::<AssetServer>();
        match server.recursive_dependency_load_state(&folder) {
            RecursiveDependencyLoadState::Loaded => return Ok((app, folder)),
            RecursiveDependencyLoadState::Failed(error) => return Err(error.to_string()),
            _ => assert!(
                start.elapsed() < Duration::from_secs(20),
                "it takes too long"
            ),
        }
        std::thread::sleep(Duration::from_millis(1));
    }
}

#[test]
fn an_export_loads_as_a_folder() {
    let assets = tempdir().expect("a folder");
    export_to(assets.path());
    let files = files(assets.path());
    let paths: Vec<&str> = files.iter().map(|(path, _)| &**path).collect();
    let [btn, picture, manifest, home, tokens] = paths[..] else {
        panic!("{paths:?} is not a set, a picture, the manifest, a screen and the tokens");
    };
    assert_eq!((btn, home), ("ui/btn.ui.json", "ui/screen-home.ui.json"));
    assert!(picture.ends_with(".png"));
    assert_eq!(manifest, format!("ui/{MANIFEST}"));
    assert_eq!(tokens, format!("ui/{TOKENS}"));

    let (app, folder) = load_folder(&files).expect("no file fails");
    let folders = app.world().resource::<Assets<LoadedFolder>>();
    let loaded = &folders.get(&folder).expect("the folder").handles;
    assert_eq!(loaded.len(), files.len());

    let server = app.world().resource::<AssetServer>();
    let is_here = |handle: Option<UntypedHandle>| {
        handle.is_some_and(|handle| server.is_loaded_with_dependencies(&handle))
    };
    for tree in [btn, home] {
        let tree = server.get_handle::<UiTreeAsset>(tree.to_string());
        assert!(is_here(tree.map(Handle::untyped)));
    }
    let export = server.get_handle::<UiManifestAsset>(manifest.to_string());
    assert!(is_here(export.map(Handle::untyped)));
    assert!(is_ready(&app, &UiPreloadHandles::load(server, manifest)));
}

#[test]
fn a_folder_with_a_broken_tree_fails() {
    let files = [
        ("ui/toast.ui.json".to_string(), json(&toast())),
        ("ui/img/coin.png".to_string(), PNG.to_vec()),
        ("ui/torn.ui.json".to_string(), b"{".to_vec()),
    ];
    let Err(error) = load_folder(&files) else {
        panic!("a file that is no tree");
    };
    assert!(error.contains("ui/torn.ui.json"), "{error}");
    assert!(load_folder(&files[..2]).is_ok());
}
