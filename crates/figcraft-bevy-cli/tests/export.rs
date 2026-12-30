//! Whole exports of a small design, and what a second one writes again.

mod common;

use std::fs;
use std::path::PathBuf;

use common::{Picture, image_fill, layer, open, picture};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::export::{Exported, MANIFEST, Options, TOKENS, export};
use figcraft_bevy_schema::{BridgeManifest, DESIGN_FRAME, DocumentDeps, TokenSet, UiTree};
use image::{Rgba, RgbaImage};
use serde_json::{Value, json};
use tempfile::{TempDir, tempdir};

struct Export {
    folder: TempDir,
}

impl Export {
    fn new() -> Self {
        Self {
            folder: tempdir().unwrap(),
        }
    }

    fn options(&self, screens: &[&str]) -> Options {
        Options {
            out_layout: self.folder.path().join("ui/layout"),
            out_assets: self.folder.path().join("ui/sprites"),
            frame: DESIGN_FRAME,
            screens: screens.iter().map(|name| name.to_string()).collect(),
            components: true,
            exclude_layers: Vec::new(),
            force: false,
        }
    }

    fn run(&self, archive: &FigCraftArchive) -> Exported {
        export(archive, "small.figcraft", &self.options(&[])).unwrap()
    }

    fn file(&self, name: &str) -> PathBuf {
        self.folder.path().join("ui/layout").join(name)
    }

    fn manifest(&self) -> BridgeManifest {
        serde_json::from_slice(&fs::read(self.file(MANIFEST)).unwrap()).unwrap()
    }
}

fn art() -> Picture {
    picture(&RgbaImage::from_pixel(4, 4, Rgba([90, 60, 30, 255])))
}

fn frame(id: u64, name: &str, art: u64) -> Value {
    framed(id, name, art, DESIGN_FRAME)
}

fn framed(id: u64, name: &str, art: u64, [width, height]: [f32; 2]) -> Value {
    let size = [1200.0 * id as f64, 0.0, width.into(), height.into()];
    layer(id, "frame", name, size, json!({"children": [art]}))
}

fn shown(id: u64, parent: u64, art: &Picture, exposure: f64) -> Value {
    let fills = image_fill(art, Value::Null, json!({"exposure": exposure}));
    let more = json!({"parent": parent, "fills": fills});
    layer(id, "rectangle", "Art", [0.0, 0.0, 40.0, 40.0], more)
}

/// The screens `Home` and `Shop`, the second with a darker picture, a component and a frame that is no screen.
fn small(shop_exposure: f64) -> FigCraftArchive {
    let art = art();
    let chip = [0.0, 3000.0, 80.0, 40.0];
    let layers = vec![
        frame(2, "Screen-Home", 3),
        shown(3, 2, &art, 0.0),
        frame(4, "Screen-Shop", 5),
        shown(5, 4, &art, shop_exposure),
        layer(6, "component", "Chip / Rule", chip, json!({})),
        layer(7, "frame", "Sheet", [0.0, 4000.0, 300.0, 300.0], json!({})),
    ];
    open(layers, &[&art])
}

#[test]
fn an_export_writes_all_that_its_manifest_lists() {
    let out = Export::new();
    let exported = out.run(&small(-0.2));
    assert_eq!((exported.screens, exported.components), (2, 1));
    assert_eq!((exported.images, exported.images_written), (2, 2));
    assert_eq!(exported.other_frames, ["Sheet"]);

    let manifest = out.manifest();
    assert_eq!(manifest.source_file, "small.figcraft");
    let documents = manifest.screens.iter().chain(&manifest.component_sets);
    let documents: Vec<_> = documents.collect();
    let paths: Vec<_> = documents.iter().map(|entry| entry.path.as_str()).collect();
    assert_eq!(
        paths,
        [
            "screen-home.ui.json",
            "screen-shop.ui.json",
            "chip-rule.ui.json"
        ]
    );
    for entry in documents {
        let json = fs::read(out.file(&entry.path)).unwrap();
        let tree: UiTree = serde_json::from_slice(&json).unwrap();
        assert_eq!(entry.deps, DocumentDeps::of_tree(&tree));
    }
    for entry in &manifest.assets {
        assert!(entry.image.path.starts_with("../sprites/"));
        let size = image::image_dimensions(out.file(&entry.image.path)).unwrap();
        assert_eq!(entry.image.pixel_size, [size.0, size.1]);
    }
    let tokens = fs::read(out.file(TOKENS)).unwrap();
    serde_json::from_slice::<TokenSet>(&tokens).unwrap();
}

/// `Screen-Home` shows a `Card` that is locked. Only the one that is ready has a picture.
#[test]
fn the_manifest_tells_what_a_screen_reaches() {
    let art = art();
    let card = |id: u64, state: &str, children: Value| {
        let more = json!({"parent": 10, "children": children});
        layer(id, "component", state, [0.0, 0.0, 80.0, 40.0], more)
    };
    let variants = json!({"children": [11, 12]});
    let archive = open(
        vec![
            frame(2, "Screen-Home", 3),
            json!({
                "id": 3, "parent": 2, "mirror": true, "source": 12, "children": [],
                "kind": {"type": "instance", "component": 12}, "transform": [1.0, 0.0, 0.0, 1.0, 40.0, 80.0],
            }),
            frame(4, "Screen-Shop", 5),
            shown(5, 4, &art, -0.2),
            layer(
                10,
                "componentSet",
                "Card",
                [0.0, 3000.0, 200.0, 200.0],
                variants,
            ),
            card(11, "State=Ready", json!([13])),
            card(12, "State=Locked", json!([])),
            shown(13, 11, &art, 0.0),
        ],
        &[&art],
    );
    let out = Export::new();
    out.run(&archive);
    let manifest = out.manifest();
    assert_eq!(manifest.assets.len(), 2);

    let home = manifest.select_roots(&["Screen-Home"]).unwrap();
    let trees: Vec<_> = home.trees.iter().map(|entry| entry.path.as_str()).collect();
    assert_eq!(trees, ["card.ui.json", "screen-home.ui.json"]);
    let [picture] = home.images[..] else {
        panic!("{:?} is not the one picture of the card", home.images);
    };
    assert!(!picture.contains("exp-20"), "{picture} is that of the shop");
    assert!(out.file(picture).is_file());
}

