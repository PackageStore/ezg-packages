//! The paint of strokes.

mod common;

use common::{layer, open, solid};
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{
    FillSpec, GradientStop, StrokeAlign, StrokePaint, StrokeSpec, UiNode, UiTreeKind,
};
use serde_json::{Value, json};

/// A rectangle with these keys, and what the export says it lost.
fn converted(more: Value) -> (UiNode, String) {
    let inside = json!({"children": [3]});
    let card = layer(2, "component", "Card", [0.0, 0.0, 200.0, 200.0], inside);
    let mut rim = layer(3, "rectangle", "Rim", [10.0, 20.0, 60.0, 40.0], more);
    rim["parent"] = json!(2);
    let archive = open(vec![card, rim], &[]);
    let mut converter = Converter::new(&archive, Assets::new(String::new()));
    let tree = converter.tree(2, UiTreeKind::Component).unwrap().unwrap();
    (tree.root.children[0].clone(), converter.notes.to_string())
}

/// A paint that shows half of its stops.
fn gradient(kind: &str) -> Value {
    json!({
        "type": "gradient", "kind": kind, "from": [0.5, 0.0], "to": [0.5, 1.0], "width": [0.0, 0.0], "opacity": 0.5,
        "stops": [
            {"position": 0.0, "color": {"r": 1.0, "g": 0.5, "b": 0.0, "a": 1.0}},
            {"position": 0.65, "color": {"r": 1.0, "g": 0.5, "b": 0.0, "a": 0.5}},
        ],
    })
}

#[test]
fn a_stroke_and_a_fill_take_the_same_gradient() {
    let stop = |position, alpha| GradientStop {
        position,
        srgb: [1.0, 0.5, 0.0, alpha],
    };
    let (from, to) = ([0.5, 0.0], [0.5, 1.0]);
    let stops = vec![stop(0.0, 0.5), stop(0.65, 0.25)];
    for (name, align) in [
        ("inside", StrokeAlign::Inside),
        ("center", StrokeAlign::Center),
        ("outside", StrokeAlign::Outside),
    ] {
        let paints = json!([gradient("linear")]);
        let (rim, notes) = converted(json!({
            "fills": paints, "strokes": paints, "stroke": {"weight": 3.5, "align": name},
        }));
        let fill = FillSpec::LinearGradient {
            from,
            to,
            stops: stops.clone(),
        };
        let stroke = StrokeSpec {
            weight: 3.5,
            align,
            paint: StrokePaint::LinearGradient {
                from,
                to,
                stops: stops.clone(),
            },
        };
        assert_eq!((rim.fills, rim.stroke), (vec![fill], Some(stroke)));
        assert_eq!(notes, "", "nothing is lost");
    }
}

#[test]
fn a_stroke_says_what_of_its_paint_is_lost() {
    for (strokes, is_drawn, lost) in [
        (
            json!([gradient("radial")]),
            false,
            "gradient that is not linear",
        ),
        (
            json!([solid()[0], gradient("linear")]),
            true,
            "several paints",
        ),
    ] {
        let stroke = json!({"weight": 4.0, "align": "inside"});
        let (rim, notes) = converted(json!({"strokes": strokes, "stroke": stroke}));
        assert_eq!(rim.stroke.is_some(), is_drawn, "{lost}");
        assert!(notes.contains(lost), "{notes}");
    }
}
