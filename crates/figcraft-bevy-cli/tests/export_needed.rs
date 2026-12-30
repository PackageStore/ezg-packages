//! Exports of some screens with the component sets they point to, and what they leave out.

mod common;

use std::path::Path;

use common::{Picture, image_fill, layer, open, picture, plate_pixels, radius, slices, solid};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::export::{Exported, MANIFEST, Options, export};
use figcraft_bevy_schema::{BridgeManifest, CornerRadii, DESIGN_FRAME, FillSpec, UiNode, UiTree};
use image::{Rgba, RgbaImage};
use serde_json::{Value, json};
use tempfile::tempdir;

fn component(id: u64, name: &str, more: Value) -> Value {
    layer(id, "component", name, [0.0, 0.0, 80.0, 40.0], more)
}

fn set(id: u64, name: &str, variants: [u64; 2]) -> Value {
    let more = json!({"children": variants});
    layer(id, "componentSet", name, [0.0, 0.0, 200.0, 200.0], more)
}

fn screen(id: u64, name: &str, children: Value) -> Value {
    let size = [1200.0 * id as f64, 5000.0, 1080.0, 2400.0];
    layer(id, "frame", name, size, json!({"children": children}))
}

fn instance(id: u64, parent: u64, component: u64) -> Value {
    json!({
        "id": id, "parent": parent, "mirror": true, "source": component, "children": [],
        "kind": {"type": "instance", "component": component}, "transform": [1.0, 0.0, 0.0, 1.0, 40.0, 80.0],
    })
}

/// `Screen-Home` shows a `Card` that is locked, with a `Badge`, no set, that has a `Gem`. The card that is ready has a
/// `Lamp`, and the lamp that is off a picture. A `Ghost` stands for what the game draws, a `Mark` for a place.
/// `Screen-Shop` shows a `Toast` with another picture.
fn design() -> FigCraftArchive {
    let arts = [90, 120].map(shade);
    let tagged = |id: u64, component: u64, tags: Value| {
        let mut layer = instance(id, 2, component);
        layer["plugin_data"] = tags;
        layer
    };
    let mut badge = instance(14, 12, 30);
    badge["children"] = json!([15]);
    let mut toast = instance(6, 5, 40);
    toast["children"] = json!([8]);
    let mut gem = instance(15, 14, 61);
    gem["source"] = json!(31);
    let layers = vec![
        screen(2, "Screen-Home", json!([3, 4, 7])),
        instance(3, 2, 12),
        tagged(4, 51, json!({"role": "placeholder-not-exported"})),
        tagged(7, 71, json!({"rectOnly": "1"})),
        screen(5, "Screen-Shop", json!([6])),
        toast,
        json!({"id": 8, "parent": 6, "mirror": true, "source": 41, "children": []}),
        set(10, "Card", [11, 12]),
        component(11, "State=Ready", json!({"parent": 10, "children": [13]})),
        component(12, "State=Locked", json!({"parent": 10, "children": [14]})),
        instance(13, 11, 21),
        badge,
        gem,
        set(20, "Lamp", [21, 22]),
        component(21, "Lit=On", json!({"parent": 20})),
        component(22, "Lit=Off", json!({"parent": 20, "children": [23]})),
        art(23, 22, "Art", &arts[0]),
        component(30, "Badge", json!({"children": [31]})),
        instance(31, 30, 61),
        component(40, "Toast", json!({"children": [41]})),
        art(41, 40, "Art", &arts[1]),
        set(50, "Ghost", [51, 52]),
        component(51, "State=On", json!({"parent": 50})),
        component(52, "State=Off", json!({"parent": 50})),
        set(60, "Gem", [61, 62]),
        component(61, "Size=S", json!({"parent": 60})),
        component(62, "Size=L", json!({"parent": 60})),
        set(70, "Mark", [71, 72]),
        component(71, "Size=S", json!({"parent": 70})),
        component(72, "Size=L", json!({"parent": 70})),
    ];
    open(layers, &arts.each_ref())
}

fn run(folder: &Path, screens: &[&str]) -> (Exported, BridgeManifest) {
    run_without(&[], &design(), folder, screens)
}

