//! Paints, strokes and effects of a layer. The ones FigCraft draws again are written back as it wrote them.

use figcraft_bevy_schema::GradientStop;
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct RawColor {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}

impl RawColor {
    pub const WHITE: Self = Self {
        r: 1.0,
        g: 1.0,
        b: 1.0,
        a: 1.0,
    };

    /// With the opacity of the paint in its alpha.
    pub fn srgb(&self, opacity: f32) -> [f32; 4] {
        [self.r, self.g, self.b, self.a * opacity]
    }
}

/// A paint of a fill or a stroke: `solid`, `gradient` or `image`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct RawFill {
    #[serde(rename = "type")]
    pub fill_type: String,
    pub visible: bool,
    pub opacity: f32,
    #[serde(skip_serializing_if = "String::is_empty")]
    pub blend: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub color: Option<RawColor>,

    #[serde(rename = "kind", skip_serializing_if = "Option::is_none")]
    pub gradient_kind: Option<String>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub stops: Vec<RawGradientStop>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub from: Option<[f32; 2]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub to: Option<[f32; 2]>,
    /// Second axis of a gradient that is not linear.
    #[serde(rename = "width", skip_serializing_if = "Option::is_none")]
    pub gradient_width: Option<[f32; 2]>,

    /// SHA-256 of the picture, its name under `images/`.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub image: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub scale_mode: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub scale: Option<f32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rotation: Option<f32>,
    /// Maps the unit square of the layer to the unit square of the picture.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub crop: Option<[f64; 6]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub filters: Option<RawImageFilters>,
}

impl Default for RawFill {
    fn default() -> Self {
        Self {
            fill_type: String::new(),
            visible: true,
            opacity: 1.0,
            blend: String::new(),
            color: None,
            gradient_kind: None,
            stops: Vec::new(),
            from: None,
            to: None,
            gradient_width: None,
            image: None,
            scale_mode: None,
            scale: None,
            rotation: None,
            crop: None,
            filters: None,
        }
    }
}

impl RawFill {
    /// The colour of a solid paint.
    pub fn solid(&self) -> Option<[f32; 4]> {
        let color = self.color.filter(|_| self.fill_type == "solid")?;
        Some(color.srgb(self.opacity))
    }

    /// Start, end and stops of a linear gradient.
    pub fn linear_gradient(&self) -> Option<([f32; 2], [f32; 2], Vec<GradientStop>)> {
        let is_linear = self.gradient_kind.as_deref() == Some("linear");
        let (from, to) = (self.from.filter(|_| is_linear)?, self.to?);
        let stops = self.stops.iter().map(|stop| GradientStop {
            position: stop.position,
            srgb: stop.color.srgb(self.opacity),
        });
        Some((from, to, stops.collect()))
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct RawGradientStop {
    pub position: f32,
    pub color: RawColor,
}

/// Every filter runs from -1 to 1 and does nothing at 0. FigCraft writes all of them on every image fill.
pub type RawImageFilters = figcraft_bevy_schema::ImageFilterSpec;

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct RawStroke {
    pub weight: f64,
    #[serde(skip_serializing_if = "String::is_empty")]
    pub align: String,
    pub dashes: Vec<f64>,
    #[serde(skip_serializing_if = "String::is_empty")]
    pub join: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub miter_limit: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cap_start: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cap_end: Option<String>,
    /// Weights by side, where they differ.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub sides: Option<Value>,
}

impl RawStroke {
    /// How far the stroke stands out of the edge it follows.
    pub fn outset(&self) -> f64 {
        match self.align.as_str() {
            "outside" => self.weight,
            "center" => self.weight / 2.0,
            _ => 0.0,
        }
    }
}

#[derive(Debug, Clone, Default, PartialEq, Deserialize)]
#[serde(default)]
pub struct RawEffect {
    #[serde(rename = "type")]
    pub effect_type: String,
    pub color: RawColor,
    pub offset: [f32; 2],
    pub radius: f32,
    pub spread: f32,
    pub visible: bool,
}

impl RawEffect {
    pub fn is_shadow(&self) -> bool {
        self.effect_type.ends_with("Shadow")
    }

    /// Only a shadow has a colour.
    pub fn is_seen(&self) -> bool {
        self.visible && (self.color.a > 0.0 || !self.is_shadow())
    }
}
