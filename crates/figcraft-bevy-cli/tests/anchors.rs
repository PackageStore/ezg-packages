//! Edges of the screen that its layers hold on to.

mod common;

use common::{layer, open};
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::SafeAreaAnchor::{self, Bottom, Center, Stretch, Top};
use figcraft_bevy_schema::{UiTree, UiTreeKind};
use serde_json::{Value, json};

const SCREEN: u64 = 2;

/// A layer of the screen at `[x, y, width, height]`. The design file says nothing of a `null`.
fn at(name: &str, rect: [f64; 4], constraints: Value) -> Value {
    let more = json!({"parent": SCREEN, "constraints": constraints});
    layer(0, "frame", name, rect, more)
}

fn free(name: &str, rect: [f64; 4]) -> Value {
    at(name, rect, Value::Null)
}

/// A screen of `1080 × 2400` with these layers, and what its export says of them.
fn convert(mut layers: Vec<Value>) -> (UiTree, String) {
    for (id, layer) in (SCREEN + 1..).zip(&mut layers) {
        layer["id"] = json!(id);
    }
    let ids: Vec<_> = layers.iter().map(|layer| layer["id"].clone()).collect();
    let rect = [500.0, 90.0, 1080.0, 2400.0];
    layers.push(layer(
        SCREEN,
        "frame",
        "Screen",
        rect,
        json!({"children": ids}),
    ));
    let archive = open(layers, &[]);
    let mut converter = Converter::new(&archive, Assets::new("../img/".into()));
    let tree = converter.tree(SCREEN, UiTreeKind::Screen).unwrap().unwrap();
    (tree, converter.notes.to_string())
}

#[track_caller]
fn assert_anchors(layers: Vec<(Value, SafeAreaAnchor)>) {
    let (layers, wanted): (Vec<_>, Vec<_>) = layers.into_iter().unzip();
    let (tree, _) = convert(layers);
    let anchor = |it: SafeAreaAnchor, name: &str| format!("{name}: {it:?}");
    let layers = tree.root.children.iter();
    let found = layers.clone();
    let found = found.map(|it| anchor(it.layout.pin().unwrap().safe_area_anchor, &it.name));
    let wanted = layers
        .zip(wanted)
        .map(|(it, wanted)| anchor(wanted, &it.name));
    assert_eq!(found.collect::<Vec<_>>(), wanted.collect::<Vec<_>>());
}

#[test]
fn a_layer_on_a_screen_holds_on_to_the_edge_it_stands_at() {
    let middle = json!({"horizontal": "center", "vertical": "center"});
    let layers = || {
        vec![
            (free("Backdrop", [0.0, 0.0, 1080.0, 2400.0]), Stretch),
            (free("Top", [0.0, 0.0, 1080.0, 200.0]), Top),
            (free("Bottom", [0.0, 2200.0, 1080.0, 200.0]), Bottom),
            (
                at("Middle", [0.0, 1900.0, 1080.0, 200.0], middle.clone()),
                Center,
            ),
        ]
    };
    assert_anchors(layers());
    let (tree, notes) = convert(layers().into_iter().map(|(layer, _)| layer).collect());
    assert_eq!(tree.design_size, [1080.0, 2400.0]);
    let root = tree.root.layout.rect();
    assert_eq!([root.x, root.y], [0.0, 0.0], "the place on the page");
    assert!(
        notes.contains("constraint top") && notes.contains("2 layers, first Backdrop in Screen"),
        "{notes}"
    );
}

#[test]
fn a_layer_goes_with_the_half_it_starts_in() {
    let foot = json!({"horizontal": "left", "vertical": "bottom"});
    assert_anchors(vec![
        (free("Title", [40.0, 620.0, 500.0, 56.0]), Top),
        (free("Cards", [30.0, 704.0, 1020.0, 1208.0]), Top),
        (free("Middle", [30.0, 1200.0, 200.0, 900.0]), Top),
        (free("Panel", [190.0, 1212.0, 700.0, 766.0]), Bottom),
        (free("Button", [20.0, 1794.0, 156.0, 180.0]), Bottom),
        (free("Sheet", [0.0, 1072.0, 1080.0, 1328.0]), Bottom),
        (at("Held", [0.0, 300.0, 1080.0, 100.0], foot), Bottom),
    ]);
}

#[test]
fn a_list_stays_whole() {
    let foot = json!({"horizontal": "left", "vertical": "bottom"});
    assert_anchors(vec![
        (free("Third", [30.0, 1650.0, 1020.0, 456.0]), Top),
        (free("First", [30.0, 690.0, 1020.0, 456.0]), Top),
        (free("Second", [30.0, 1170.0, 1020.0, 456.0]), Top),
        (free("Other column", [40.0, 1650.0, 1020.0, 456.0]), Bottom),
        (free("Higher", [30.0, 1650.0, 1020.0, 500.0]), Bottom),
    ]);
    assert_anchors(vec![
        (free("Letterbox", [0.0, 0.0, 1080.0, 100.0]), Top),
        (free("Far below", [0.0, 2200.0, 1080.0, 100.0]), Bottom),
        (at("Held", [30.0, 1100.0, 300.0, 200.0], foot), Bottom),
        (free("Below it", [30.0, 1320.0, 300.0, 200.0]), Bottom),
    ]);
    assert_anchors(vec![
        (free("Low", [30.0, 1300.0, 300.0, 200.0]), Bottom),
        (free("Lower", [30.0, 1520.0, 300.0, 200.0]), Bottom),
    ]);
}