fn run_without(
    exclude_layers: &[&str],
    archive: &FigCraftArchive,
    folder: &Path,
    screens: &[&str],
) -> (Exported, BridgeManifest) {
    let names = |names: &[&str]| names.iter().map(|name| name.to_string()).collect();
    let options = Options {
        out_layout: folder.join("layout"),
        out_assets: folder.join("sprites"),
        frame: DESIGN_FRAME,
        screens: names(screens),
        components: true,
        exclude_layers: names(exclude_layers),
        force: false,
    };
    let exported = export(archive, "small.figcraft", &options).unwrap();
    let manifest = std::fs::read(options.out_layout.join(MANIFEST)).unwrap();
    (exported, serde_json::from_slice(&manifest).unwrap())
}

fn components(manifest: &BridgeManifest) -> Vec<&str> {
    let entries = manifest.component_sets.iter();
    entries.map(|entry| entry.name.as_str()).collect()
}

#[test]
fn named_screens_bring_only_the_sets_they_point_to() {
    let folder = tempdir().unwrap();
    let (exported, manifest) = run(folder.path(), &["Screen-Home"]);
    assert_eq!(components(&manifest), ["Card", "Gem", "Lamp"]);
    assert_eq!((exported.screens, exported.components), (1, 3));
    assert_eq!(
        (exported.images, exported.images_written),
        (1, 1),
        "that of a variant that does not show"
    );
    let files = |name: &str| folder.path().join(name).read_dir().unwrap().count();
    let (documents, tokens_and_manifest) = (4, 2);
    assert_eq!(files("layout"), documents + tokens_and_manifest);
    assert_eq!(files("sprites"), 1);
}

#[test]
fn all_screens_bring_every_component() {
    let folder = tempdir().unwrap();
    let (exported, manifest) = run(folder.path(), &[]);
    let all = ["Badge", "Card", "Gem", "Ghost", "Lamp", "Mark", "Toast"];
    assert_eq!(components(&manifest), all);
    assert_eq!((exported.screens, exported.images), (2, 2));
}

#[test]
fn a_screen_more_keeps_what_was_there() {
    let folder = tempdir().unwrap();
    run(folder.path(), &["Screen-Shop"]);
    let (exported, manifest) = run(folder.path(), &["Screen-Home"]);
    assert_eq!((exported.screens, exported.components), (1, 3));
    assert_eq!((manifest.screens.len(), manifest.assets.len()), (2, 2));

    run(folder.path(), &[]);
    let (exported, manifest) = run(folder.path(), &["Screen-Home"]);
    assert_eq!((exported.components, manifest.component_sets.len()), (3, 7));
    assert_eq!((exported.written.len(), exported.left_over.len()), (0, 0));
}

fn shade(shade: u8) -> Picture {
    picture(&RgbaImage::from_pixel(4, 4, Rgba([shade, 60, 30, 255])))
}

fn art(id: u64, parent: u64, name: &str, art: &Picture) -> Value {
    let more = json!({"parent": parent, "fills": image_fill(art, Value::Null, json!({}))});
    layer(id, "rectangle", name, [0.0, 0.0, 40.0, 40.0], more)
}

/// A shape that only `figcraft-cli` can draw.
fn arc(id: u64, parent: u64) -> Value {
    let more =
        json!({"parent": parent, "fills": solid(), "start": 0.0, "sweep": 3.0, "inner": 0.5});
    layer(id, "ellipse", "Arc", [0.0, 0.0, 40.0, 40.0], more)
}

/// The only screen of the export in `folder`.
fn home(folder: &Path, manifest: &BridgeManifest) -> UiNode {
    assert_eq!(manifest.screens.len(), 1);
    let json = std::fs::read(folder.join("layout").join(&manifest.screens[0].path)).unwrap();
    serde_json::from_slice::<UiTree>(&json).unwrap().root
}

fn names(node: &UiNode) -> Vec<&str> {
    let children = node.children.iter();
    children.map(|child| child.name.as_str()).collect()
}

