//! What `align_v` places in the box of a text.

mod common;

use common::*;
use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{LeadingTrim, UiNode, UiTreeKind};
use serde_json::{Value, json};

const LABEL: u64 = 10;
const PLACE: [f64; 4] = [0.0, 0.0, 90.0, 40.0];

fn words(trim: Option<&str>) -> Value {
    let mut words = json!({
        "characters": "READY", "align_v": "middle", "auto_resize": "none",
        "style": {"font_family": "Baloo 2", "font_style": "Bold", "font_size": 34.0},
    });
    if let Some(trim) = trim {
        words["leading_trim"] = json!(trim);
    }
    words
}

/// The trim of a component of one label and `mirrors` of that label, and what the export notes.
fn trims(label: Value, mirrors: Vec<Value>) -> (Vec<LeadingTrim>, String) {
    let mirrors = mirrors.into_iter().zip(LABEL + 1..).map(|(more, id)| {
        let mut mirror = json!({"id": id, "mirror": true, "source": LABEL});
        merge(&mut mirror, more);
        mirror
    });
    let mut layers = vec![layer(LABEL, "text", "Label", PLACE, label)];
    layers.extend(mirrors);
    let ids: Vec<_> = layers.iter().map(|layer| layer["id"].clone()).collect();
    for layer in &mut layers {
        layer["parent"] = json!(2);
    }
    let card = json!({"children": ids});
    layers.push(layer(2, "component", "Card", [0.0, 0.0, 90.0, 40.0], card));
    let archive = open(layers, &[]);
    let mut converter = Converter::new(&archive, Assets::new("../img/".into()));
    let tree = converter.tree(2, UiTreeKind::Component).unwrap().unwrap();
    let trim = |node: &UiNode| node.text.as_ref().unwrap().leading_trim;
    let trims = tree.root.children.iter().map(trim).collect();
    (trims, converter.notes.to_string())
}

#[test]
fn a_trim_is_read_from_the_layer() {
    for (trim, wanted) in [
        (None, LeadingTrim::None),
        (Some("none"), LeadingTrim::None),
        (Some("capHeight"), LeadingTrim::CapHeight),
    ] {
        let (trims, notes) = trims(words(trim), Vec::new());
        assert_eq!(trims, [wanted], "{trim:?}");
        assert!(!notes.contains("trim"), "{notes}");
    }
}

#[test]
fn a_mirror_has_the_trim_of_its_own_words_or_else_of_its_source() {
    let own = |trim| {
        let mut kind = words(trim);
        kind["type"] = json!("text");
        json!({"kind": kind})
    };
    let mirrors = vec![json!({}), own(Some("capHeight")), own(None)];
    let (trims, _) = trims(words(Some("capHeight")), mirrors);
    let cap = LeadingTrim::CapHeight;
    assert_eq!(trims, [cap, cap, cap, LeadingTrim::None]);
}

#[test]
fn an_unknown_trim_is_noted_and_left_out() {
    let (trims, notes) = trims(words(Some("exHeight")), Vec::new());
    assert_eq!(trims, [LeadingTrim::None]);
    let wanted = "leading trim of an unknown kind: 1 layers, first Label in Card";
    assert!(notes.contains(wanted), "{notes}");
}
