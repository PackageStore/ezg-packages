//! `*.ui.json`: the node tree of a screen or a component.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::layout::{CornerRadii, LayoutSpec, TransformSpec};
use crate::paint::{BoxShadowSpec, FillSpec, InnerShadowSpec, StrokeSpec};
use crate::tokens::{TextOutlineSpec, TextStyleToken};
use crate::variant::VariantProps;
use crate::{is_default, is_on, on};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct UiTree {
    pub id: String,
    pub name: String,
    pub kind: UiTreeKind,
    pub design_size: [f32; 2],
    pub root: UiNode,
    /// Only a component set has them.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub variants: Vec<UiVariant>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum UiTreeKind {
    Screen,
    Component,
    ComponentSet,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct UiVariant {
    pub id: String,
    pub name: String,
    /// `State=Ready` is `{"State": "Ready"}`.
    pub props: VariantProps,
    pub root: UiNode,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct UiNode {
    pub id: String,
    pub name: String,
    pub node_kind: UiNodeKind,
    #[serde(default = "on", skip_serializing_if = "is_on")]
    pub visible: bool,
    #[serde(default = "opaque", skip_serializing_if = "is_opaque")]
    pub opacity: f32,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub clip_children: bool,
    pub layout: LayoutSpec,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub transform: Option<TransformSpec>,
    #[serde(default, skip_serializing_if = "CornerRadii::is_zero")]
    pub radii: CornerRadii,
    /// Bottom first.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub fills: Vec<FillSpec>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stroke: Option<StrokeSpec>,
    /// Bottom first.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub shadows: Vec<BoxShadowSpec>,
    /// Bottom first.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub inner_shadows: Vec<InnerShadowSpec>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub text: Option<TextSpec>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub bind: Option<BindSpec>,
    /// The `*.ui.json` of the set of a `ComponentVariantHost` that holds only the variant it shows,
    /// relative to the file that names it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub component_set_path: Option<String>,
    /// Whether a `ComponentVariantHost` has a width and a height of its own, other than those its
    /// variant has in the set. All its variants take them.
    #[serde(default, skip_serializing_if = "is_default")]
    pub resized: [bool; 2],
    /// Bottom first.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub children: Vec<UiNode>,
}

impl UiNode {
    /// A visible, opaque node that draws nothing yet.
    pub fn new(
        id: impl Into<String>,
        name: impl Into<String>,
        node_kind: UiNodeKind,
        layout: LayoutSpec,
    ) -> Self {
        Self {
            id: id.into(),
            name: name.into(),
            node_kind,
            visible: true,
            opacity: 1.0,
            clip_children: false,
            layout,
            transform: None,
            radii: CornerRadii::default(),
            fills: Vec::new(),
            stroke: None,
            shadows: Vec::new(),
            inner_shadows: Vec::new(),
            text: None,
            bind: None,
            component_set_path: None,
            resized: [false; 2],
            children: Vec::new(),
        }
    }
}

fn opaque() -> f32 {
    1.0
}

fn is_opaque(opacity: &f32) -> bool {
    *opacity == 1.0
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum UiNodeKind {
    Frame,
    Group,
    Shape,
    Image,
    NineSlice,
    Text,
    Instance,
    ComponentVariantHost,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TextSpec {
    pub characters: String,
    pub style: TextStyleToken,
    pub align_h: TextAlignH,
    pub align_v: TextAlignV,
    #[serde(default, skip_serializing_if = "crate::is_default")]
    pub leading_trim: LeadingTrim,
    pub auto_resize: TextAutoResize,
    pub color_srgb: [f32; 4],
    /// Wins over the outline of the style.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub outline: Option<TextOutlineSpec>,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TextAlignH {
    #[default]
    Left,
    Center,
    Right,
    Justified,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TextAlignV {
    #[default]
    Top,
    Middle,
    Bottom,
}

/// What `align_v` places in the box of a text.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum LeadingTrim {
    /// The lines with all of their height.
    #[default]
    None,
    /// The letters: from the top of the capitals of the first line to the baseline of the last.
    CapHeight,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TextAutoResize {
    #[default]
    None,
    Height,
    WidthAndHeight,
    /// Keeps its size and cuts off the lines that do not fit.
    Truncate,
}

/// What the game attaches to a node, read from its FigCraft `plugin_data`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct BindSpec {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub bind_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub control: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub state_group: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub role: Option<String>,
    /// The node gives its box only; the game draws what is in it.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub rect_only: bool,
    /// The node keeps its box and all that is in it, but shows no fill, stroke or shadow of its own.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub no_paint: bool,
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub interactive: bool,
    /// Game nodes the bridge leaves as they are.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub unity_or_bevy_keep: Vec<String>,
}

impl BindSpec {
    pub const KEY_BIND: &str = "bind";
    pub const KEY_CONTROL: &str = "control";
    pub const KEY_STATE: &str = "state";
    pub const KEY_ROLE: &str = "role";
    pub const KEY_RECT_ONLY: &str = "rectOnly";
    pub const KEY_NO_PAINT: &str = "noPaint";
    pub const KEY_INTERACTIVE: &str = "interactive";
    /// Comma-separated node names. The lists of both keys are joined.
    pub const KEYS_KEEP: [&str; 2] = ["unityKeep", "bevyKeep"];
    pub const ROLE_PLACEHOLDER: &str = "placeholder-not-exported";

    /// `None` when no key belongs to the bridge.
    pub fn from_plugin_data(plugin_data: &BTreeMap<String, String>) -> Option<Self> {
        let text = |key: &str| {
            let value = plugin_data.get(key)?.trim();
            (!value.is_empty()).then(|| value.to_string())
        };
        let flag = |key: &str| matches!(text(key).as_deref(), Some("1" | "true"));
        let keep = Self::KEYS_KEEP.into_iter().filter_map(text);
        let spec = Self {
            bind_id: text(Self::KEY_BIND),
            control: text(Self::KEY_CONTROL),
            state_group: text(Self::KEY_STATE),
            role: text(Self::KEY_ROLE),
            rect_only: flag(Self::KEY_RECT_ONLY),
            no_paint: flag(Self::KEY_NO_PAINT),
            interactive: flag(Self::KEY_INTERACTIVE),
            unity_or_bevy_keep: keep.flat_map(|list| names(&list)).collect(),
        };
        (spec != Self::default()).then_some(spec)
    }

    pub fn is_placeholder_skipped(&self) -> bool {
        self.role.as_deref() == Some(Self::ROLE_PLACEHOLDER)
    }
}

fn names(list: &str) -> Vec<String> {
    list.split(',')
        .map(str::trim)
        .filter(|name| !name.is_empty())
        .map(String::from)
        .collect()
}
