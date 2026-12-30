//! Boxes and auto layout, in units of the design frame.

use serde::{Deserialize, Serialize};

use crate::{is_default, is_on, on};

/// Portrait design frame, the one of an export that names no other. Its `y = 0` is the top edge of the safe area.
pub const DESIGN_FRAME: [f32; 2] = [1080.0, 2400.0];

/// Relative to the parent node.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
pub struct Rect {
    pub x: f32,
    pub y: f32,
    pub width: f32,
    pub height: f32,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
pub struct Edges {
    pub top: f32,
    pub right: f32,
    pub bottom: f32,
    pub left: f32,
}

/// FigCraft lists padding as `[top, right, bottom, left]`.
impl From<[f32; 4]> for Edges {
    fn from([top, right, bottom, left]: [f32; 4]) -> Self {
        Self {
            top,
            right,
            bottom,
            left,
        }
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
pub struct CornerRadii {
    pub top_left: f32,
    pub top_right: f32,
    pub bottom_right: f32,
    pub bottom_left: f32,
}

impl CornerRadii {
    pub const fn all(radius: f32) -> Self {
        Self {
            top_left: radius,
            top_right: radius,
            bottom_right: radius,
            bottom_left: radius,
        }
    }

    pub fn is_zero(&self) -> bool {
        is_default(self)
    }

    /// As drawn on a box of `size`, see [`fitted_radii`].
    pub fn fitted(self, size: [f32; 2]) -> Self {
        let radii = <[f32; 4]>::from(self).map(f64::from);
        fitted_radii(radii, size.map(f64::from))
            .map(|radius| radius as f32)
            .into()
    }
}

/// The radii that FigCraft, like CSS, draws on a box of `size`, both in the order top left, top right, bottom right,
/// bottom left. One corner may take more than half of a side. Only when two do not fit on theirs, all four shrink alike.
pub fn fitted_radii(radii: [f64; 4], [width, height]: [f64; 2]) -> [f64; 4] {
    if width.min(height) <= 0.0 {
        return [0.0; 4];
    }
    let radii = radii.map(|radius| radius.max(0.0));
    let [tl, tr, br, bl] = radii;
    let sides = [
        width / (tl + tr),
        height / (tr + br),
        width / (br + bl),
        height / (bl + tl),
    ];
    let fit = sides.into_iter().fold(1.0, f64::min);
    radii.map(|radius| radius * fit)
}

/// FigCraft lists radii as `[top_left, top_right, bottom_right, bottom_left]`.
impl From<[f32; 4]> for CornerRadii {
    fn from([top_left, top_right, bottom_right, bottom_left]: [f32; 4]) -> Self {
        Self {
            top_left,
            top_right,
            bottom_right,
            bottom_left,
        }
    }
}

impl From<CornerRadii> for [f32; 4] {
    fn from(radii: CornerRadii) -> Self {
        [
            radii.top_left,
            radii.top_right,
            radii.bottom_right,
            radii.bottom_left,
        ]
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum HConstraint {
    #[default]
    Left,
    Right,
    Center,
    LeftRight,
    Scale,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum VConstraint {
    #[default]
    Top,
    Bottom,
    Center,
    TopBottom,
    Scale,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Constraints {
    pub horizontal: HConstraint,
    pub vertical: VConstraint,
}

/// Edge of the safe area a node keeps its distance to when the screen is taller or shorter than the
/// design frame.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum SafeAreaAnchor {
    #[default]
    Top,
    Bottom,
    Stretch,
    Center,
}

impl From<VConstraint> for SafeAreaAnchor {
    fn from(vertical: VConstraint) -> Self {
        match vertical {
            VConstraint::Top => Self::Top,
            VConstraint::Bottom => Self::Bottom,
            VConstraint::Center => Self::Center,
            VConstraint::TopBottom | VConstraint::Scale => Self::Stretch,
        }
    }
}

/// How a node holds on to a parent that does not lay it out.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Pin {
    pub constraints: Constraints,
    pub safe_area_anchor: SafeAreaAnchor,
}

impl From<Constraints> for Pin {
    fn from(constraints: Constraints) -> Self {
        Self {
            constraints,
            safe_area_anchor: constraints.vertical.into(),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum FlexDir {
    Row,
    Column,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum MainAlign {
    #[default]
    Min,
    Center,
    Max,
    SpaceBetween,
    SpaceAround,
    SpaceEvenly,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum CrossAlign {
    #[default]
    Min,
    Center,
    Max,
    Baseline,
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum AxisSizing {
    Fixed(f32),
    Hug,
    Fill,
}

/// What the auto layout may not go below or above.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct SizeLimits {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub min_width: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub max_width: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub min_height: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub max_height: Option<f32>,
}

/// Scales a box, then turns it, both around its middle. Its `Rect` is the one before that.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct TransformSpec {
    /// Clockwise, in radians.
    pub rotation: f32,
    pub scale: [f32; 2],
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "mode", rename_all = "camelCase")]
pub enum LayoutSpec {
    /// Placed by its own rect.
    Absolute {
        rect: Rect,
        constraints: Constraints,
        safe_area_anchor: SafeAreaAnchor,
    },
    /// Lays out its children.
    Flex {
        direction: FlexDir,
        wrap: bool,
        gap: f32,
        cross_gap: f32,
        padding: Edges,
        /// Whether an inside stroke takes room next to the padding.
        #[serde(default = "on", skip_serializing_if = "is_on")]
        strokes_included: bool,
        main_align: MainAlign,
        cross_align: CrossAlign,
        width_sizing: AxisSizing,
        height_sizing: AxisSizing,
        #[serde(default, skip_serializing_if = "is_default")]
        limits: SizeLimits,
        rect: Rect,
        /// `None` when the parent's auto layout places the node.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        pin: Option<Pin>,
    },
    /// Placed by the auto layout of its parent, without one of its own.
    FlowItem {
        width_sizing: AxisSizing,
        height_sizing: AxisSizing,
        #[serde(default, skip_serializing_if = "is_default")]
        limits: SizeLimits,
        rect: Rect,
    },
}

impl LayoutSpec {
    pub fn absolute(rect: Rect, constraints: Constraints) -> Self {
        Self::Absolute {
            rect,
            constraints,
            safe_area_anchor: constraints.vertical.into(),
        }
    }

    /// Box of the node in the design file.
    pub fn rect(&self) -> Rect {
        match self {
            Self::Absolute { rect, .. } | Self::Flex { rect, .. } | Self::FlowItem { rect, .. } => {
                *rect
            }
        }
    }

    /// `None` when the parent's auto layout places the node.
    pub fn pin(&self) -> Option<Pin> {
        match *self {
            Self::Absolute {
                constraints,
                safe_area_anchor,
                ..
            } => Some(Pin {
                constraints,
                safe_area_anchor,
            }),
            Self::Flex { pin, .. } => pin,
            Self::FlowItem { .. } => None,
        }
    }

    pub fn limits(&self) -> SizeLimits {
        match *self {
            Self::Absolute { .. } => SizeLimits::default(),
            Self::Flex { limits, .. } | Self::FlowItem { limits, .. } => limits,
        }
    }
}
