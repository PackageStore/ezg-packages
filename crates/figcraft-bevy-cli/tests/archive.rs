mod common;

use common::{design, layer, open, radius, solid, zip_of};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::geometry::Bounds;
use figcraft_bevy_cli::raw::RawCorners;
use serde_json::json;

const MASTER: u64 = 10;
const LABEL: u64 = 11;
const INSTANCE: u64 = 20;
const INSTANCE_LABEL: u64 = 21;

/// A button, a component with an instance of it inside, and an instance of that: a mirror of a mirror.
fn button() -> Vec<serde_json::Value> {
    let label = json!({
        "parent": MASTER, "characters": "PLAY", "align_h": "center",
        "style": {"font_family": "Baloo 2", "font_size": 34.0, "line_height": {"unit": "percent", "value": 100.0}},
    });
    let master = json!({
        "children": [LABEL], "fills": solid(), "corners": radius(12.0), "opacity": 0.5,
        "plugin_data": {"bind": "button"},
    });
    vec![
        layer(
            MASTER,
            "component",
            "Btn",
            [500.0, 500.0, 200.0, 80.0],
            master,
        ),
        layer(LABEL, "text", "Label", [20.0, 10.0, 160.0, 60.0], label),
        json!({
            "id": INSTANCE, "mirror": true, "source": MASTER, "children": [INSTANCE_LABEL], "name": "Start",
            "transform": [1.0, 0.0, 0.0, 1.0, 40.0, 60.0], "opacity": 1.0, "overrides": ["name", "opacity"],
            "kind": {"type": "instance", "component": MASTER, "props": {"Label": "START"}},
        }),
        json!({
            "id": INSTANCE_LABEL, "mirror": true, "source": LABEL, "parent": INSTANCE,
            "kind": {"type": "text", "characters": "START"}, "overrides": ["characters"],
        }),
        json!({"id": 30, "mirror": true, "source": INSTANCE, "children": [31], "width": 300.0}),
        json!({"id": 31, "mirror": true, "source": INSTANCE_LABEL, "parent": 30}),
    ]
}

#[test]
fn a_mirror_keeps_its_overrides_and_takes_the_rest_from_its_source() {
    let instance = open(button(), &[]).document.resolve(INSTANCE).unwrap();
    assert_eq!(
        (instance.type_name(), instance.name()),
        ("instance", "Start")
    );
    assert_eq!(instance.opacity, Some(1.0));
    assert_eq!((instance.width, instance.height), (Some(200.0), Some(80.0)));
    assert_eq!(
        instance.corners,
        Some(RawCorners {
            radii: [12.0; 4],
            smoothing: 0.0
        })
    );
    assert_eq!(instance.fills.unwrap().len(), 1);
    assert_eq!(instance.plugin_data.unwrap()["bind"], "button");
    assert_eq!(instance.children, [INSTANCE_LABEL]);
}

#[test]
fn a_text_mirror_shows_its_own_words_in_the_style_of_its_source() {
    let label = open(button(), &[])
        .document
        .resolve(INSTANCE_LABEL)
        .unwrap();
    assert_eq!(
        (label.type_name(), label.characters.as_deref()),
        ("text", Some("START"))
    );
    assert_eq!(label.style.unwrap().font_size, 34.0);
    assert_eq!(label.align_h.as_deref(), Some("center"));
}

#[test]
fn a_mirror_of_a_mirror_resolves_to_the_end() {
    let document = open(button(), &[]).document;
    let nested = document.resolve(30).unwrap();
    assert_eq!((nested.type_name(), nested.name()), ("instance", "Start"));
    assert_eq!((nested.width, nested.height), (Some(300.0), Some(80.0)));
    assert_eq!(
        document.resolve(31).unwrap().characters.as_deref(),
        Some("START")
    );
}

#[test]
fn a_loop_of_sources_and_a_missing_source_are_errors() {
    let mirror = |id: u64, source: u64| json!({"id": id, "mirror": true, "source": source});
    let document = open(vec![mirror(2, 3), mirror(3, 2), mirror(4, 99)], &[]).document;
    assert!(
        document
            .resolve(2)
            .unwrap_err()
            .to_string()
            .contains("loop")
    );
    assert!(
        document
            .resolve(4)
            .unwrap_err()
            .to_string()
            .contains("source of layer 4")
    );
}

#[test]
fn a_tree_is_placed_on_the_page() {
    let turned = json!({"children": [3], "transform": [0.0, 1.0, -1.0, 0.0, 200.0, 100.0]});
    let layers = vec![
        layer(2, "frame", "Turned", [0.0, 0.0, 50.0, 40.0], turned),
        layer(
            3,
            "rectangle",
            "Child",
            [10.0, 5.0, 20.0, 10.0],
            json!({"parent": 2}),
        ),
    ];
    let document = open(layers, &[]).document;
    let child = Bounds {
        left: 185.0,
        top: 110.0,
        right: 195.0,
        bottom: 130.0,
    };
    assert_eq!(document.layer_tree(2).unwrap().children[0].bounds, child);
    assert_eq!(
        document.layer_tree(3).unwrap().bounds,
        child,
        "also when the tree starts below the page"
    );
}

#[test]
fn roots_open_sections() {
    let layers = vec![
        layer(2, "section", "Screens", [0.0; 4], json!({"children": [3]})),
        layer(3, "frame", "Screen-Home", [0.0; 4], json!({"parent": 2})),
        layer(4, "frame", "Loose", [0.0; 4], json!({})),
    ];
    let roots = open(layers, &[]).document.roots().unwrap();
    let found: Vec<_> = roots
        .iter()
        .map(|root| (root.name.as_str(), root.section.as_deref()))
        .collect();
    assert_eq!(found, [("Screen-Home", Some("Screens")), ("Loose", None)]);
}

#[test]
fn unknown_and_missing_keys_still_read() {
    let layers =
        vec![json!({"id": 2, "type": "hologram", "cornerRadius": 8.0, "future": {"a": [1]}})];
    let node = open(layers, &[]).document.resolve(2).unwrap();
    assert_eq!((node.type_name(), node.name()), ("hologram", ""));
    assert_eq!(node.corners.unwrap().radii, [8.0; 4]);
}

#[test]
fn files_that_are_no_design_are_refused() {
    let error = |bytes: Vec<u8>| {
        format!(
            "{:#}",
            FigCraftArchive::from_bytes(bytes)
                .err()
                .expect("must not open")
        )
    };
    assert!(error(b"not a zip".to_vec()).contains("not a ZIP archive"));
    assert!(error(zip_of(&json!({"format": "figcraft", "version": 2}), &[])).contains("version 2"));
    let archive = FigCraftArchive::from_bytes(design(Vec::new(), &[])).unwrap();
    assert!(
        archive
            .image_bytes("abc")
            .unwrap_err()
            .to_string()
            .contains("images/abc")
    );
}
