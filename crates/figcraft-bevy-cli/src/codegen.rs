//! `tokens.rs` for a game: the tokens of a design as Rust constants, in the format of `rustfmt`.

use std::collections::BTreeMap;
use std::fmt::Debug;
use std::fs;
use std::path::{Component, Path};

use anyhow::{Context, Result, ensure};
use figcraft_bevy_schema::{
    BridgeManifest, LetterSpacingSpec, LineHeightSpec, TextStyleToken, TokenCollection, TokenSet,
    rust_ident,
};

/// The collection a game draws with. The others hold what its variables are made of.
const COLLECTION: &str = "Semantic";
const TEXT_GROUP: &str = "Text/";
/// Folder that Bevy loads from.
const ASSET_FOLDER: &str = "assets";
/// Widest line and widest array on one line, as `rustfmt` sets them.
const MAX_LINE: usize = 100;
const MAX_ARRAY: usize = 60;

const TEXT_STYLE: &str = "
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
";

/// Paths of an export from the folder that Bevy loads from.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Listing {
    pub layouts: Vec<String>,
    pub images: Vec<String>,
}

impl Listing {
    pub fn read(manifest: &Path) -> Result<Self> {
        let cannot_read = || format!("cannot read {}", manifest.display());
        let path = manifest.canonicalize().with_context(cannot_read)?;
        let json = fs::read(&path).with_context(cannot_read)?;
        let parsed: BridgeManifest = serde_json::from_slice(&json).with_context(cannot_read)?;
        Ok(Self::of(&parsed, path.parent().unwrap_or(Path::new(""))))
    }

    /// Without a folder named `assets` above the manifest, the paths start at the folder of the manifest.
    pub fn of(manifest: &BridgeManifest, manifest_folder: &Path) -> Self {
        let above = manifest_folder.components().rev();
        let mut below_assets: Vec<String> = above
            .take_while(|part| part.as_os_str() != ASSET_FOLDER)
            .map(|part| part.as_os_str().to_string_lossy().into_owned())
            .collect();
        below_assets.reverse();
        let is_below = manifest_folder
            .components()
            .any(|part| part.as_os_str() == ASSET_FOLDER);
        let folder = if is_below { below_assets } else { Vec::new() };
        let documents = manifest.screens.iter().chain(&manifest.component_sets);
        let paths = |paths: Vec<&str>| {
            let mut paths: Vec<String> = paths.iter().map(|path| join(&folder, path)).collect();
            paths.sort();
            paths
        };
        Self {
            layouts: paths(documents.map(|entry| entry.path.as_str()).collect()),
            images: paths(
                manifest
                    .assets
                    .iter()
                    .map(|entry| entry.image.path.as_str())
                    .collect(),
            ),
        }
    }
}

fn join(folder: &[String], path: &str) -> String {
    let mut parts: Vec<&str> = folder.iter().map(String::as_str).collect();
    for part in Path::new(path).components() {
        match part {
            Component::ParentDir if parts.last().is_some_and(|last| *last != "..") => {
                parts.pop();
            }
            _ => parts.push(part.as_os_str().to_str().unwrap_or_default()),
        }
    }
    parts.join("/")
}

pub fn tokens_rs(source: &str, tokens: &TokenSet, listing: Option<&Listing>) -> Result<String> {
    let mut items = Items::default();
    let collections = tokens.collections.iter();
    for collection in collections.filter(|collection| collection.name == COLLECTION) {
        items.collection(collection)?;
    }
    let has_colors = !items.text.is_empty();
    ensure!(
        has_colors,
        "the design has no variables in a collection named {COLLECTION}"
    );
    let is_text = |style: &&TextStyleToken| style.name.starts_with(TEXT_GROUP);
    let styles: Vec<_> = tokens.text_styles.iter().filter(is_text).collect();
    if !styles.is_empty() {
        items.text.push_str(TEXT_STYLE);
    }
    for style in styles {
        items.text_style(style)?;
    }
    if let Some(listing) = listing {
        items.list("ALL_UI_LAYOUTS", "`*.ui.json`", &listing.layouts)?;
        items.list("ALL_UI_IMAGES", "PNG", &listing.images)?;
    }
    let mut head = format!(
        "//! Tokens of `{source}`, written by `figcraft-bevy codegen-tokens`. Change the design, not this file.\n\
         #![allow(dead_code, reason = \"a game uses the tokens it needs\")]\n"
    );
    if items.text.contains(": Color =") {
        head.push_str("\nuse bevy::color::Color;\n");
    }
    Ok(head + &items.text)
}

/// The constants so far, and the token each name came from.
#[derive(Default)]
struct Items {
    text: String,
    names: BTreeMap<String, String>,
}

