//! Serde types of `document.json`, the scene inside a `.figcraft` archive. Unknown keys are ignored and every key
//! may be absent, so a file of a newer FigCraft still reads.

use std::collections::BTreeMap;

use figcraft_bevy_schema::{LetterSpacingSpec, LineHeightSpec};
use serde::Deserialize;
use serde_json::Value;

mod paint;

pub use paint::*;

pub type NodeId = u64;

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct RawDocument {
    pub format: String,
    pub version: u32,
    pub name: String,
    pub pages: Vec<NodeId>,
    pub nodes: BTreeMap<NodeId, RawNode>,
    /// Outlines that several vectors share, by their `vectorRef`.
    pub vectors: Vec<Value>,
    pub styles: Vec<RawStyleEntry>,
    pub variables: RawVariables,
    pub image_index: Vec<ImageIndexEntry>,
}

/// A layer. A `mirror` (an instance or a layer inside one) stores only what differs from its `source`:
/// read it through [`RawDocument::resolve`].
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawNode {
    pub id: NodeId,
    #[serde(rename = "type")]
    pub node_type: Option<String>,
    pub name: Option<String>,
    pub description: Option<String>,
    pub parent: Option<NodeId>,
    pub children: Vec<NodeId>,

    pub mirror: bool,
    pub source: Option<NodeId>,
    pub kind: Option<RawKind>,
    pub overrides: Vec<String>,

    pub transform: Option<[f64; 6]>,
    pub width: Option<f64>,
    pub height: Option<f64>,
    pub visible: Option<bool>,
    pub opacity: Option<f32>,
    pub clip: Option<bool>,
    #[serde(alias = "cornerRadius")]
    pub corners: Option<RawCorners>,
    pub fills: Option<Vec<RawFill>>,
    pub strokes: Option<Vec<RawFill>>,
    pub stroke: Option<RawStroke>,
    pub effects: Option<Vec<RawEffect>>,
    pub blend: Option<String>,
    pub is_mask: Option<bool>,

    pub layout: Option<RawLayout>,
    pub child_layout: Option<RawChildLayout>,
    pub constraints: Option<RawConstraints>,

    pub characters: Option<String>,
    pub style: Option<RawTextStyle>,
    /// Parts of the text with a style of their own.
    pub runs: Option<Vec<RawTextRun>>,
    pub auto_resize: Option<String>,
    pub align_h: Option<String>,
    pub align_v: Option<String>,
    pub leading_trim: Option<String>,

    /// Outline of a vector. One that others share is in the document instead.
    pub network: Option<Value>,
    #[serde(rename = "vectorRef")]
    pub vector_ref: Option<usize>,
    /// Arc of an ellipse, in radians, and its hole, as a part of the radius.
    pub start: Option<f64>,
    pub sweep: Option<f64>,
    pub inner: Option<f64>,

    /// Property definitions of a component, by name.
    pub props: Option<BTreeMap<String, RawPropDefinition>>,
    /// Which component property drives which field of this layer (`characters`, `visible`, `mainComponent`).
    pub prop_refs: Option<BTreeMap<String, String>>,
    /// Which variable drives which field of this layer (`fill`, `stroke`, `cornerRadius`).
    pub bound: Option<BTreeMap<String, String>>,
    pub styles: Option<BTreeMap<String, Option<String>>>,
    pub plugin_data: Option<BTreeMap<String, String>>,
}

/// What a mirror is, with the content of its own: the main component and its property values, a text or an outline.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawKind {
    #[serde(rename = "type")]
    pub node_type: String,
    pub component: Option<NodeId>,
    pub props: Option<BTreeMap<String, Value>>,
    pub characters: Option<String>,
    pub style: Option<RawTextStyle>,
    pub runs: Vec<RawTextRun>,
    pub auto_resize: Option<String>,
    pub align_h: Option<String>,
    pub align_v: Option<String>,
    pub leading_trim: Option<String>,
    pub network: Option<Value>,
    #[serde(rename = "vectorRef")]
    pub vector_ref: Option<usize>,
    pub start: Option<f64>,
    pub sweep: Option<f64>,
    pub inner: Option<f64>,
}

