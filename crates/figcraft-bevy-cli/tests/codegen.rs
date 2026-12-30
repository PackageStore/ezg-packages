//! `tokens.rs` of a small design.

mod common;

use std::path::Path;
use std::process::Command;

use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::codegen::{Listing, tokens_rs};
use figcraft_bevy_schema::{AssetEntry, BridgeManifest, DocumentEntry, ImageAsset, TokenSet};
use serde_json::{Value, json};

fn tokens(variables: Value) -> TokenSet {
    let label = json!({
        "font_family": "Baloo 2", "font_style": "Bold", "font_size": 40.0,
        "line_height": {"unit": "percent", "value": 110.0}, "letter_spacing": {"unit": "percent", "value": 5.0},
    });
    let style = |name: &str| json!({"id": name, "name": name, "type": "text", "style": label});
    let document = json!({
        "format": "figcraft", "version": 1, "name": "fixture", "pages": [], "nodes": {}, "imageIndex": [],
        "styles": [style("Text/Label"), style("Sheet/Note")],
        "variables": {
            "collections": [
                {"id": "p", "name": "Primitive", "modes": [{"id": "m", "name": "Value"}]},
                {"id": "s", "name": "Semantic", "modes": [{"id": "day", "name": "Day"}, {"id": "night", "name": "Night"}]},
            ],
            "variables": variables,
        },
    });
    let archive = FigCraftArchive::from_bytes(common::zip_of(&document, &[])).unwrap();
    archive.document.token_set().unwrap()
}

fn colour(r: f32, a: f32) -> Value {
    json!({"type": "color", "value": {"r": r, "g": 0.0, "b": 0.0, "a": a}})
}

fn variables() -> Value {
    json!([
        {"id": "red", "name": "red/500", "collection": "p", "resolvedType": "color", "values": {"m": colour(1.0, 1.0)}},
        {
            "id": "enemy", "name": "color/enemy/base", "collection": "s", "resolvedType": "color",
            "description": "Enemy fill.",
            "values": {"day": {"type": "alias", "value": "red"}, "night": colour(0.5, 0.25)},
        },
        {
            "id": "gap", "name": "space/gutter", "collection": "s", "resolvedType": "number",
            "values": {"day": {"type": "number", "value": 8.0}, "night": {"type": "number", "value": 8.0}},
        },
    ])
}

fn listing() -> Listing {
    let mut manifest = BridgeManifest::new("small.figcraft");
    manifest.screens.push(DocumentEntry {
        id: "2".into(),
        name: "Screen-Home".into(),
        path: "screen-home.ui.json".into(),
        content_hash: "0".into(),
        deps: Default::default(),
    });
    let image = ImageAsset {
        sha256: "0".into(),
        path: "../sprites/a-long-name-of-a-picture.png".into(),
        pixel_size: [1, 1],
        baked_filters: None,
    };
    manifest.assets.push(AssetEntry {
        image,
        nine_slice: None,
    });
    Listing::of(&manifest, Path::new("/game/assets/ui/layout"))
}

const EXPECTED: &str = r#"//! Tokens of `small.figcraft`, written by `figcraft-bevy codegen-tokens`. Change the design, not this file.
#![allow(dead_code, reason = "a game uses the tokens it needs")]

use bevy::color::Color;

/// color/enemy/base #FF0000FF: Enemy fill.
pub const ENEMY_BASE: Color = Color::srgb(1.0, 0.0, 0.0);

/// color/enemy/base #FF0000FF: Enemy fill. In mode Night.
pub const ENEMY_BASE_NIGHT: Color = Color::srgba(0.5, 0.0, 0.0, 0.25);

/// space/gutter.
pub const SPACE_GUTTER: f32 = 8.0;

/// space/gutter. In mode Night.
pub const SPACE_GUTTER_NIGHT: f32 = 8.0;

/// How a text of the design is set. Sizes are in units of the design frame.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TextStyle {
    pub font_family: &'static str,
    pub font_style: &'static str,
    pub font_size: f32,
    /// `None` is the line height of the font.
    pub line_height: Option<f32>,
    pub letter_spacing: f32,
}

/// Text/Label
pub const TEXT_LABEL: TextStyle = TextStyle {
    font_family: "Baloo 2",
    font_style: "Bold",
    font_size: 40.0,
    line_height: Some(44.0),
    letter_spacing: 2.0,
};

/// Every `*.ui.json` of the export, for a build that cannot read a folder.
pub static ALL_UI_LAYOUTS: &[&str] = &["ui/layout/screen-home.ui.json"];

/// Every PNG of the export, for a build that cannot read a folder.
pub static ALL_UI_IMAGES: &[&str] = &["ui/sprites/a-long-name-of-a-picture.png"];
"#;

#[test]
fn tokens_become_constants() {
    let code = tokens_rs("small.figcraft", &tokens(variables()), Some(&listing())).unwrap();
    assert_eq!(code, EXPECTED);
}

#[test]
fn the_file_is_as_rustfmt_leaves_it() {
    let folder = tempfile::tempdir().unwrap();
    let file = folder.path().join("tokens.rs");
    std::fs::write(&file, EXPECTED).unwrap();
    let rustfmt = Command::new("rustfmt")
        .args(["--check", "--edition", "2024"])
        .arg(&file)
        .output();
    let Ok(answer) = rustfmt else {
        eprintln!("skipped: rustfmt is not installed");
        return;
    };
    let changes = String::from_utf8_lossy(&answer.stdout);
    assert!(answer.status.success(), "{changes}");
}

#[test]
fn without_a_manifest_there_are_no_lists() {
    let code = tokens_rs("small.figcraft", &tokens(variables()), None).unwrap();
    assert!(!code.contains("ALL_UI"));
}

#[test]
fn two_tokens_of_one_rust_name_are_an_error() {
    let mut variables = variables();
    variables[2]["name"] = json!("enemy/base");
    let error = tokens_rs("small.figcraft", &tokens(variables), None).unwrap_err();
    assert!(error.to_string().contains("ENEMY_BASE"), "{error}");
}

#[test]
fn a_design_without_semantic_variables_is_an_error() {
    let error = tokens_rs("small.figcraft", &tokens(json!([])), None).unwrap_err();
    assert!(error.to_string().contains("Semantic"), "{error}");
}
