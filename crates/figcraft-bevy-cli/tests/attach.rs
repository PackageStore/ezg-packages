//! The commands on a running app with many tabs. A script stands for `figcraft-cli`: no app is touched.
#![cfg(unix)]

mod common;

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::{Command, Output};

use base64::Engine;
use base64::prelude::BASE64_STANDARD;
use common::{design, layer, radius, solid, zip_of};
use serde_json::{Value, json};
use tempfile::{TempDir, tempdir};

/// Writes down every message and answers from the files beside it.
const FAKE_CLI: &str = r#"#!/bin/sh
answer() { printf '{"jsonrpc":"2.0","id":%s,"result":%s}\n' "$n" "$(cat "$HOME/$1")"; }
n=0
while read -r line; do
  printf '%s\n' "$line" >> "$HOME/calls"
  case "$line" in *notifications/*) continue ;; esac
  n=$((n + 1))
  case "$line" in
    *'"initialize"'*) answer hello ;;
    *file.saveAs*) answer archive ;;
    *'"document":"'*) answer by_path ;;
    *doc.list*) answer tabs ;;
  esac
done
"#;

struct App {
    home: TempDir,
}

impl App {
    /// Tabs of Live Collab, which have no path, and `shop-ui.figcraft` on the disk. `active` is in front.
    fn new(active: u64) -> Self {
        let app = Self {
            home: tempdir().unwrap(),
        };
        let cli = app.path(".local/bin/figcraft-cli");
        fs::create_dir_all(cli.parent().unwrap()).unwrap();
        fs::write(&cli, FAKE_CLI).unwrap();
        fs::set_permissions(&cli, fs::Permissions::from_mode(0o755)).unwrap();

        let file = zip_of(&small_design(), &[]);
        fs::write(app.path("shop-ui.figcraft"), &file).unwrap();
        let tab = |(id, name): (u64, &str)| json!({"id": id, "index": 0, "name": name, "dirty": true, "active": id == active});
        let tabs = [
            (5, "V7.new"),
            (4, "shop-ui-polish01"),
            (8, "shop-ui-polish02-doc8"),
        ];
        app.will_answer("hello", &json!({}));
        app.will_answer("tabs", &text(&json!(tabs.map(tab)).to_string(), false));
        app.holds(file);
        app.will_answer("by_path", &text("no open document \"shop-ui\"", true));
        app
    }

    fn path(&self, name: &str) -> PathBuf {
        self.home.path().join(name)
    }

    /// The name the file on the disk keeps inside. Its tab shows the same one.
    fn is_named_inside(&self, name: &str) {
        let mut design = small_design();
        design["name"] = json!(name);
        fs::write(self.path("shop-ui.figcraft"), zip_of(&design, &[])).unwrap();
    }

    /// What every tab gives as its document. The file on the disk stays as it is.
    fn holds(&self, file: Vec<u8>) {
        let archive = json!({"data": BASE64_STANDARD.encode(file)});
        self.will_answer("archive", &text(&archive.to_string(), false));
    }

    fn will_answer(&self, to: &str, result: &Value) {
        fs::write(self.path(to), result.to_string()).unwrap();
    }

    fn run(&self, command: &str, more: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_figcraft-bevy"))
            .current_dir(self.home.path())
            .env("HOME", self.home.path())
            .args([command, "shop-ui.figcraft"])
            .args(more)
            .output()
            .unwrap()
    }

    fn codegen(&self, more: &[&str]) -> Output {
        self.run("codegen-tokens", &[&["--out", "tokens.rs"], more].concat())
    }

    /// The `document` of the call that read the design.
    fn document_read(&self) -> Value {
        let calls = fs::read_to_string(self.path("calls")).unwrap();
        let call = calls.lines().find(|call| call.contains("file.saveAs"));
        let mut call: Value = serde_json::from_str(call.unwrap()).unwrap();
        call["params"]["arguments"]["document"].take()
    }
}

/// No layers and one colour, all that the tokens need.
fn small_design() -> Value {
    let red = json!({"type": "color", "value": {"r": 1.0, "g": 0.0, "b": 0.0, "a": 1.0}});
    json!({
        "format": "figcraft", "version": 1, "name": "Shop", "pages": [], "nodes": {}, "next_id": 1, "styles": [], "imageIndex": [],
        "variables": {
            "collections": [{"id": "s", "name": "Semantic", "modes": [{"id": "day", "name": "Day"}]}],
            "variables": [{"id": "v", "name": "danger", "collection": "s", "resolvedType": "color", "values": {"day": red}}],
        },
    })
}

/// A screen with two boxes in a layer `Bg-Lake`, 8 px apart and with the same radius.
fn wrong_corner_in_a_picture() -> Vec<u8> {
    let rounded =
        |parent: u64| json!({"parent": parent, "fills": solid(), "corners": radius(24.0)});
    let screen = [0.0, 0.0, 200.0, 200.0];
    let layers = vec![
        layer(2, "frame", "Screen", screen, json!({"children": [3]})),
        layer(
            3,
            "frame",
            "Bg-Lake",
            screen,
            json!({"parent": 2, "children": [4, 5]}),
        ),
        layer(
            4,
            "rectangle",
            "Outer",
            [20.0, 20.0, 160.0, 160.0],
            rounded(3),
        ),
        layer(
            5,
            "rectangle",
            "Inner",
            [28.0, 28.0, 144.0, 144.0],
            rounded(3),
        ),
    ];
    design(layers, &[])
}

fn text(text: &str, is_error: bool) -> Value {
    json!({"content": [{"type": "text", "text": text}], "isError": is_error})
}

#[test]
fn a_file_without_a_tab_of_its_path_is_read_from_the_tab_of_its_name() {
    let app = App::new(8);
    let output = app.codegen(&["--attach", "7980"]);
    let said = String::from_utf8_lossy(&output.stdout);
    assert!(output.status.success(), "{output:?}");
    assert!(said.contains("8 \"shop-ui-polish02-doc8\""), "{said}");
    assert_eq!(app.document_read(), json!(8));
    assert!(app.path("tokens.rs").is_file());
}

#[test]
fn the_name_inside_the_file_finds_a_tab_behind_another_of_its_design() {
    for active in [4, 5] {
        let app = App::new(active);
        app.is_named_inside("shop-ui-polish02-doc8");
        let output = app.codegen(&["--attach", "7980"]);
        let said = String::from_utf8_lossy(&output.stdout);
        assert!(output.status.success(), "{output:?}");
        assert!(
            said.contains("reading the open tab 8 \"shop-ui-polish02-doc8\""),
            "{said}"
        );
        assert_eq!(app.document_read(), json!(8));
    }
}

#[test]
fn a_file_that_does_not_open_still_finds_the_tab_of_its_name() {
    let app = App::new(8);
    fs::write(app.path("shop-ui.figcraft"), "<<<<<<< HEAD").unwrap();
    let output = app.codegen(&["--attach", "7980"]);
    assert!(output.status.success(), "{output:?}");
    assert_eq!(app.document_read(), json!(8));
}

#[test]
fn an_export_reads_the_same_tab() {
    let app = App::new(8);
    let folders = ["--out-layout", "layout", "--out-assets", "assets"];
    let output = app.run("export", &[&folders[..], &["--attach", "7980"]].concat());
    assert!(output.status.success(), "{output:?}");
    assert_eq!(app.document_read(), json!(8));
}

#[test]
fn info_and_extract_images_read_the_tab_too() {
    for (command, more) in [
        ("info", &[][..]),
        ("extract-images", &["--out", "pictures"]),
    ] {
        let app = App::new(8);
        let output = app.run(command, &[more, &["--attach", "7980"]].concat());
        assert!(output.status.success(), "{output:?}");
        assert_eq!(app.document_read(), json!(8), "{command}");
    }
}

#[test]
fn the_corners_of_the_tab_are_checked_not_those_of_the_file() {
    let app = App::new(8);
    app.holds(wrong_corner_in_a_picture());
    let tab = ["--attach", "7980", "--document", "polish01"];
    let output = app.run("check-concentric", &tab);
    let said = String::from_utf8_lossy(&output.stdout);
    assert_eq!(output.status.code(), Some(1), "{output:?}");
    assert!(said.contains("1 violations"), "{said}");
    assert_eq!(app.document_read(), json!(4));
}

#[test]
fn the_texts_of_the_tab_are_checked_not_those_of_the_file() {
    let app = App::new(8);
    let tiny = json!({"characters": "tiny", "style": {"font_size": 20.0}});
    let label = layer(2, "text", "Label", [0.0, 0.0, 90.0, 40.0], tiny);
    app.holds(design(vec![label], &[]));
    let tab = ["--attach", "7980", "--document", "polish01"];
    let output = app.run("check-ui", &[&tab[..], &["--check", "font-size"]].concat());
    let said = String::from_utf8_lossy(&output.stdout);
    assert_eq!(output.status.code(), Some(1), "{output:?}");
    assert!(said.contains("\"tiny\" is 20 px"), "{said}");
    assert_eq!(app.document_read(), json!(4));
}

#[test]
fn picture_prefixes_skip_the_same_layers_however_they_are_given() {
    let app = App::new(8);
    fs::write(app.path("shop-ui.figcraft"), wrong_corner_in_a_picture()).unwrap();
    let check = |more: &[&str]| app.run("check-concentric", more).status.code();
    assert_eq!(check(&["--picture-prefix", "Icon-,Bg-"]), Some(0));
    let repeated = ["--picture-prefix", "Icon-", "--picture-prefix", "Bg-"];
    assert_eq!(check(&repeated), Some(0));
    assert_eq!(check(&["--picture-prefix", "Icon-,"]), Some(1));
    assert_eq!(check(&[]), Some(1), "nothing is a picture unless asked");
}

#[test]
fn a_tab_of_the_path_wins() {
    let app = App::new(8);
    app.will_answer("by_path", &text("[]", false));
    let output = app.codegen(&["--attach", "7980"]);
    assert!(output.status.success(), "{output:?}");
    let path = app.path("shop-ui.figcraft").canonicalize().unwrap();
    assert_eq!(app.document_read(), json!(path));
}

#[test]
fn an_answer_that_is_not_about_the_tab_is_an_error() {
    let app = App::new(8);
    app.will_answer("by_path", &text("agents may not use this app", true));
    let output = app.codegen(&["--attach", "7980"]);
    let said = String::from_utf8_lossy(&output.stderr);
    assert_eq!(output.status.code(), Some(2));
    assert!(said.contains("agents may not use this app"), "{said}");
}

#[test]
fn the_document_option_names_the_tab() {
    for wanted in ["4", "shop-ui-polish01", "polish01"] {
        let app = App::new(8);
        app.is_named_inside("shop-ui-polish02-doc8");
        let output = app.codegen(&["--attach", "7980", "--document", wanted]);
        assert!(output.status.success(), "{output:?}");
        assert_eq!(app.document_read(), json!(4), "{wanted}");
    }
}

#[test]
fn tabs_that_cannot_be_told_apart_are_all_listed() {
    let app = App::new(5);
    for more in [
        &["--attach", "7980"][..],
        &["--attach", "7980", "--document", "shop"],
    ] {
        let output = app.codegen(more);
        let said = String::from_utf8_lossy(&output.stderr);
        assert_eq!(output.status.code(), Some(2), "{said}");
        for part in [
            "--document <id>",
            "5 \"V7.new\" (active)",
            "4 \"shop-ui-polish01\"",
            "8 \"shop-ui-polish02-doc8\"",
        ] {
            assert!(said.contains(part), "{part} is not in {said}");
        }
    }
    assert!(!app.path("tokens.rs").exists());
}

#[test]
fn the_document_option_needs_an_app() {
    let output = App::new(8).codegen(&["--document", "8"]);
    assert_eq!(output.status.code(), Some(2));
    let said = String::from_utf8_lossy(&output.stderr);
    assert!(said.contains("--attach"), "{said}");
}
