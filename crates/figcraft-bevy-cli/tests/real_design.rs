//! Reads the design of a game that uses the bridge, where it lies on this machine. It is never written to.

mod common;
#[path = "real_design/plates.rs"]
mod plates;

use std::collections::HashSet;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use common::is_installed;
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::codegen::{Listing, tokens_rs};
use figcraft_bevy_cli::concentric::{Options, check};
use figcraft_bevy_cli::export::{self, MANIFEST, export};
use figcraft_bevy_cli::images::{ImageRef, extract_images};
use figcraft_bevy_cli::ui_checks::{
    self, ButtonOptions, Check, PlateOptions, TextColor, TextContrast,
};
use figcraft_bevy_schema::{BridgeManifest, FillSpec, UiNode, UiTree};
use sha2::{Digest, Sha256};
use tempfile::tempdir;

const DESIGN: &str = "Projects/demo-red-tides/design/red-tides-ui.figcraft";
/// The save the numbers below were counted in. The design goes on; a later save is only read through.
const COUNTED_SAVE: &str = "b8ec6947a4ed63f707ee0d2d5bc381939529a89316579ded479a2c3c740ee69b";
/// How this design names the components that are pictures.
const PICTURES: [&str; 5] = ["Icon-", "Art-", "Portrait-", "Bg-", "Sheet-"];

struct Design {
    archive: FigCraftArchive,
    is_counted_save: bool,
}

impl Design {
    /// Screens may stand upright or lie.
    fn frame(&self) -> [f32; 2] {
        let document = &self.archive.document;
        let roots = document.roots().unwrap();
        let screen = roots.iter().find(|root| root.name.starts_with("Screen-"));
        let screen = document.node(screen.unwrap().id).unwrap();
        screen.size().map(|side| side as f32)
    }
}