impl Items {
    fn collection(&mut self, collection: &TokenCollection) -> Result<()> {
        for token in &collection.colors {
            let doc = doc(&format!("{} {}", token.name, token.hex), &token.description);
            let modes = token.modes.iter().map(|(mode, srgb)| (mode, color(*srgb)));
            self.token(&token.name, "Color", &doc, color(token.srgb), modes)?;
        }
        for token in &collection.floats {
            let doc = doc(&token.name, &token.description);
            let modes = token.modes.iter().map(|(mode, value)| (mode, rust(value)));
            self.token(&token.name, "f32", &doc, rust(&token.value), modes)?;
        }
        for token in &collection.strings {
            let doc = doc(&token.name, &token.description);
            let modes = token.modes.iter().map(|(mode, value)| (mode, rust(value)));
            self.token(&token.name, "&str", &doc, rust(&token.value), modes)?;
        }
        Ok(())
    }

    /// The first mode has the name of the token, the others end in their own.
    fn token<'a>(
        &mut self,
        name: &str,
        rust_type: &str,
        doc: &str,
        value: String,
        modes: impl Iterator<Item = (&'a String, String)>,
    ) -> Result<()> {
        self.constant(name, rust_type, doc, &value)?;
        for (mode, value) in modes {
            let doc = format!("{doc} In mode {mode}.");
            self.constant(&format!("{name}/{mode}"), rust_type, &doc, &value)?;
        }
        Ok(())
    }

    fn constant(&mut self, name: &str, rust_type: &str, doc: &str, value: &str) -> Result<()> {
        let ident = self.ident(name)?;
        let line = format!("pub const {ident}: {rust_type} = {value};");
        let line = if line.len() > MAX_LINE {
            format!("pub const {ident}: {rust_type} =\n    {value};")
        } else {
            line
        };
        self.text.push_str(&format!("\n/// {doc}\n{line}\n"));
        Ok(())
    }

    fn text_style(&mut self, style: &TextStyleToken) -> Result<()> {
        let ident = self.ident(&style.name)?;
        let line_height = match style.line_height {
            LineHeightSpec::Auto => None,
            LineHeightSpec::Pixels(height) => Some(height),
            LineHeightSpec::Percent(percent) => Some(style.font_size * percent / 100.0),
        };
        let letter_spacing = match style.letter_spacing {
            LetterSpacingSpec::Pixels(space) => space,
            LetterSpacingSpec::Percent(percent) => style.font_size * percent / 100.0,
        };
        self.text.push_str(&format!(
            "\n/// {}\npub const {ident}: TextStyle = TextStyle {{\n    font_family: {:?},\n    font_style: {:?},\n    \
             font_size: {:?},\n    line_height: {line_height:?},\n    letter_spacing: {letter_spacing:?},\n}};\n",
            style.name, style.font_family, style.font_style, style.font_size,
        ));
        Ok(())
    }

    fn list(&mut self, ident: &str, what: &str, paths: &[String]) -> Result<()> {
        self.ident(ident)?;
        let quoted: Vec<String> = paths.iter().map(rust).collect();
        let line = quoted.join(", ");
        let list = if line.len() <= MAX_ARRAY {
            line
        } else {
            format!("\n    {},\n", quoted.join(",\n    "))
        };
        self.text.push_str(&format!(
            "\n/// Every {what} of the export, for a build that cannot read a folder.\n\
             pub static {ident}: &[&str] = &[{list}];\n"
        ));
        Ok(())
    }

    fn ident(&mut self, name: &str) -> Result<String> {
        let ident = rust_ident(name);
        ensure!(!ident.is_empty(), "{name:?} has no letter for a Rust name");
        let other = self.names.insert(ident.clone(), name.to_string());
        ensure!(
            other.is_none(),
            "{:?} and {name:?} are both {ident} in Rust: rename one",
            other.unwrap_or_default()
        );
        Ok(ident)
    }
}

fn doc(name: &str, description: &str) -> String {
    let description = description.split_whitespace().collect::<Vec<_>>().join(" ");
    if description.is_empty() {
        return format!("{name}.");
    }
    format!("{name}: {}.", description.trim_end_matches('.'))
}

/// Rust writes a number or a text the way it debugs it.
fn rust(value: &(impl Debug + ?Sized)) -> String {
    format!("{value:?}")
}

fn color([r, g, b, a]: [f32; 4]) -> String {
    if a == 1.0 {
        return format!("Color::srgb({r:?}, {g:?}, {b:?})");
    }
    format!("Color::srgba({r:?}, {g:?}, {b:?}, {a:?})")
}