#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct RawPropDefinition {
    #[serde(rename = "type")]
    pub prop_type: String,
    #[serde(default)]
    pub default: Value,
}

/// Radii in the order top left, top right, bottom right, bottom left.
#[derive(Debug, Clone, Copy, Default, PartialEq, Deserialize)]
#[serde(from = "CornersForm")]
pub struct RawCorners {
    pub radii: [f64; 4],
    pub smoothing: f64,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum CornersForm {
    Uniform(f64),
    Each([f64; 4]),
    Full {
        radii: [f64; 4],
        #[serde(default)]
        smoothing: f64,
    },
}

impl From<CornersForm> for RawCorners {
    fn from(form: CornersForm) -> Self {
        let (radii, smoothing) = match form {
            CornersForm::Uniform(radius) => ([radius; 4], 0.0),
            CornersForm::Each(radii) => (radii, 0.0),
            CornersForm::Full { radii, smoothing } => (radii, smoothing),
        };
        Self { radii, smoothing }
    }
}

/// Auto layout of a container.
#[derive(Debug, Clone, Default, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawLayout {
    pub mode: String,
    pub wrap: bool,
    pub gap: f32,
    pub cross_gap: f32,
    pub padding: [f32; 4],
    pub main_align: String,
    pub cross_align: String,
    /// FigCraft takes a layout that does not say as one that includes them.
    #[serde(default = "on")]
    pub strokes_included: bool,
}

fn on() -> bool {
    true
}

/// How a child sizes itself inside an auto layout.
#[derive(Debug, Clone, Default, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawChildLayout {
    pub sizing_h: String,
    pub sizing_v: String,
    pub absolute: bool,
    pub min_w: Option<f32>,
    pub max_w: Option<f32>,
    pub min_h: Option<f32>,
    pub max_h: Option<f32>,
}

/// Where a layer holds on to its parent. FigCraft leaves the key out for `left` and `top`.
#[derive(Debug, Clone, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawConstraints {
    pub horizontal: String,
    pub vertical: String,
}

impl Default for RawConstraints {
    fn default() -> Self {
        Self {
            horizontal: "left".to_string(),
            vertical: "top".to_string(),
        }
    }
}

#[derive(Debug, Clone, Default, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawTextStyle {
    pub font_family: String,
    pub font_style: String,
    pub font_size: f32,
    pub line_height: LineHeightSpec,
    pub letter_spacing: Option<LetterSpacingSpec>,
    pub decoration: String,
    pub case: String,
    pub style_id: Option<String>,
}

/// A part of a text, from the character `start` to the one before `end`.
#[derive(Debug, Clone, Default, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawTextRun {
    pub start: usize,
    pub end: usize,
    pub style: RawTextStyle,
}

/// A shared style. Only a text style has a `style`.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawStyleEntry {
    pub id: String,
    pub name: String,
    pub description: String,
    #[serde(rename = "type")]
    pub style_type: String,
    pub style: Option<RawTextStyle>,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawVariables {
    pub collections: Vec<RawVariableCollection>,
    pub variables: Vec<RawVariable>,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawVariableCollection {
    pub id: String,
    pub name: String,
    pub modes: Vec<RawVariableMode>,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawVariableMode {
    pub id: String,
    pub name: String,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct RawVariable {
    pub id: String,
    pub name: String,
    pub collection: String,
    pub resolved_type: String,
    pub description: String,
    /// By mode id.
    pub values: BTreeMap<String, RawVariableValue>,
}

/// `color`, `number`, `string`, `boolean`, or `alias` with the id of another variable.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct RawVariableValue {
    #[serde(rename = "type")]
    pub value_type: String,
    pub value: Value,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct ImageIndexEntry {
    pub hash: String,
    pub width: u32,
    pub height: u32,
}
