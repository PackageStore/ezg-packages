//! Variables and text styles of the design file.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::color::srgb_to_hex;

/// Group of colour variables. It is left out of a Rust name, where the type already tells it.
const COLOR_GROUP: &str = "color/";
/// The file of the [`TokenSet`] in an export.
pub const TOKENS: &str = "tokens.ui.json";

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct TokenSet {
    pub collections: Vec<TokenCollection>,
    pub text_styles: Vec<TextStyleToken>,
}

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct TokenCollection {
    pub name: String,
    /// The first one is the default.
    pub modes: Vec<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub colors: Vec<ColorToken>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub floats: Vec<FloatToken>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub strings: Vec<StringToken>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ColorToken {
    pub name: String,
    pub rust_ident: String,
    /// Value of the default mode.
    pub srgb: [f32; 4],
    pub hex: String,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub description: String,
    /// Values of the other modes.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub modes: BTreeMap<String, [f32; 4]>,
}

impl ColorToken {
    pub fn new(name: impl Into<String>, srgb: [f32; 4]) -> Self {
        let name = name.into();
        Self {
            rust_ident: rust_ident(&name),
            name,
            srgb,
            hex: srgb_to_hex(srgb),
            description: String::new(),
            modes: BTreeMap::new(),
        }
    }
}

pub type FloatToken = ValueToken<f32>;
pub type StringToken = ValueToken<String>;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ValueToken<T> {
    pub name: String,
    pub rust_ident: String,
    /// Value of the default mode.
    pub value: T,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub description: String,
    /// Values of the other modes.
    #[serde(default = "BTreeMap::new", skip_serializing_if = "BTreeMap::is_empty")]
    pub modes: BTreeMap<String, T>,
}

impl<T> ValueToken<T> {
    pub fn new(name: impl Into<String>, value: T) -> Self {
        let name = name.into();
        Self {
            rust_ident: rust_ident(&name),
            name,
            value,
            description: String::new(),
            modes: BTreeMap::new(),
        }
    }
}

/// `color/ally/base` is `ALLY_BASE`, `radius/bar-fill` is `RADIUS_BAR_FILL`.
pub fn rust_ident(token_name: &str) -> String {
    let name = token_name.strip_prefix(COLOR_GROUP).unwrap_or(token_name);
    let words = name
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|word| !word.is_empty());
    let ident = words.collect::<Vec<_>>().join("_").to_ascii_uppercase();
    if ident.starts_with(|c: char| c.is_ascii_digit()) {
        return format!("_{ident}");
    }
    ident
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TextStyleToken {
    pub id: String,
    pub name: String,
    pub font_family: String,
    pub font_style: String,
    pub font_size: f32,
    pub line_height: LineHeightSpec,
    pub letter_spacing: LetterSpacingSpec,
    pub case: TextCase,
    pub kern_enabled: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub outline: Option<TextOutlineSpec>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub shadow: Option<TextShadowSpec>,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
#[serde(tag = "unit", content = "value", rename_all = "camelCase")]
pub enum LineHeightSpec {
    /// The font's own.
    #[default]
    Auto,
    Pixels(f32),
    /// Of the font size.
    Percent(f32),
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(tag = "unit", content = "value", rename_all = "camelCase")]
pub enum LetterSpacingSpec {
    Pixels(f32),
    /// Of the font size.
    Percent(f32),
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TextCase {
    #[default]
    Original,
    Upper,
    Lower,
    Title,
    SmallCaps,
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct TextOutlineSpec {
    pub width_px: f32,
    pub color_srgb: [f32; 4],
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct TextShadowSpec {
    pub offset: [f32; 2],
    pub blur: f32,
    pub color_srgb: [f32; 4],
}
