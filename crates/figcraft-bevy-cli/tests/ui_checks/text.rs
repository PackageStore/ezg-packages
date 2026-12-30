use figcraft_bevy_cli::raw::{RawVariable, RawVariableCollection, RawVariableMode};
use figcraft_bevy_cli::ui_checks::{
    Check, Options, PlateOptions, Report, TextColor, TextContrast, check,
};
use serde_json::{Value, json};

use crate::common::{layer, open};
use crate::nested::{copy, frame, laid_out, node, paint, report, words};

const RED: [u8; 3] = [0xFF, 0x8A, 0x78];
const CREAM: [u8; 3] = [0xFF, 0xF6, 0xE0];
const DARK: [u8; 3] = [0x26, 0x36, 0x5F];
const GREY: [u8; 3] = [0xB1, 0xA3, 0x93];
const ALL: [f64; 4] = [0.0, 0.0, 400.0, 400.0];

fn sizes(roots: Vec<Value>, skip: &[&str]) -> Report {
    let options = Options {
        checks: vec![Check::FontSize],
        skip_root_prefixes: skip.iter().map(|it| it.to_string()).collect(),
        ..Options::default()
    };
    report(roots, &options)
}

fn screen(inside: Vec<Value>) -> Vec<Value> {
    vec![frame("Screen", json!({}), inside)]
}

#[test]
fn a_text_below_the_smallest_size_is_found() {
    let of = |size: f64| sizes(screen(vec![words("WAVE", size, json!({}))]), &[]);
    let sound = of(28.0);
    assert_eq!(sound.seen, 1);
    assert!(sound.passes(), "{sound}");
    let says = "\"WAVE\" is 27.5 px, the smallest is 28";
    assert_eq!(of(27.5).faults[0].says, says);
}

#[test]
fn a_small_part_of_a_large_text_is_found() {
    let runs = json!({"runs": [{"start": 4, "end": 9, "style": {"font_size": 20.0}}]});
    let report = sizes(screen(vec![words("BIG small", 40.0, runs)]), &[]);
    assert_eq!(report.seen, 1);
    assert!(report.faults[0].says.contains("is 20 px"), "{report}");
}

/// The way FigCraft saves an instance: words of its own are written whole, and have no `runs` when no part differs.
#[test]
fn other_words_on_an_instance_leave_the_runs_of_the_main_text_behind() {
    let texts = |kind: Value| {
        let mut own = json!({"id": 5, "mirror": true, "source": 3, "parent": 4});
        if !kind.is_null() {
            own["kind"] = kind;
        }
        let runs = json!([{"start": 0, "end": 3, "style": {"font_size": 20.0}}]);
        let style = json!({"font_size": 40.0});
        let main = json!({"parent": 2, "characters": "BIG", "style": style, "runs": runs});
        let instance = json!({
            "id": 4, "mirror": true, "source": 2, "name": "Copy", "children": [5],
            "kind": {"type": "instance", "component": 2},
        });
        let place = [0.0, 0.0, 100.0, 40.0];
        let layers = vec![
            layer(2, "component", "Tag", place, json!({"children": [3]})),
            layer(3, "text", "Label", place, main),
            instance,
            own,
        ];
        let options = Options {
            checks: vec![Check::FontSize],
            screen: Some("Copy".into()),
            ..Options::default()
        };
        check(&open(layers, &[]).document, &options).unwrap()[0]
            .faults
            .len()
    };
    assert_eq!(texts(Value::Null), 1, "the runs of the source show");
    let own = json!({"type": "text", "characters": "PLAIN", "style": {"font_size": 40.0}});
    assert_eq!(texts(own), 0);
}

#[test]
fn what_the_player_never_sees_may_be_small() {
    let small = |more: Value| words("off", 20.0, more);
    let hidden = vec![
        small(json!({"visible": false})),
        small(json!({"opacity": 0.0})),
    ];
    let mut outside = small(json!({}));
    outside["transform"][4] = json!(500.0);
    let clipped = frame("Window", json!({"clip": true}), vec![outside.clone()]);
    let sheet = frame("Sheet-Type", json!({}), vec![small(json!({}))]);
    let roots = vec![
        frame("Home", json!({}), hidden),
        frame("Shop", json!({}), vec![clipped]),
        frame("Gone", json!({"visible": false}), vec![small(json!({}))]),
        sheet,
    ];
    assert_eq!(sizes(roots, &["Sheet-"]).seen, 0);
    let open = frame("Window", json!({}), vec![outside]);
    assert_eq!(
        sizes(screen(vec![open]), &[]).seen,
        1,
        "nothing cuts it off"
    );
}

fn plates(contrast: Option<f32>) -> Options {
    let contrast = contrast.map(|min_ratio| TextContrast {
        color: TextColor::Rgb(RED),
        min_ratio,
    });
    Options {
        checks: vec![Check::TextOnPlate],
        plates: PlateOptions {
            contrasts: contrast.into_iter().collect(),
            dark_plates: vec!["Plate-Price".into(), "Plate-Dark".into()],
            forbidden: vec![("Art-Gem".into(), "Plate-Green".into())],
        },
        ..Options::default()
    }
}

/// A 9-slice, whose colour is in its pictures.
fn plate(main: &str) -> Value {
    let slice = node(
        "rectangle",
        "slice_0_0",
        ALL,
        json!({"fills": paint(GREY)}),
        vec![],
    );
    copy(main, ALL, vec![slice])
}

