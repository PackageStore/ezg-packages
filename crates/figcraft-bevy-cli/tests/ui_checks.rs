//! `check-ui` on layers made here, each check on a sound one and on its fault.

#[path = "ui_checks/buttons.rs"]
mod buttons;
mod common;
#[path = "ui_checks/nested.rs"]
mod nested;
#[path = "ui_checks/text.rs"]
mod text;

use std::fs;
use std::process::{Command, Output};

use common::design;
use figcraft_bevy_cli::ui_checks::{Check, Options, check};
use nested::{copy, frame, laid_out, report, words};
use serde_json::{Value, json};
use tempfile::tempdir;

fn small_text(screen: &str) -> Value {
    frame(screen, json!({}), vec![words("tiny", 20.0, json!({}))])
}

fn font_size() -> Options {
    Options {
        checks: vec![Check::FontSize],
        ..Options::default()
    }
}

#[test]
fn a_portrait_as_large_as_its_main_component_is_found_behind_its_mask() {
    let options = || Options {
        checks: vec![Check::PortraitSize],
        ..Options::default()
    };
    let card = |width: f64, height: f64| {
        let portrait = copy("Portrait-Squire", [0.0, 0.0, width, height], vec![]);
        let window = frame("Mask-Window", json!({"clip": true}), vec![portrait]);
        copy(
            "Card-Unit/State=Default",
            [0.0, 0.0, 168.0, 183.0],
            vec![window],
        )
    };
    let of = |inside: Value| report(vec![frame("Screen", json!({}), vec![inside])], &options());

    let sound = of(card(168.0, 211.0));
    assert!(sound.passes(), "{sound}");
    let same = of(card(236.0, 296.0));
    let says = "Portrait-Squire in Card-Unit has the size of its main component, 236 × 296";
    assert_eq!(same.faults[0].says, says);
    assert_eq!(of(card(236.0, 296.4)).faults.len(), 1);
    assert!(of(card(236.0, 296.6)).passes());
    let alone = copy("Portrait-Squire", [0.0, 0.0, 236.0, 296.0], vec![]);
    assert_eq!(of(alone).seen, 0, "no card, no window to fit");
}

#[test]
fn an_outline_of_a_box_is_found_and_no_other_stroke() {
    let mut options = Options {
        checks: vec![Check::NoBoxStroke],
        ..Options::default()
    };
    options.buttons.picture_prefixes = vec!["Icon-".into()];
    let stroke = |weight: f64, visible: bool| {
        json!({
            "strokes": [{"type": "solid", "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 1.0}, "visible": visible}],
            "stroke": {"weight": weight, "align": "inside"},
        })
    };
    let place = [0.0, 0.0, 40.0, 40.0];
    let icon = copy(
        "Icon-Gem",
        place,
        vec![frame("Facet", stroke(2.0, true), vec![])],
    );
    let sound = vec![
        words("GO", 40.0, stroke(4.0, true)),
        nested::node("vector", "Tick", place, stroke(4.0, true), vec![]),
        frame("Hidden", stroke(4.0, false), vec![]),
        frame("Thin", stroke(0.0, true), vec![]),
        icon,
    ];
    let of = |inside: Vec<Value>| report(vec![frame("Screen", json!({}), inside)], &options);
    let clean = of(sound.clone());
    assert!(clean.passes(), "{clean}");
    assert_eq!(clean.seen, 3, "the screen and two boxes in it");

    let round = nested::node("ellipse", "Badge", place, stroke(3.0, true), vec![]);
    let outlined = vec![frame("Card", stroke(6.0, true), vec![round])];
    let report = of([sound, outlined].concat());
    let says: Vec<_> = report.faults.iter().map(|it| it.says.as_str()).collect();
    let wanted = ["Card has a stroke of 6 px", "Badge has a stroke of 3 px"];
    assert_eq!(says, wanted);
}

#[test]
fn a_check_that_finds_nothing_fails() {
    let report = report(vec![frame("Screen", json!({}), vec![])], &font_size());
    assert_eq!((report.seen, report.faults.len()), (0, 0));
    assert!(!report.passes());
    let said = report.to_string();
    assert!(said.contains("FAIL font-size: it found nothing"), "{said}");
    assert!(said.ends_with("font-size: 0 looked at, 0 violations"));
}

#[test]
fn a_fault_is_said_once_with_its_first_copy_on_each_screen() {
    let twice = vec![
        words("tiny", 20.0, json!({})),
        words("tiny", 20.0, json!({})),
    ];
    let screens = vec![frame("Home", json!({}), twice), small_text("Shop")];
    let said = report(screens, &font_size()).to_string();
    let lines = [
        "FAIL font-size: \"tiny\" is 20 px, the smallest is 28 (x3)",
        "       Home / Label (3)",
        "       Shop / Label (6)",
        "font-size: 3 looked at, 3 violations",
    ];
    assert_eq!(said.lines().collect::<Vec<_>>(), lines);
}

#[test]
fn pages_screens_and_prefixes_narrow_the_check() {
    let document = laid_out(vec![small_text("Home"), small_text("Sheet-Type")]);
    let seen = |change: &dyn Fn(&mut Options)| {
        let mut options = font_size();
        change(&mut options);
        check(&document, &options).map(|reports| reports[0].seen)
    };
    assert_eq!(seen(&|_| {}).unwrap(), 2);
    assert_eq!(seen(&|it| it.pages = vec!["Page".into()]).unwrap(), 2);
    assert_eq!(seen(&|it| it.screen = Some("Home".into())).unwrap(), 1);
    let skipped = seen(&|it| it.skip_root_prefixes = vec!["Sheet-".into()]);
    assert_eq!(skipped.unwrap(), 1);

    let lost = seen(&|it| it.pages = vec!["Page".into(), "Screens".into()]);
    assert!(lost.unwrap_err().to_string().contains("\"Screens\""));
    assert!(seen(&|it| it.screen = Some("Lobby".into())).is_err());
}

#[test]
fn the_exit_code_tells_a_fault_from_an_error() {
    let folder = tempdir().unwrap();
    let file = folder.path().join("ui.figcraft");
    let label = words("BIG", 40.0, json!({}));
    let layers = nested::layers_of(vec![frame("Screen", json!({}), vec![label])]);
    fs::write(&file, design(layers, &[])).unwrap();
    let run = |more: &[&str]| -> Output {
        Command::new(env!("CARGO_BIN_EXE_figcraft-bevy"))
            .args(["check-ui", file.to_str().unwrap()])
            .args(more)
            .output()
            .unwrap()
    };
    let code = |more: &[&str]| run(more).status.code();
    assert_eq!(code(&["--check", "font-size"]), Some(0));
    assert_eq!(
        code(&["--check", "font-size", "--min-font-size", "41"]),
        Some(1)
    );
    assert_eq!(code(&[]), Some(1), "no button and no portrait to look at");
    assert_eq!(
        code(&["--check", "font-size", "--page", "Screens"]),
        Some(2)
    );
    assert_eq!(code(&["--check", "text-on-plate"]), Some(2), "no rule");
    let output = run(&["--text-contrast", "color/text/short:4.4"]);
    let said = String::from_utf8_lossy(&output.stderr);
    assert_eq!(output.status.code(), Some(2));
    assert!(said.contains("color/text/short"), "{said}");
}