/// Checks that these pictures, and no others, are in the manifest and in the folder.
fn assert_pictures(folder: &Path, manifest: &BridgeManifest, pictures: &[&Picture]) {
    let listed = manifest.assets.iter().map(|entry| entry.image.path.clone());
    let wanted = pictures.iter();
    let wanted = wanted.map(|picture| format!("../sprites/{}.png", picture.hash));
    assert_eq!(listed.collect::<Vec<_>>(), wanted.collect::<Vec<_>>());
    let files = folder.join("sprites").read_dir().unwrap().count();
    assert_eq!(files, pictures.len());
}

/// `Screen-Home` with a `Backdrop` of a picture, a plate, a `Smoke` and these arcs, and one more in its `Panel`. A
/// component has that name too. All but `shown` stands only in those.
fn stage(shown: &Picture, arcs: &[u64]) -> FigCraftArchive {
    let [far, near, puff] = [10, 20, 30].map(shade);
    let plate = picture(&plate_pixels(40, 12.0, 4));
    let mut backdrop = art(3, 2, "Backdrop", &far);
    backdrop["type"] = json!("frame");
    backdrop["children"] = json!([&[30, 31, 32], arcs].concat());
    let panel = json!({"parent": 2, "children": [6, 7]});
    let box_of = json!({"parent": 3, "children": (40..49).collect::<Vec<_>>()});
    let mut layers = vec![
        screen(2, "Screen-Home", json!([3, 4, 5])),
        backdrop,
        instance(30, 3, 71),
        layer(31, "frame", "Plate", [0.0, 0.0, 124.0, 124.0], box_of),
        art(32, 3, "Art", shown),
        layer(4, "frame", "Panel", [0.0, 0.0, 400.0, 400.0], panel),
        art(6, 4, "Backdrop", &near),
        art(7, 4, "Label", shown),
        art(5, 2, "Art", shown),
        set(70, "Smoke", [71, 72]),
        component(71, "Size=S", json!({"parent": 70})),
        component(72, "Size=L", json!({"parent": 70, "children": [73]})),
        art(73, 72, "Puff", &puff),
        component(80, "Backdrop", json!({"children": [81]})),
        art(81, 80, "Art", &far),
    ];
    layers.extend(slices(40, 31, &plate, 14.0, 96.0));
    layers.extend(arcs.iter().map(|id| arc(*id, 3)));
    open(layers, &[shown, &far, &near, &puff, &plate])
}

#[test]
fn excluded_layers_take_all_that_is_theirs_with_them() {
    let folder = tempdir().unwrap();
    let shown = shade(200);
    let archive = stage(&shown, &[33]);
    let excluded = [" Backdrop", ""];
    let (exported, manifest) = run_without(&excluded, &archive, folder.path(), &["Screen-Home"]);
    assert_eq!((exported.screens, exported.components), (1, 0));
    let root = home(folder.path(), &manifest);
    assert_eq!(names(&root), ["Panel", "Art"]);
    assert_eq!(names(&root.children[0]), ["Label"], "at any depth");
    assert_pictures(folder.path(), &manifest, &[&shown]);
}

#[test]
fn an_excluded_layer_of_the_last_export_leaves_the_manifest() {
    let folder = tempdir().unwrap();
    let shown = shade(200);
    let archive = stage(&shown, &[]);
    let (exported, manifest) = run_without(&[], &archive, folder.path(), &[]);
    assert_eq!(components(&manifest), ["Backdrop", "Smoke"]);
    assert_eq!(exported.images, 5);

    let excluded = ["Backdrop", "Smoke"];
    let (exported, manifest) = run_without(&excluded, &archive, folder.path(), &[]);
    assert_eq!(components(&manifest), [""; 0]);
    assert_eq!(manifest.assets.len(), 1);
    assert!(manifest.assets[0].image.path.contains(&shown.hash));
    assert_eq!(exported.left_over.len(), 2 + 4, "trees and pictures");
}

