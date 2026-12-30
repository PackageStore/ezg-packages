//! What is a picture, and what is still checked on it.

use serde_json::{Value, json};

use super::common::{
    PAGE, Picture, image_fill, layer, picture, plate_pixels, radius, slices, solid,
};
use super::{Options, nested, rounded, screen};

/// The box in the box as an instance of a component as wrong as it, alone or in a set.
fn instance_in_a_box(name: &str, component: &str, set: Option<&str>) -> Vec<Value> {
    let kind = json!({"type": "instance", "component": 11});
    let mut layers = nested(json!({"mirror": true, "source": 11, "kind": kind}));
    becomes(&mut layers[1], "instance", name);
    let place = [0.0, 0.0, 144.0, 144.0];
    let parent = if set.is_some() { 10 } else { PAGE };
    let main = json!({"parent": parent, "fills": solid(), "corners": radius(24.0)});
    layers.push(layer(11, "component", component, place, main));
    layers.extend(set.map(|set| {
        let more = json!({"parent": PAGE, "children": [11]});
        layer(10, "componentSet", set, place, more)
    }));
    layers
}

fn becomes(layer: &mut Value, kind: &str, name: &str) {
    layer["type"] = json!(kind);
    layer["name"] = json!(name);
}

#[test]
fn a_picture_prefix_skips_the_layer_itself() {
    let mut plain = nested(rounded(24.0));
    becomes(&mut plain[1], "rectangle", "Icon");
    let gem = |set| instance_in_a_box("Icon", "Kind=Gem", Some(set));
    let cases = [
        ("its name", plain, "Icon"),
        (
            "its component",
            instance_in_a_box("Gem", "Icon-Gem", None),
            "Icon-",
        ),
        ("the set of its component", gem("Icon-Item"), "Icon-"),
        ("its name, whatever its component", gem("Item"), "Icon"),
    ];
    for (by, layers, prefix) in cases {
        let found = |picture_prefixes| {
            let options = Options {
                picture_prefixes,
                ..Options::default()
            };
            let report = screen(layers.clone(), &[], &options);
            (report.pairs, report.violations.len())
        };
        assert_eq!(found(vec![]), (1, 1), "{by}");
        assert_eq!(found(vec![prefix.into()]), (0, 0), "{by}");
    }
}

#[test]
fn a_picture_in_a_box_is_not_checked() {
    let art = picture(&plate_pixels(144, 24.0, 0));
    let icon = json!({"fills": image_fill(&art, Value::Null, json!({}))});
    let report = screen(nested(icon), &[&art], &Options::default());
    assert_eq!((report.pairs, report.violations.len()), (0, 0));
}

#[test]
fn a_plate_in_a_box_is_checked() {
    let art = picture(&plate_pixels(48, 16.0, 4));
    let children: Vec<u64> = (10..19).collect();
    for (corner, wrong) in [(24.0, 0), (40.0, 1)] {
        let mut layers = nested(json!({"children": children}));
        layers[0]["corners"] = radius(corner);
        becomes(&mut layers[1], "frame", "Plate");
        layers.extend(slices(10, 4, &art, 20.0, 104.0));
        let report = screen(layers, &[&art], &Options::default());
        assert_eq!((report.pairs, report.violations.len()), (1, wrong));
    }
}

#[test]
fn a_picture_has_the_corners_of_its_alpha_or_of_its_layer() {
    let transparent = picture(&plate_pixels(160, 24.0, 4));
    let opaque = picture(&image::RgbaImage::from_pixel(
        8,
        8,
        image::Rgba([9, 9, 9, 255]),
    ));
    let outer = |art: &Picture, corner: f64| {
        let more =
            json!({"fills": image_fill(art, Value::Null, json!({})), "corners": radius(corner)});
        layer(3, "rectangle", "Outer", [20.0, 20.0, 160.0, 160.0], more)
    };
    for (art, corner) in [(&transparent, 0.0), (&opaque, 24.0)] {
        let inner = layer(
            4,
            "rectangle",
            "Inner",
            [28.0, 28.0, 144.0, 144.0],
            rounded(16.0),
        );
        let report = screen(vec![outer(art, corner), inner], &[art], &Options::default());
        assert_eq!((report.pairs, report.violations.len()), (1, 0));
    }
}
