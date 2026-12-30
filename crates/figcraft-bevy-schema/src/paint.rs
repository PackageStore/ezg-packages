//! Fills and strokes. The opacity of a paint is already in the alpha of its colours.

use std::f32::consts::TAU;

use serde::{Deserialize, Serialize};

use crate::image_filter::ImageFilterSpec;
use crate::manifest::NineSliceSpec;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub enum FillSpec {
    Solid {
        srgb: [f32; 4],
        /// Ink over a picture: it goes through `veil_linear_rgba`.
        #[serde(default, skip_serializing_if = "std::ops::Not::not")]
        linear_veil_ink: bool,
    },
    /// `from` and `to` are fractions of the box.
    LinearGradient {
        from: [f32; 2],
        to: [f32; 2],
        stops: Vec<GradientStop>,
    },
    Image {
        asset_path: String,
        image_hash: String,
        scale_mode: ImageScaleMode,
        /// `[a, b, c, d, tx, ty]`: the point `(u, v)` of the box shows the point `(a u + c v + tx,
        /// b u + d v + ty)` of the image, both in fractions of their size.
        #[serde(default, skip_serializing_if = "Option::is_none")]
        crop_transform: Option<[f32; 6]>,
        /// Design units a pixel of the image is drawn at where it is tiled.
        #[serde(default = "unscaled", skip_serializing_if = "is_unscaled")]
        tile_scale: f32,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tint_srgb: Option<[f32; 4]>,
        /// Still to be applied: filters baked into the file are not listed.
        #[serde(default, skip_serializing_if = "ImageFilterSpec::is_identity")]
        filters: ImageFilterSpec,
    },
    NineSlice {
        asset_path: String,
        slice: NineSliceSpec,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tint_srgb: Option<[f32; 4]>,
        /// Still to be applied: filters baked into the file are not listed.
        #[serde(default, skip_serializing_if = "ImageFilterSpec::is_identity")]
        filters: ImageFilterSpec,
    },
    /// A part of the ellipse that fills the box, or of a ring in it.
    Arc {
        arc: ArcSpec,
        srgb: [f32; 4],
        /// As in `Solid`.
        #[serde(default, skip_serializing_if = "std::ops::Not::not")]
        linear_veil_ink: bool,
    },
}

/// Angles are in radians and grow clockwise from 3 o'clock, as in FigCraft. On an oval they are those
/// of the circle that it is stretched from.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
pub struct ArcSpec {
    pub start: f32,
    /// How far it goes on from there. At 0 or less nothing shows, at `TAU` or more all of it.
    pub sweep: f32,
    /// Of the hole, as a share of the outer radius. 0 without a hole.
    pub inner_radius: f32,
}

impl ArcSpec {
    /// Goes clockwise between two shares of a turn from 12 o'clock: `0.0, 0.25` ends at 3 o'clock and
    /// `0.75, 1.25` runs over the top. The hole stays.
    pub fn set_turns(&mut self, from: f32, to: f32) {
        self.start = (from - 0.25) * TAU;
        self.sweep = (to - from) * TAU;
    }
}

fn unscaled() -> f32 {
    1.0
}

fn is_unscaled(scale: &f32) -> bool {
    *scale == 1.0
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct GradientStop {
    pub position: f32,
    pub srgb: [f32; 4],
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum ImageScaleMode {
    Fill,
    Fit,
    Crop,
    Tile,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StrokeSpec {
    pub weight: f32,
    pub align: StrokeAlign,
    /// In JSON its fields stand beside the others.
    #[serde(flatten)]
    pub paint: StrokePaint,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum StrokePaint {
    Solid {
        srgb: [f32; 4],
    },
    /// `from` and `to` are fractions of the box, also where the stroke stands out of it.
    LinearGradient {
        from: [f32; 2],
        to: [f32; 2],
        stops: Vec<GradientStop>,
    },
}

impl StrokeSpec {
    pub fn solid(weight: f32, align: StrokeAlign, srgb: [f32; 4]) -> Self {
        Self {
            weight,
            align,
            paint: StrokePaint::Solid { srgb },
        }
    }

    pub fn is_gradient(&self) -> bool {
        matches!(self.paint, StrokePaint::LinearGradient { .. })
    }

    /// How far it reaches out of the box.
    pub fn outset(&self) -> f32 {
        match self.align {
            StrokeAlign::Inside => 0.0,
            StrokeAlign::Center => 0.5 * self.weight,
            StrokeAlign::Outside => self.weight,
        }
    }

    /// Whether it hides all that is under it where it is drawn at `opacity`.
    pub fn is_opaque(&self, opacity: f32) -> bool {
        let least = match &self.paint {
            StrokePaint::Solid { srgb } => srgb[3],
            StrokePaint::LinearGradient { stops, .. } => {
                let alphas = stops.iter().map(|stop| stop.srgb[3]);
                alphas.reduce(f32::min).unwrap_or(0.0)
            }
        };
        least * opacity >= 1.0
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum StrokeAlign {
    Inside,
    Center,
    Outside,
}

/// Shadow behind a box, or behind the ring of its stroke where it has no fill. It never shows through
/// what throws it.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct BoxShadowSpec {
    pub offset: [f32; 2],
    /// Twice the standard deviation of the blur.
    pub blur: f32,
    /// How much larger than the box it is, on every side.
    pub spread: f32,
    pub color_srgb: [f32; 4],
    /// Dark ink: it goes through `veil_linear_rgba`.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub linear_veil_ink: bool,
}

/// Shadow that the outline of a box throws into it: over its fills, under its stroke and its children.
/// Nothing of it leaves the box. A box without a fill has one too.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct InnerShadowSpec {
    pub offset: [f32; 2],
    /// Twice the standard deviation of the blur.
    pub blur: f32,
    /// How much further into the box it reaches, on every side.
    pub spread: f32,
    pub color_srgb: [f32; 4],
}
