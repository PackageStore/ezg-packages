//! Arcs, rings and ovals of a design.

mod common;

use std::f64::consts::{FRAC_PI_2, PI, TAU};

use common::{layer, merge, open, solid};
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{ArcSpec, FillSpec, UiNode, UiNodeKind, UiTreeKind};
use serde_json::{Value, json};

const BLUE: [f32; 4] = [0.2, 0.4, 0.6, 1.0];

/// The node of an ellipse of this size, and the sizes of the pictures it needs.
fn converted([width, height]: [f64; 2], more: Value) -> (UiNode, Vec<[u32; 2]>) {
    let inside = json!({"children": [3]});
    let card = layer(2, "component", "Card", [0.0, 0.0, 200.0, 200.0], inside);
    let mut ellipse = layer(3, "ellipse", "Arc", [10.0, 20.0, width, height], more);
    ellipse["parent"] = json!(2);
    let archive = open(vec![card, ellipse], &[]);
    let mut converter = Converter::new(&archive, Assets::new(String::new()));
    let tree = converter.tree(2, UiTreeKind::Component).unwrap().unwrap();
    let pictures = converter.assets.entries().map(|it| it.image.pixel_size);
    (tree.root.children[0].clone(), pictures.collect())
}

fn arc(start: f64, sweep: f64, inner: f64) -> Value {
    json!({"fills": solid(), "start": start, "sweep": sweep, "inner": inner})
}

#[test]
fn a_plain_arc_is_no_picture() {
    let spec = |start: f64, sweep: f64, inner_radius: f32| ArcSpec {
        start: start as f32,
        sweep: sweep as f32,
        inner_radius,
    };
    for (of, given, wanted) in [
        (
            "a part of a ring",
            arc(-FRAC_PI_2, 4.0, 0.84),
            spec(-FRAC_PI_2, 4.0, 0.84),
        ),
        (
            "a slice",
            arc(-FRAC_PI_2, 4.0, 0.0),
            spec(-FRAC_PI_2, 4.0, 0.0),
        ),
        ("a whole ring", arc(0.0, TAU, 0.5), spec(0.0, TAU, 0.5)),
        (
            "one that goes back",
            arc(0.0, -FRAC_PI_2, 0.5),
            spec(-FRAC_PI_2, FRAC_PI_2, 0.5),
        ),
        (
            "more than a turn",
            arc(0.0, 3.0 * PI, 0.5),
            spec(0.0, TAU, 0.5),
        ),
        ("nothing yet", arc(0.0, 0.0, 0.5), spec(0.0, 0.0, 0.5)),
    ] {
        let (node, pictures) = converted([80.0, 60.0], given);
        let fill = FillSpec::Arc {
            arc: wanted,
            srgb: BLUE,
            linear_veil_ink: false,
        };
        assert_eq!(node.fills, [fill], "{of}");
        assert_eq!(
            (node.node_kind, pictures.len()),
            (UiNodeKind::Shape, 0),
            "{of}"
        );
    }
}

#[test]
fn an_arc_of_faded_ink_is_a_veil() {
    let mut veil = arc(0.0, 2.0, 0.0);
    veil["opacity"] = json!(0.7);
    let (node, _) = converted([80.0, 60.0], veil);
    assert_eq!(node.opacity, 0.7);
    let [
        FillSpec::Arc {
            srgb,
            linear_veil_ink,
            ..
        },
    ] = node.fills[..]
    else {
        panic!("{:?}", node.fills);
    };
    assert_eq!((srgb[3], linear_veil_ink), (1.0, true));
}

#[test]
fn an_arc_of_more_than_one_colour_stays_a_picture() {
    let gradient = json!({
        "type": "gradient", "kind": "linear", "from": [0.0, 0.0], "to": [1.0, 0.0], "width": [0.0, 1.0],
        "opacity": 1.0, "visible": true,
        "stops": [
            {"position": 0.0, "color": {"r": 1.0, "g": 0.0, "b": 0.0, "a": 1.0}},
            {"position": 1.0, "color": {"r": 0.0, "g": 0.0, "b": 1.0, "a": 1.0}},
        ],
    });
    let stroke = json!({"strokes": solid(), "stroke": {"weight": 4.0, "align": "inside"}});
    let two = json!({"fills": [solid()[0], solid()[0]]});
    for (of, more) in [
        ("a gradient", json!({"fills": [gradient]})),
        ("a stroke", stroke),
        ("two fills", two),
    ] {
        let mut given = arc(0.0, 4.0, 0.5);
        merge(&mut given, more);
        let (node, pictures) = converted([80.0, 60.0], given);
        let is_picture = matches!(node.fills[..], [FillSpec::Image { .. }]);
        assert!(is_picture && pictures.len() == 1, "{of}: {:?}", node.fills);
    }
}

#[test]
fn an_oval_is_a_white_picture_with_a_tint_and_a_circle_none() {
    let fills = json!({"fills": solid()});
    let (oval, pictures) = converted([40.0, 20.0], fills.clone());
    let FillSpec::Image { tint_srgb, .. } = oval.fills[0] else {
        panic!("{:?} is no picture", oval.fills);
    };
    assert_eq!((tint_srgb, pictures), (Some(BLUE), vec![[80, 40]]));

    let (circle, pictures) = converted([9.0, 9.0], fills);
    assert!(matches!(circle.fills[0], FillSpec::Solid { .. }));
    assert!(pictures.is_empty(), "a round box is a circle");
}