fn design() -> Option<Design> {
    let path: PathBuf = env::home_dir()?.join(DESIGN);
    let Ok(bytes) = fs::read(&path) else {
        eprintln!("skipped: {} is not on this machine", path.display());
        return None;
    };
    let save: String = Sha256::digest(&bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let is_counted_save = save == COUNTED_SAVE;
    if !is_counted_save {
        eprintln!("the design was saved again ({save}): its numbers are not compared");
    }
    Some(Design {
        archive: FigCraftArchive::from_bytes(bytes).unwrap(),
        is_counted_save,
    })
}

#[test]
fn every_layer_resolves() {
    let Some(Design {
        archive,
        is_counted_save,
    }) = design()
    else {
        return;
    };
    let document = &archive.document;
    for id in document.nodes.keys() {
        let node = document.resolve(*id).unwrap();
        assert!(
            !node.type_name().is_empty() && node.name.is_some(),
            "layer {id} has no type or name"
        );
    }
    for root in document.roots().unwrap() {
        document.layer_tree(root.id).unwrap();
    }
    if is_counted_save {
        let counts = (
            document.variables.variables.len(),
            document.styles.len(),
            document.image_index.len(),
        );
        assert_eq!((document.nodes.len(), counts), (22_151, (54, 17, 95)));
    }
}

#[test]
fn a_filter_set_on_an_instance_is_read() {
    let Some(Design {
        archive,
        is_counted_save: true,
    }) = design()
    else {
        return;
    };
    let document = &archive.document;
    let set = document
        .nodes_of_type("componentSet")
        .find(|set| set.name() == "Btn-Surge")
        .unwrap();
    let variants = set
        .children
        .iter()
        .map(|id| document.layer_tree(*id).unwrap());
    let cooldown = variants
        .into_iter()
        .find(|variant| variant.node.name() == "State=Cooldown")
        .unwrap();
    let mut open = vec![&cooldown];
    let medallion = loop {
        let layer = open.pop().expect("a Medallion");
        if layer.node.name() == "Medallion" {
            break layer;
        }
        open.extend(&layer.children);
    };
    let image = ImageRef::of(medallion.node.image_fill().unwrap()).unwrap();
    assert_eq!(
        (image.filters.exposure, image.filters.saturation),
        (-0.2, -0.65)
    );
    assert!(image.file_name().ends_with("_exp-20_sat-65.png"));
}

#[test]
fn every_picture_and_plate_extracts() {
    let Some(Design {
        archive,
        is_counted_save,
    }) = design()
    else {
        return;
    };
    let out = tempdir().unwrap();
    let extraction = extract_images(&archive, out.path()).unwrap();
    assert!(
        extraction
            .files
            .iter()
            .all(|file| out.path().join(file).is_file())
    );
    if is_counted_save {
        assert_eq!(
            (
                extraction.files.len(),
                extraction.filtered,
                extraction.nine_slices.len()
            ),
            (97, 2, 19)
        );
    }
}

#[test]
fn nested_corners_are_concentric() {
    let Some(Design {
        archive,
        is_counted_save,
    }) = design()
    else {
        return;
    };
    let options = Options {
        picture_prefixes: PICTURES.map(String::from).to_vec(),
        ..Options::default()
    };
    let report = check(&archive, &options).unwrap();
    assert!(report.pairs > 0);
    if is_counted_save {
        // The check through renders of figcraft-cli that this design was made with counts 831 and 122: pictures too.
        assert_eq!((report.pairs, report.skipped), (639, 15));
        assert_eq!(report.violations, []);
    }
}

/// The rules of this game for `check-ui`.
fn ui_rules() -> ui_checks::Options {
    let names = |names: &[&str]| names.iter().map(|name| name.to_string()).collect();
    ui_checks::Options {
        checks: vec![
            Check::FontSize,
            Check::ButtonParts,
            Check::PortraitSize,
            Check::TextOnPlate,
        ],
        pages: names(&["Screens", "Components"]),
        skip_root_prefixes: names(&["Sheet-"]),
        buttons: ButtonOptions {
            button_prefixes: names(&["Btn-", "Hud-MillButton", "Card-Morph"]),
            allowed_moves: vec![("Btn-Toggle".into(), "Knob".into())],
            picture_prefixes: names(&PICTURES),
            ..ButtonOptions::default()
        },
        plates: PlateOptions {
            contrasts: vec![TextContrast {
                color: TextColor::Variable("color/text/short".into()),
                min_ratio: 4.4,
            }],
            dark_plates: names(&["Plate-Price", "Plate-Dark", "Art-Portcullis"]),
            forbidden: vec![("Art-EmblemGem".into(), "Plate-BtnGreen".into())],
        },
        ..ui_checks::Options::default()
    }
}

#[test]
fn every_ui_check_passes() {
    let Some(Design { archive, .. }) = design() else {
        return;
    };
    let reports = ui_checks::check(&archive.document, &ui_rules()).unwrap();
    assert_eq!(reports.len(), 4);
    for report in &reports {
        println!("{report}");
        assert!(report.passes(), "a fault of the design:\n{report}");
    }
}

#[test]
fn a_whole_export_is_complete_and_a_second_one_writes_nothing() {
    let (Some(design), true) = (design(), is_installed()) else {
        return;
    };
    let out = tempdir().unwrap();
    let assets = out.path().join("assets/ui");
    let options = export::Options {
        out_layout: assets.join("layout"),
        out_assets: assets.join("sprites"),
        frame: design.frame(),
        screens: Vec::new(),
        components: true,
        exclude_layers: Vec::new(),
        force: false,
    };
    let first = export(&design.archive, "ui.figcraft", &options).unwrap();
    assert_eq!(first.images, first.images_written);
    if design.is_counted_save {
        let counts = (first.screens, first.components, first.images);
        assert_eq!(counts, (32, 209, 247));
    }

    let manifest = fs::read(options.out_layout.join(MANIFEST)).unwrap();
    let manifest: BridgeManifest = serde_json::from_slice(&manifest).unwrap();
    let listed = manifest.assets.iter().map(|entry| &*entry.image.path);
    let listed: HashSet<&str> = listed.collect();
    let sets = manifest.component_sets.iter().map(|entry| &*entry.path);
    let sets: HashSet<&str> = sets.collect();
    let mut bytes = 0;
    for entry in manifest.screens.iter().chain(&manifest.component_sets) {
        let json = fs::read(options.out_layout.join(&entry.path)).unwrap();
        bytes += json.len();
        let tree: UiTree = serde_json::from_slice(&json).unwrap();
        let variants = tree.variants.iter().map(|variant| &variant.root);
        let roots: Vec<&UiNode> = variants.chain([&tree.root]).collect();
        for path in roots.iter().flat_map(|root| pictures(root)) {
            assert!(listed.contains(path), "{path} of {} is lost", tree.name);
        }
        for path in roots.iter().flat_map(|root| set_files(root)) {
            assert!(sets.contains(path), "{path} of {} is lost", tree.name);
        }
    }
    if design.is_counted_save {
        assert!(
            bytes < 6_000_000,
            "{bytes} bytes: do hosts hold whole sets?"
        );
    }

    let tokens = design.archive.document.token_set().unwrap();
    let listing = Listing::read(&options.out_layout.join(MANIFEST)).unwrap();
    let files = listing.layouts.iter().chain(&listing.images);
    for path in files {
        let file = out.path().join("assets").join(Path::new(path));
        assert!(file.is_file(), "{path} is not there");
    }
    tokens_rs("ui.figcraft", &tokens, Some(&listing)).unwrap();

    let second = export(&design.archive, "ui.figcraft", &options).unwrap();
    assert_eq!((second.written.len(), second.images_written), (0, 0));
}

#[test]
fn an_export_of_one_screen_has_all_it_points_to_and_nothing_else() {
    let (Some(design), true) = (design(), is_installed()) else {
        return;
    };
    let roots = design.archive.document.roots().unwrap();
    let screen = roots.iter().find(|root| root.name.starts_with("Screen-"));
    let out = tempdir().unwrap();
    let options = export::Options {
        out_layout: out.path().join("layout"),
        out_assets: out.path().join("sprites"),
        frame: design.frame(),
        screens: vec![screen.unwrap().name.clone()],
        components: true,
        exclude_layers: Vec::new(),
        force: false,
    };
    export(&design.archive, "ui.figcraft", &options).unwrap();
    let manifest = fs::read(options.out_layout.join(MANIFEST)).unwrap();
    let manifest: BridgeManifest = serde_json::from_slice(&manifest).unwrap();
    let mut open = vec![manifest.screens[0].path.clone()];
    let (mut documents, mut images) = (HashSet::new(), HashSet::new());
    while let Some(path) = open.pop() {
        if !documents.insert(path.clone()) {
            continue;
        }
        let json = fs::read(options.out_layout.join(&path)).unwrap();
        let tree: UiTree = serde_json::from_slice(&json).unwrap();
        let variants = tree.variants.iter().map(|variant| &variant.root);
        for root in variants.chain([&tree.root]) {
            open.extend(set_files(root).into_iter().map(String::from));
            images.extend(pictures(root).into_iter().map(String::from));
        }
    }
    let listed = manifest.screens.iter().chain(&manifest.component_sets);
    let listed: HashSet<String> = listed.map(|entry| entry.path.clone()).collect();
    let assets = manifest.assets.iter();
    let assets: HashSet<String> = assets.map(|entry| entry.image.path.clone()).collect();
    assert_eq!((documents, images), (listed, assets));
}

/// Files of the sets that hosts take their other variants from.
fn set_files(node: &UiNode) -> Vec<&str> {
    let own = node.component_set_path.as_deref().into_iter();
    let below = node.children.iter().flat_map(set_files);
    own.chain(below).collect()
}

fn pictures(node: &UiNode) -> Vec<&str> {
    let own = node.fills.iter().filter_map(|fill| match fill {
        FillSpec::Image { asset_path, .. } | FillSpec::NineSlice { asset_path, .. } => {
            Some(asset_path.as_str())
        }
        _ => None,
    });
    own.chain(node.children.iter().flat_map(pictures)).collect()
}