/// A box with every paint there is: `picture`, a stroke, a shadow and a blur.
fn painted(id: u64, tags: Value, picture: &Picture, children: Value) -> Value {
    let black = json!({"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.5});
    let more = json!({
        "parent": 2, "children": children, "plugin_data": tags, "corners": radius(24.0), "clip": true,
        "fills": image_fill(picture, Value::Null, json!({})),
        "strokes": solid(), "stroke": {"weight": 4.0, "align": "inside"},
        "effects": [
            {"type": "dropShadow", "color": black, "offset": [0.0, 4.0], "radius": 8.0, "visible": true},
            {"type": "layerBlur", "color": black, "offset": [0.0, 0.0], "radius": 8.0, "visible": true},
        ],
    });
    layer(id, "frame", "Slot", [0.0, 0.0, 200.0, 200.0], more)
}

/// The box keeps what the runtime reads of it: the corners clip, and the stroke takes room.
fn assert_unpainted(node: &UiNode) {
    assert_eq!(node.radii, CornerRadii::from([24.0; 4]));
    assert!(node.clip_children);
    assert_eq!(node.stroke.as_ref().map(|it| it.weight), Some(4.0));
    assert!(node.fills.is_empty() && node.shadows.is_empty());
}

#[test]
fn a_layer_without_paint_brings_no_picture_of_its_own() {
    let folder = tempdir().unwrap();
    let [own, shown] = [10, 200].map(shade);
    let plate = picture(&plate_pixels(40, 12.0, 4));
    let bare = json!({"noPaint": "1"});
    let with = |mut layer: Value, more: Value| {
        common::merge(&mut layer, json!({"parent": 2, "plugin_data": bare}));
        common::merge(&mut layer, more);
        layer
    };
    let at = [0.0, 0.0, 124.0, 124.0];
    let slices_of = json!({"children": (40..49).collect::<Vec<_>>()});
    let style = json!({"font_family": "Baloo 2", "font_style": "Bold", "font_size": 34.0});
    let words = json!({"characters": "GO", "style": style, "fills": solid()});
    let mut layers = vec![
        screen(2, "Screen-Home", json!([3, 4, 5, 6, 7])),
        painted(3, bare.clone(), &own, json!([30])),
        art(30, 3, "Art", &shown),
        with(layer(4, "frame", "Plate", at, json!({})), slices_of),
        with(arc(5, 2), json!({})),
        with(
            layer(6, "rectangle", "Veil", at, json!({})),
            json!({"fills": solid()}),
        ),
        with(layer(7, "text", "Label", at, json!({})), words),
    ];
    layers.extend(slices(40, 4, &plate, 14.0, 96.0));
    let archive = open(layers, &[&own, &shown, &plate]);
    let (exported, manifest) = run_without(&[], &archive, folder.path(), &["Screen-Home"]);
    assert_pictures(folder.path(), &manifest, &[&shown]);
    assert_eq!(exported.notes.count("shadow or blur"), 0);

    let root = home(folder.path(), &manifest);
    let [slot, plate, arc, veil, label] = root.children.as_slice() else {
        panic!("every layer: {:?}", names(&root));
    };
    assert_unpainted(slot);
    assert_eq!(names(slot), ["Art"]);
    assert_eq!(slot.children[0].fills.len(), 1);
    assert!(plate.fills.is_empty() && plate.children.is_empty());
    let is_colour = |node: &UiNode| matches!(node.fills[..], [FillSpec::Solid { .. }]);
    assert!(is_colour(arc), "no drawing");
    assert!(is_colour(veil), "it spans a wider screen");
    assert!(label.text.is_some(), "the runtime shows its words");
}

#[test]
fn a_layer_of_the_game_brings_nothing_that_is_in_it() {
    let folder = tempdir().unwrap();
    let [own, inside] = [10, 20].map(shade);
    let layers = vec![
        screen(2, "Screen-Home", json!([3])),
        painted(3, json!({"rectOnly": "1"}), &own, json!([30, 31])),
        art(30, 3, "Art", &inside),
        instance(31, 3, 71),
        set(70, "Smoke", [71, 72]),
        component(71, "Size=S", json!({"parent": 70})),
        component(72, "Size=L", json!({"parent": 70})),
    ];
    let archive = open(layers, &[&own, &inside]);
    let (exported, manifest) = run_without(&[], &archive, folder.path(), &["Screen-Home"]);
    assert_eq!((exported.screens, exported.components), (1, 0));
    assert_pictures(folder.path(), &manifest, &[]);
    let slot = &home(folder.path(), &manifest).children[0];
    assert_unpainted(slot);
    assert!(slot.children.is_empty());
}
