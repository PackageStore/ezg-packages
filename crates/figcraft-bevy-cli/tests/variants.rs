//! Instances of the variants of a set as hosts.

mod common;

use std::collections::HashMap;

use common::{layer, open};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{UiNode, UiNodeKind, UiTreeKind};
use serde_json::{Value, json};

const SCREEN: u64 = 2;
const LAMP: u64 = 10;
const LAMP_ON: u64 = 11;
const LAMP_OFF: u64 = 12;
const CARD: u64 = 20;
const READY: u64 = 21;
const LOCKED: u64 = 22;
const LAMP_IN_READY: u64 = 23;
const LAMP_IN_LOCKED: u64 = 24;
const SHOWN: u64 = 30;

fn component(id: u64, set: u64, name: &str, children: &[u64]) -> Value {
    let more = json!({"parent": set, "children": children, "plugin_data": {"bind": "master"}});
    layer(
        id,
        "component",
        name,
        [900.0, 700.0, 100.0 + id as f64, 60.0],
        more,
    )
}

fn instance(id: u64, parent: u64, component: u64, name: &str) -> Value {
    let kind = json!({"type": "instance", "component": component});
    json!({
        "id": id, "parent": parent, "mirror": true, "source": component, "kind": kind, "name": name, "children": [],
        "transform": [1.0, 0.0, 0.0, 1.0, 40.0, 80.0],
    })
}

/// `Card` has two variants with a `Lamp` in each, and the screen shows the second one.
fn card(shown: Value) -> FigCraftArchive {
    let set = |id, name, children: [u64; 2]| {
        let more = json!({"children": children});
        layer(id, "componentSet", name, [0.0, 0.0, 400.0, 400.0], more)
    };
    let mut on_screen = instance(SHOWN, SCREEN, LOCKED, "Card-Hero");
    on_screen["children"] = json!([SHOWN + 1]);
    common::merge(&mut on_screen, shown);
    let screen = json!({"children": [SHOWN]});
    let mut lamp = instance(SHOWN + 1, SHOWN, LAMP_OFF, "Lamp");
    lamp["source"] = json!(LAMP_IN_LOCKED);
    let layers = vec![
        layer(
            SCREEN,
            "frame",
            "Screen",
            [0.0, 0.0, 1080.0, 2400.0],
            screen,
        ),
        set(LAMP, "Lamp", [LAMP_ON, LAMP_OFF]),
        component(LAMP_ON, LAMP, "Lit=On", &[]),
        component(LAMP_OFF, LAMP, "Lit=Off", &[]),
        set(CARD, "Card", [READY, LOCKED]),
        component(READY, CARD, "State=Ready", &[LAMP_IN_READY]),
        component(LOCKED, CARD, "State=Locked", &[LAMP_IN_LOCKED]),
        instance(LAMP_IN_READY, READY, LAMP_ON, "Lamp"),
        instance(LAMP_IN_LOCKED, LOCKED, LAMP_OFF, "Lamp"),
        on_screen,
        lamp,
    ];
    open(layers, &[])
}

fn screen_child(archive: &FigCraftArchive) -> UiNode {
    let mut converter = Converter::new(archive, Assets::new(String::new()));
    let tree = converter.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    tree.root.children.into_iter().next().unwrap()
}

fn looks(host: &UiNode) -> Vec<(&str, bool)> {
    let variants = host.children.iter();
    variants.map(|it| (it.name.as_str(), it.visible)).collect()
}

#[test]
fn an_instance_of_a_variant_holds_the_whole_set_and_shows_its_own() {
    let host = screen_child(&card(json!({"plugin_data": {"bind": "hero"}})));
    assert_eq!(host.node_kind, UiNodeKind::ComponentVariantHost);
    assert_eq!((host.id.as_str(), host.name.as_str()), ("30", "Card-Hero"));
    assert_eq!(
        looks(&host),
        [("State=Locked", true), ("State=Ready", false)]
    );

    let rect = host.layout.rect();
    assert_eq!([rect.x, rect.y, rect.width], [40.0, 80.0, 122.0]);
    for variant in &host.children {
        let rect = variant.layout.rect();
        assert_eq!([rect.x, rect.y], [0.0, 0.0], "a variant stands in its host");
        assert!(variant.bind.is_none(), "the host alone is bound");
    }
    assert_eq!(host.bind.unwrap().bind_id.as_deref(), Some("hero"));
}

#[test]
fn a_host_points_to_the_file_of_its_set() {
    let archive = card(json!({}));
    let mut converter = Converter::new(&archive, Assets::new(String::new()));
    converter.set_files = HashMap::from([(CARD, "card.ui.json".into())]);
    let tree = converter.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    let host = &tree.root.children[0];
    assert_eq!(host.component_set_path.as_deref(), Some("card.ui.json"));
    assert_eq!(
        looks(host),
        [("State=Locked", true)],
        "the others are there"
    );

    let lamp = &host.children[0].children[0];
    assert_eq!(lamp.component_set_path, None, "its set has no file");
    assert_eq!(looks(lamp), [("Lit=Off", true), ("Lit=On", false)]);
}

#[test]
fn a_host_says_which_sides_its_instance_resized() {
    let resized = |shown| screen_child(&card(shown)).resized;
    assert_eq!(resized(json!({})), [false, false], "as in the set");
    assert_eq!(resized(json!({"width": 300.0})), [true, false]);
    assert_eq!(
        resized(json!({"width": 300.0, "height": 90.0})),
        [true, true]
    );
    let hugs = json!({"width": 300.0, "child_layout": {"sizing_h": "hug"}});
    assert_eq!(resized(hugs), [false, false], "its content is wider");
}

#[test]
fn a_hidden_variant_has_no_hosts_in_it() {
    let host = screen_child(&card(json!({})));
    let [shown, hidden] = host.children.as_slice() else {
        panic!("two variants");
    };
    let lamp = &shown.children[0];
    assert_eq!(lamp.node_kind, UiNodeKind::ComponentVariantHost);
    assert_eq!(looks(lamp), [("Lit=Off", true), ("Lit=On", false)]);
    let lamp = &hidden.children[0];
    assert_eq!(
        (lamp.node_kind, lamp.name.as_str()),
        (UiNodeKind::Instance, "Lamp")
    );
}

#[test]
fn a_hidden_instance_is_a_hidden_host() {
    let host = screen_child(&card(json!({"visible": false})));
    assert!(!host.visible);
    assert_eq!(
        looks(&host),
        [("State=Locked", true), ("State=Ready", false)]
    );
}

#[test]
fn an_instance_that_only_marks_a_place_is_no_host() {
    let node = screen_child(&card(json!({"plugin_data": {"rectOnly": "1"}})));
    assert_eq!(node.node_kind, UiNodeKind::Instance);
}

#[test]
fn a_set_has_a_tree_for_each_variant() {
    let archive = card(json!({}));
    let mut converter = Converter::new(&archive, Assets::new(String::new()));
    let tree = converter
        .tree(CARD, UiTreeKind::ComponentSet)
        .unwrap()
        .unwrap();
    assert_eq!(tree.root.node_kind, UiNodeKind::ComponentVariantHost);
    assert_eq!(tree.design_size, [121.0, 60.0], "as large as the first one");
    let states = tree.variants.iter().map(|it| it.props["State"].as_str());
    assert_eq!(states.collect::<Vec<_>>(), ["Ready", "Locked"]);
}
