//! What a document needs and what some roots of a manifest reach.

use figcraft_bevy_schema::*;
use serde_json::json;

fn node(name: &str) -> UiNode {
    let layout = LayoutSpec::absolute(Rect::default(), Constraints::default());
    UiNode::new(name, name, UiNodeKind::Frame, layout)
}

fn host(set: &str) -> UiNode {
    UiNode {
        node_kind: UiNodeKind::ComponentVariantHost,
        component_set_path: Some(set.into()),
        ..node("Host")
    }
}

fn picture(path: &str) -> FillSpec {
    FillSpec::Image {
        asset_path: path.into(),
        image_hash: "0".into(),
        scale_mode: ImageScaleMode::Crop,
        crop_transform: None,
        tile_scale: 1.0,
        tint_srgb: None,
        filters: ImageFilterSpec::default(),
    }
}

fn plate(path: &str) -> FillSpec {
    FillSpec::NineSlice {
        asset_path: path.into(),
        slice: NineSliceSpec::axes(4.0, 4.0),
        tint_srgb: None,
        filters: ImageFilterSpec::default(),
    }
}

fn strings(paths: &[&str]) -> Vec<String> {
    paths.iter().map(|path| path.to_string()).collect()
}

/// `name` at `<name>.ui.json`, with the picture `<name>.png` and one that all have.
fn entry(name: &str, sets: &[&str]) -> DocumentEntry {
    let sets: Vec<_> = sets.iter().map(|set| format!("{set}.ui.json")).collect();
    DocumentEntry {
        id: name.into(),
        name: name.to_uppercase(),
        path: format!("{name}.ui.json"),
        content_hash: "0".into(),
        deps: DocumentDeps {
            trees: sets,
            images: vec![format!("{name}.png"), "shared.png".into()],
        },
    }
}

/// `home` has a `card` with a `gem`. `shop` has a `lamp` that holds itself and a `cord`, which holds
/// a `lamp`, and names a set that the export left out.
fn manifest() -> BridgeManifest {
    let mut manifest = BridgeManifest::new("small.figcraft");
    manifest.screens = vec![entry("home", &["card"]), entry("shop", &["lamp", "ghost"])];
    manifest.component_sets = vec![
        entry("card", &["gem"]),
        entry("cord", &["lamp"]),
        entry("gem", &[]),
        entry("lamp", &["cord", "lamp"]),
    ];
    manifest
}

fn selected(roots: &[&str]) -> (Vec<String>, Vec<String>) {
    let manifest = manifest();
    let selected = manifest.select_roots(roots).expect("the roots");
    let trees = selected.trees.iter().map(|entry| entry.path.clone());
    (trees.collect(), strings(&selected.images))
}

#[test]
fn a_document_has_the_file_of_its_name() {
    let names = [
        ("Btn-Surge", "btn-surge"),
        ("Badge / Größe_2", "badge-größe-2"),
        ("  Card (Élite)--XL ", "card-élite-xl"),
        (" / ", ""),
    ];
    for (name, slug) in names {
        assert_eq!(document_slug(name), slug);
        assert_eq!(document_file_name(name), format!("{slug}.ui.json"));
    }
}

#[test]
fn a_tree_needs_the_files_of_all_its_variants() {
    let variant = |name: &str, inside: UiNode, fills: Vec<FillSpec>| UiVariant {
        id: name.into(),
        name: name.into(),
        props: VariantProps::default(),
        root: UiNode {
            fills,
            children: vec![UiNode {
                children: vec![inside],
                ..node("Row")
            }],
            ..node(name)
        },
    };
    let tree = UiTree {
        id: "1".into(),
        name: "Btn".into(),
        kind: UiTreeKind::ComponentSet,
        design_size: DESIGN_FRAME,
        root: UiNode {
            fills: vec![picture("root.png")],
            ..host("btn.ui.json")
        },
        variants: vec![
            variant("Ready", host("lamp.ui.json"), vec![picture("coin.png")]),
            variant(
                "Locked",
                host("gem.ui.json"),
                vec![plate("bar.png"), picture("coin.png")],
            ),
            variant("Off", host("lamp.ui.json"), vec![]),
        ],
    };
    let deps = DocumentDeps::of_tree(&tree);
    assert_eq!(deps.trees, ["btn.ui.json", "gem.ui.json", "lamp.ui.json"]);
    assert_eq!(deps.images, ["bar.png", "coin.png", "root.png"]);
}

#[test]
fn a_root_reaches_the_sets_in_its_sets() {
    let trees = ["card.ui.json", "gem.ui.json", "home.ui.json"];
    let images = ["card.png", "gem.png", "home.png", "shared.png"];
    let home = (strings(&trees), strings(&images));
    assert_eq!(selected(&["HOME"]), home);
    assert_eq!(selected(&["home.ui.json", "GEM", "HOME"]), home);
    assert_eq!(selected(&[]), (vec![], vec![]));
}

#[test]
fn sets_that_hold_each_other_are_reached_once() {
    let trees = ["cord.ui.json", "lamp.ui.json", "shop.ui.json"];
    let images = ["cord.png", "lamp.png", "shared.png", "shop.png"];
    assert_eq!(selected(&["SHOP"]), (strings(&trees), strings(&images)));
    assert_eq!(selected(&["LAMP"]).0, trees[..2]);
}

#[test]
fn a_root_that_is_not_there_is_named() {
    let manifest = manifest();
    let error = manifest.select_roots(&["HOME", "HME"]).unwrap_err();
    assert!(error.contains("\"HME\""), "{error}");
}

#[test]
fn a_document_writes_only_the_deps_it_has() {
    let mut entry = entry("home", &["card"]);
    let json = serde_json::to_value(&entry).expect("json");
    let deps = json!({"trees": ["card.ui.json"], "images": ["home.png", "shared.png"]});
    assert_eq!(json["deps"], deps);

    entry.deps = DocumentDeps::default();
    let json = serde_json::to_value(&entry).expect("json");
    assert_eq!(json.get("deps"), None);
    let older: DocumentEntry = serde_json::from_value(json).expect("an entry without deps");
    assert_eq!(older, entry);
}
