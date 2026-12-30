use figcraft_bevy_cli::ui_checks::{ButtonOptions, Check, Options, Report};
use serde_json::{Value, json};

use crate::nested::{copy, frame, node, report, words_at};

fn options(buttons: ButtonOptions) -> Options {
    Options {
        checks: vec![Check::ButtonParts],
        buttons,
        ..Options::default()
    }
}

/// A set of these variants, by name and content.
fn set(name: &str, variants: Vec<(&str, Value)>) -> Vec<Value> {
    let variants = variants.into_iter().enumerate();
    let variants = variants.map(|(index, (name, part))| {
        let place = [500.0 * index as f64, 0.0, 400.0, 200.0];
        node("component", name, place, json!({}), vec![part])
    });
    let place = [0.0, 0.0, 2000.0, 200.0];
    let inside = variants.collect();
    vec![node("componentSet", name, place, json!({}), inside)]
}

fn button(variants: Vec<(&str, Value)>) -> Report {
    report(set("Btn-Buy", variants), &options(ButtonOptions::default()))
}

fn price(dx: f64, dy: f64) -> Value {
    says("250", dx, dy)
}

fn says(words: &str, dx: f64, dy: f64) -> Value {
    words_at([100.0 + dx, 50.0 + dy, 100.0, 40.0], words, 40.0, json!({}))
}

fn assert_moved(report: &Report, by: &str) {
    let said: Vec<_> = report.faults.iter().map(|fault| &fault.says).collect();
    assert_eq!(said.len(), 1, "{said:?}");
    assert!(said[0].contains(by), "{said:?}");
}

#[test]
fn a_part_that_moves_more_than_the_tolerance_is_found() {
    let near = button(vec![
        ("State=Ready", price(0.0, 0.0)),
        ("State=Short", price(2.0, -2.0)),
    ]);
    assert_eq!(near.seen, 1);
    assert!(near.passes(), "{near}");
    let far = button(vec![
        ("State=Ready", price(0.0, 0.0)),
        ("State=Short", price(3.0, 0.0)),
    ]);
    let says = "Label of Btn-Buy stands +3.0, +0.0 px from its place in State=Ready";
    assert_moved(&far, says);
    assert_eq!(far.faults[0].path, "Btn-Buy / State=Short / Label");
}

#[test]
fn a_group_that_moves_is_one_fault() {
    let pill = |dy: f64| {
        let place = [90.0, 40.0 + dy, 200.0, 60.0];
        node("frame", "Pill", place, json!({}), vec![price(0.0, 0.0)])
    };
    let report = button(vec![("State=Ready", pill(0.0)), ("State=Short", pill(9.0))]);
    assert_eq!(report.seen, 2);
    assert_moved(&report, "Pill of Btn-Buy stands +0.0, +9.0 px");
}

#[test]
fn a_pressed_button_stands_lower() {
    let to = |state: &'static str, dy: f64| {
        button(vec![
            ("State=Ready", price(0.0, 0.0)),
            (state, price(0.0, dy)),
        ])
    };
    assert!(to("State=Pressed", 6.0).passes());
    assert!(to("State=Pressed", 0.0).passes(), "it may stay where it is");
    assert_moved(&to("State=Pressed", 12.0), "+6.0 px");
    assert_moved(&to("State=Short", 6.0), "+6.0 px");

    let first = button(vec![
        ("State=Pressed", price(0.0, 6.0)),
        ("State=Ready", price(0.0, 0.0)),
    ]);
    assert!(first.passes(), "{first}");

    let body = |dy: f64| frame("Body", json!({}), vec![price(0.0, dy)]);
    let inside = button(vec![
        ("State=Ready", body(0.0)),
        ("State=Pressed", body(6.0)),
    ]);
    assert_moved(&inside, "Label of Btn-Buy stands +0.0, +6.0 px");
}