#[test]
fn a_second_export_writes_only_what_changed() {
    let out = Export::new();
    out.run(&small(-0.2));
    let again = out.run(&small(-0.2));
    assert_eq!(again.written, [""; 0]);
    assert_eq!((again.images, again.images_written), (2, 0));

    let changed = out.run(&small(-0.4));
    assert_eq!(changed.written, ["screen-shop.ui.json"]);
    assert_eq!(changed.images_written, 1);
    let [left_over] = changed.left_over.as_slice() else {
        panic!("{:?} is not the one old picture", changed.left_over);
    };
    assert!(left_over.ends_with("_exp-20.png"));
}

#[test]
fn a_file_that_went_missing_is_written_again() {
    let out = Export::new();
    out.run(&small(-0.2));
    let picture = out.file(&out.manifest().assets[0].image.path);
    fs::remove_file(&picture).unwrap();
    fs::remove_file(out.file("screen-home.ui.json")).unwrap();
    let again = out.run(&small(-0.2));
    assert_eq!(again.written, ["screen-home.ui.json"]);
    assert_eq!(again.images_written, 1);
    assert!(picture.is_file());
}

#[test]
fn the_screens_have_the_frame_that_is_asked_for() {
    let out = Export::new();
    let wide = [2400.0, 1080.0];
    let art = art();
    let layers = vec![
        framed(2, "Screen-Wide", 3, wide),
        shown(3, 2, &art, 0.0),
        frame(4, "Screen-Upright", 5),
        shown(5, 4, &art, 0.0),
    ];
    let options = Options {
        frame: wide,
        ..out.options(&[])
    };
    let exported = export(&open(layers, &[&art]), "small.figcraft", &options).unwrap();
    assert_eq!(exported.other_frames, ["Screen-Upright"]);

    let manifest = out.manifest();
    assert_eq!(manifest.design_frame, wide);
    let names: Vec<_> = manifest.screens.iter().map(|entry| &*entry.name).collect();
    assert_eq!(names, ["Screen-Wide"]);
    let tree = fs::read(out.file("screen-wide.ui.json")).unwrap();
    let tree: UiTree = serde_json::from_slice(&tree).unwrap();
    assert_eq!(tree.design_size, wide);
}

#[test]
fn force_writes_every_file() {
    let out = Export::new();
    out.run(&small(-0.2));
    let options = Options {
        force: true,
        ..out.options(&[])
    };
    let forced = export(&small(-0.2), "small.figcraft", &options).unwrap();
    assert_eq!((forced.written.len(), forced.images_written), (3, 2));
}

#[test]
fn an_export_of_one_screen_keeps_the_others() {
    let out = Export::new();
    out.run(&small(-0.2));
    let before = out.manifest();
    let options = Options {
        components: false,
        ..out.options(&["Screen-Shop"])
    };
    let exported = export(&small(-0.4), "small.figcraft", &options).unwrap();
    assert_eq!(exported.screens, 1);
    let after = out.manifest();
    assert_eq!(after.screens[0], before.screens[0]);
    assert_ne!(
        after.screens[1].content_hash,
        before.screens[1].content_hash
    );
    assert_eq!(after.component_sets, before.component_sets);
}

#[test]
fn the_manifest_names_the_fonts_of_the_texts() {
    let label = |id: u64, style: &str| {
        let style = json!({"font_family": "Baloo 2", "font_style": style, "font_size": 34.0});
        let more = json!({"parent": id - 1, "characters": "GO", "style": style, "fills": []});
        layer(id, "text", "Label", [0.0, 0.0, 90.0, 40.0], more)
    };
    let layers = vec![
        frame(2, "Screen-Home", 3),
        label(3, "ExtraBold"),
        frame(4, "Screen-Shop", 5),
        label(5, "Bold"),
    ];
    let archive = open(layers, &[]);
    let out = Export::new();
    out.run(&archive);
    let fonts = ["Baloo 2 Bold", "Baloo 2 ExtraBold"];
    assert_eq!(out.manifest().fonts, fonts);
    export(&archive, "", &out.options(&["Screen-Shop"])).unwrap();
    assert_eq!(
        out.manifest().fonts,
        fonts,
        "those of the other screens stay"
    );
}

#[test]
fn a_screen_that_is_not_there_is_an_error() {
    let out = Export::new();
    let error = export(&small(0.0), "small.figcraft", &out.options(&["Screen-Hme"])).unwrap_err();
    assert!(error.to_string().contains("Screen-Hme"), "{error}");
}

#[test]
fn names_that_give_one_file_are_an_error() {
    let same = |first: &str, second: &str| {
        let art = art();
        let layers = vec![
            frame(2, first, 3),
            shown(3, 2, &art, 0.0),
            frame(4, second, 5),
            shown(5, 4, &art, 0.0),
        ];
        let out = Export::new();
        let error = export(&open(layers, &[&art]), "", &out.options(&[])).unwrap_err();
        error.to_string()
    };
    assert!(same("Screen-Home", "Screen Home").contains("screen-home.ui.json"));
    assert!(same("Screen-Home", "Tokens").contains("would overwrite tokens.ui.json"));
}