fn colored(name: &str, color: [u8; 3], more: Value) -> Value {
    let mut layer = node("rectangle", name, ALL, more, vec![]);
    let fills = layer["fills"].take();
    layer["fills"] = paint(color);
    if let Some(alpha) = fills.as_f64() {
        layer["fills"][0]["opacity"] = json!(alpha);
    }
    layer
}

/// The red text over these layers.
fn red_on(mut below: Vec<Value>) -> Report {
    below.push(words("250", 40.0, json!({"fills": paint(RED)})));
    report(screen(below), &plates(Some(4.4)))
}

fn assert_stands(report: &Report, on: &str) {
    assert_eq!((report.seen, report.faults.len()), (1, 1), "{report}");
    let says = &report.faults[0].says;
    assert!(says.contains(&format!("stands on {on}")), "{says}");
}

#[test]
fn a_text_of_the_colour_stands_on_a_dark_plate_only() {
    let grey = || plate("Plate-Grey");
    for dark in [
        plate("Plate-Price"),
        plate("Plate-Dark"),
        colored("Face", DARK, json!({})),
    ] {
        let report = red_on(vec![grey(), dark]);
        assert_eq!(report.seen, 1);
        assert!(report.passes(), "{report}");
    }
    let covered = red_on(vec![plate("Plate-Price"), grey()]);
    assert_stands(&covered, "Plate-Grey, which is no --dark-plate");
    assert_stands(
        &red_on(vec![colored("Face", GREY, json!({}))]),
        "Face with a contrast of 1.0",
    );
    assert_stands(&red_on(vec![]), "no plate");
}

#[test]
fn a_veil_is_no_ground() {
    let clear_colour =
        json!([{"type": "solid", "color": {"r": 0.1, "g": 0.1, "b": 0.3, "a": 0.5}}]);
    let stop = |a: f64| json!({"position": a, "color": {"r": 0.1, "g": 0.1, "b": 0.3, "a": a}});
    let fading = json!([{"type": "gradient", "kind": "linear", "stops": [stop(1.0), stop(0.0)]}]);
    let shade = |fills: Value| node("rectangle", "Shade", ALL, json!({"fills": fills}), vec![]);
    let group = json!({"opacity": 0.5});
    for veil in [
        colored("Shade", DARK, json!({"opacity": 0.5})),
        colored("Shade", DARK, json!({"fills": 0.5})),
        frame("Group", group, vec![colored("Shade", DARK, json!({}))]),
        shade(clear_colour),
        shade(fading),
    ] {
        let report = red_on(vec![colored("Face", GREY, json!({})), veil]);
        assert_stands(&report, "Face");
    }
}

#[test]
fn the_ground_is_what_lies_under_the_middle_of_the_text() {
    let mut aside = colored("Aside", DARK, json!({}));
    aside["transform"][4] = json!(60.0);
    let report = red_on(vec![colored("Face", GREY, json!({})), aside]);
    assert_stands(&report, "Face");
}

#[test]
fn the_ratio_decides_what_is_dark() {
    let on_dark = |ratio: f32| {
        let label = words("250", 40.0, json!({"fills": paint(RED)}));
        let below = colored("Face", DARK, json!({}));
        report(screen(vec![below, label]), &plates(Some(ratio))).passes()
    };
    assert!(on_dark(5.0));
    assert!(!on_dark(6.0));
}

#[test]
fn a_text_of_another_colour_may_stand_anywhere() {
    let label = words("OK", 40.0, json!({"fills": paint(CREAM)}));
    let report = report(screen(vec![plate("Plate-Grey"), label]), &plates(Some(4.4)));
    assert_eq!(report.seen, 0);
}

#[test]
fn a_component_never_stands_on_a_ground_it_may_not_be_on() {
    let gem = || copy("Art-Gem", [10.0, 10.0, 53.0, 48.0], vec![]);
    let of = |below: Vec<Value>| report(screen([below, vec![gem()]].concat()), &plates(None));
    let green = of(vec![plate("Plate-Green")]);
    assert_eq!(green.faults[0].says, "Art-Gem stands on Plate-Green");
    // The main component of the gem counts too.
    let between = of(vec![plate("Plate-Green"), plate("Plate-Price")]);
    assert_eq!((between.seen, between.faults.len()), (2, 0));
}

#[test]
fn a_colour_may_be_named_by_its_variable() {
    let label = words("250", 40.0, json!({"fills": paint(RED)}));
    let mut document = laid_out(screen(vec![label]));
    let [r, g, b] = RED.map(|channel| f32::from(channel) / 255.0);
    let value = json!({"type": "color", "value": {"r": r, "g": g, "b": b, "a": 1.0}});
    document.variables.collections.push(RawVariableCollection {
        id: "C:1".into(),
        name: "Semantic".into(),
        modes: vec![RawVariableMode {
            id: "M:1".into(),
            name: "Default".into(),
        }],
    });
    document.variables.variables.push(RawVariable {
        id: "V:1".into(),
        name: "color/text/short".into(),
        collection: "C:1".into(),
        resolved_type: "color".into(),
        values: [("M:1".to_string(), serde_json::from_value(value).unwrap())].into(),
        ..RawVariable::default()
    });
    let named = |name: &str| {
        let mut options = plates(Some(4.5));
        options.plates.contrasts[0].color = TextColor::Variable(name.into());
        check(&document, &options)
    };
    let says = &named("color/text/short").unwrap()[0].faults[0].says;
    assert_eq!(says, "\"250\" in color/text/short stands on no plate");
    let error = named("color/text/gone").unwrap_err().to_string();
    assert!(error.contains("color/text/gone"), "{error}");
}