#[test]
fn the_dip_and_its_state_are_options() {
    let down = |name: &str, dip: f64| {
        let variants = vec![
            ("State=Ready", price(0.0, 0.0)),
            ("State=Down", price(0.0, 10.0)),
        ];
        let buttons = ButtonOptions {
            pressed_state: name.into(),
            pressed_dip: dip,
            ..ButtonOptions::default()
        };
        report(set("Btn-Buy", variants), &options(buttons)).passes()
    };
    assert!(down("Down", 10.0));
    assert!(!down("Down", 6.0));
    assert!(!down("Pressed", 10.0));
}

#[test]
fn other_words_keep_their_line_only() {
    let to = |dy: f64| {
        button(vec![
            ("State=Ready", price(0.0, 0.0)),
            ("State=Full", says("FULL", -40.0, dy)),
        ])
    };
    assert!(to(0.0).passes());
    assert_moved(&to(3.0), "+0.0, +3.0 px");
}

#[test]
fn the_knob_of_a_toggle_moves_when_it_is_allowed_to() {
    let knob = |x: f64| node("rectangle", "Knob", [x, 0.0, 56.0, 56.0], json!({}), vec![]);
    let of = |name: &str| {
        let variants = vec![("State=Off", knob(0.0)), ("State=On", knob(88.0))];
        let buttons = ButtonOptions {
            allowed_moves: vec![("Btn-Toggle".into(), "Knob".into())],
            ..ButtonOptions::default()
        };
        report(set(name, variants), &options(buttons))
    };
    let toggle = of("Btn-Toggle");
    assert_eq!((toggle.seen, toggle.faults.len()), (0, 0));
    assert_moved(&of("Btn-Buy"), "Knob of Btn-Buy");
}

#[test]
fn a_state_may_swap_or_resize_a_picture() {
    let icon = |main: &str, width: f64, inside: f64| {
        let part = node(
            "rectangle",
            "Shine",
            [inside, 0.0, 9.0, 9.0],
            json!({}),
            vec![],
        );
        copy(main, [40.0, 40.0, width, 60.0], vec![part])
    };
    let of = |second: Value, prefixes: &[&str]| {
        let variants = vec![
            ("State=Ready", icon("Icon-Coin", 60.0, 0.0)),
            ("State=Locked", second),
        ];
        let buttons = ButtonOptions {
            picture_prefixes: prefixes.iter().map(|it| it.to_string()).collect(),
            ..ButtonOptions::default()
        };
        report(set("Btn-Buy", variants), &options(buttons))
    };
    let swapped = || icon("Icon-Lock", 90.0, 20.0);
    let as_picture = of(swapped(), &["Icon-"]);
    assert_eq!(as_picture.seen, 1, "nothing in a picture is looked at");
    assert!(as_picture.passes(), "{as_picture}");
    assert_eq!(of(icon("Icon-Coin", 90.0, 0.0), &["Icon-"]).faults.len(), 0);
    assert!(
        !of(swapped(), &[]).passes(),
        "no layer is a picture unless asked"
    );

    let mut moved = icon("Icon-Coin", 60.0, 0.0);
    moved["transform"][4] = json!(50.0);
    assert_moved(
        &of(moved, &["Icon-"]),
        "Copy of Btn-Buy stands +10.0, +0.0 px",
    );
}

#[test]
fn only_variants_that_differ_in_their_state_are_held_together() {
    let report = button(vec![
        ("State=Ready, Size=Tall", price(0.0, 0.0)),
        ("State=Ready, Size=Wide", price(60.0, 0.0)),
        ("State=Short, Size=Wide", price(60.0, 0.0)),
    ]);
    assert_eq!(report.seen, 1);
    assert!(report.passes(), "{report}");
}

#[test]
fn only_sets_of_the_prefix_are_buttons() {
    let of = |name: &str| {
        let variants = vec![
            ("State=Ready", price(0.0, 0.0)),
            ("State=Short", price(9.0, 0.0)),
        ];
        let buttons = ButtonOptions {
            button_prefixes: vec!["Btn-".into(), "Hud-Mill".into()],
            ..ButtonOptions::default()
        };
        report(set(name, variants), &options(buttons)).seen
    };
    assert_eq!(
        (of("Btn-Buy"), of("Hud-MillButton"), of("Chip-Gem")),
        (1, 1, 0)
    );
}
