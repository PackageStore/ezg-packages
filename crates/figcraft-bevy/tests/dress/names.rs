//! The runtime knows a loaded set by the file name the exporter gives it.

use std::fs;
use std::io::{Cursor, Write};

use bevy::prelude::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{UiDress, UiTreeAsset, spawn_ui_tree_with};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::export::{Options, export};
use serde_json::json;
use tempfile::tempdir;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

use super::common::sets::{host, set, variant};
use super::common::{app, screen};

/// A design with nothing but a set `name`.
fn design(name: &str) -> FigCraftArchive {
    let layer = |id: u32, kind: &str, name: &str, parent: u32, children: &[u32]| {
        json!({
            "id": id, "type": kind, "name": name, "parent": parent, "children": children,
            "transform": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], "width": 40.0, "height": 40.0,
        })
    };
    let document = json!({
        "format": "figcraft", "version": 1, "name": "small", "pages": [1], "current_page": 1,
        "nodes": {
            "1": {"id": 1, "type": "page", "name": "Page", "children": [2], "width": 0.0, "height": 0.0},
            "2": layer(2, "componentSet", name, 1, &[3]),
            "3": layer(3, "component", "State=A", 2, &[]),
        },
        "next_id": 4, "styles": [], "variables": {"collections": [], "variables": []},
        "imageIndex": [],
    });
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let started = zip.start_file("document.json", SimpleFileOptions::default());
    started.expect("a file in the archive");
    let json = document.to_string();
    zip.write_all(json.as_bytes()).expect("room for it");
    let bytes = zip.finish().expect("an archive").into_inner();
    FigCraftArchive::from_bytes(bytes).expect("a design")
}

/// The file the exporter writes the set `name` to.
fn file_of(name: &str) -> String {
    let folder = tempdir().expect("a folder");
    let options = Options {
        out_layout: folder.path().join("ui"),
        out_assets: folder.path().join("ui/img"),
        frame: DESIGN_FRAME,
        screens: Vec::new(),
        components: true,
        exclude_layers: Vec::new(),
        force: false,
    };
    export(&design(name), "small.figcraft", &options).expect("an export");
    let manifest = fs::read(folder.path().join("ui").join(MANIFEST)).expect("a manifest");
    let manifest: BridgeManifest = serde_json::from_slice(&manifest).expect("a manifest");
    manifest.component_sets[0].path.clone()
}

fn asset(tree: UiTree) -> UiTreeAsset {
    UiTreeAsset {
        tree,
        images: default(),
        sets: default(),
    }
}

/// Whether a host of `file` finds its `B` in one of `sets` before the commands run.
fn finds(file: &str, sets: &[&str]) -> bool {
    let mut trees = Assets::<UiTreeAsset>::default();
    for name in sets {
        let b = variant("B", vec![variant("OnlyInB", vec![])]);
        trees.add(asset(set(name, vec![variant("A", vec![]), b])));
    }
    let screen = asset(screen(vec![host("Host", file, variant("A", vec![]))]));
    let mut dress = UiDress::default();
    dress.state("Host", "B");
    let mut app = app(1080, 2400);
    let mut commands = app.world_mut().commands();
    let ui = spawn_ui_tree_with(&mut commands, &screen, &trees, &dress);
    ui.get("State=OnlyInB").is_some()
}

#[test]
fn a_set_is_known_by_its_exported_file() {
    for name in ["Btn-Surge", "Badge / Größe_2", "  Card (Élite)--XL "] {
        let file = file_of(name);
        assert!(finds(&file, &["Other", name]), "{name:?} is {file}");
        assert!(finds(&format!("../kit/{file}"), &[name]), "in a folder");
    }
}

#[test]
fn two_sets_of_one_file_name_wait_for_the_asset_server() {
    assert!(!finds("btn.ui.json", &["Btn", "btn"]));
}
