//! FigCraft image filters. The formulas were fitted to renders of `figcraft-cli` 0.21.0 and match
//! them within 1/255.

use serde::{Deserialize, Serialize};

use crate::color::{linear_to_srgb, srgb_luma, srgb_to_linear, unorm8};
use crate::is_default;

/// Linear sRGB to the cone response of Oklab, where FigCraft applies exposure.
const RGB_TO_LMS: [[f32; 3]; 3] = [
    [0.412_221_46, 0.536_332_55, 0.051_445_995],
    [0.211_903_5, 0.680_699_5, 0.107_396_96],
    [0.088_302_46, 0.281_718_85, 0.629_978_7],
];
const LMS_TO_RGB: [[f32; 3]; 3] = [
    [4.076_741_7, -3.307_711_6, 0.230_969_94],
    [-1.268_438, 2.609_757_4, -0.341_319_38],
    [-0.004_196_086_3, -0.703_418_6, 1.707_614_7],
];

/// Exponent of the exposure shoulder.
const SHOULDER: f32 = 7.0 / 6.0;
/// Stops of gain in the shadows at an exposure of 1.
const STOPS: f32 = 6.0;
/// Shift of a channel at a temperature or tint of 1.
const BALANCE: f32 = 0.15;
/// Shift of pure white or black at a highlights or shadows of 1.
const TONE: f32 = 0.3;

/// Every filter runs from -1 to 1 and does nothing at 0.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct ImageFilterSpec {
    #[serde(skip_serializing_if = "is_default")]
    pub exposure: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub contrast: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub saturation: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub temperature: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub tint: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub highlights: f32,
    #[serde(skip_serializing_if = "is_default")]
    pub shadows: f32,
}

impl ImageFilterSpec {
    pub fn is_identity(&self) -> bool {
        is_default(self)
    }

    /// Percent of every active filter for the name of a baked file: `exp-20_sat-65`. Empty for the
    /// identity.
    pub fn cache_suffix(&self) -> String {
        let filters = [
            ("exp", self.exposure),
            ("con", self.contrast),
            ("sat", self.saturation),
            ("tmp", self.temperature),
            ("tnt", self.tint),
            ("hil", self.highlights),
            ("shd", self.shadows),
        ];
        let active = filters.iter().filter(|(_, value)| *value != 0.0);
        let parts: Vec<String> = active
            .map(|(name, value)| format!("{name}{}", percent(*value)))
            .collect();
        parts.join("_")
    }

    /// Filters one straight-alpha pixel. Alpha is untouched.
    pub fn apply_pixel_rgba8(&self, rgba: [u8; 4]) -> [u8; 4] {
        if self.is_identity() {
            return rgba;
        }
        let [r, g, b, a] = rgba;
        let [r, g, b] = self
            .apply_srgb([r, g, b].map(|c| f32::from(c) / 255.0))
            .map(unorm8);
        [r, g, b, a]
    }

    /// The order is FigCraft's. Only exposure clamps: the later steps may leave `0..=1` and come
    /// back.
    fn apply_srgb(&self, rgb: [f32; 3]) -> [f32; 3] {
        let exposed = expose(rgb, self.exposure);
        let contrasted = exposed.map(|c| 0.5 + (c - 0.5) * (1.0 + self.contrast));
        let grey = srgb_luma(contrasted);
        let [r, g, b] = contrasted.map(|c| grey + (c - grey) * (1.0 + self.saturation));
        let balanced = [
            r + BALANCE * self.temperature,
            g + BALANCE * self.tint,
            b - BALANCE * self.temperature,
        ];
        let light = srgb_luma(balanced).clamp(0.0, 1.0);
        let dark = 1.0 - light;
        let shift = TONE * (self.highlights * light * light + self.shadows * dark * dark);
        balanced.map(|c| c + shift)
    }
}

/// At most two decimals, so that filters a user can tell apart never share a file.
fn percent(value: f32) -> f64 {
    (f64::from(value) * 10_000.0).round() / 100.0
}

fn expose(rgb: [f32; 3], exposure: f32) -> [f32; 3] {
    if exposure == 0.0 {
        return rgb;
    }
    let gain = (STOPS * exposure * SHOULDER).exp2();
    let lms = transform(&RGB_TO_LMS, rgb.map(srgb_to_linear));
    let exposed = lms.map(|c| {
        let c = c.powf(SHOULDER);
        (gain * c / (1.0 + (gain - 1.0) * c)).powf(1.0 / SHOULDER)
    });
    transform(&LMS_TO_RGB, exposed).map(|c| linear_to_srgb(c.clamp(0.0, 1.0)))
}

fn transform(matrix: &[[f32; 3]; 3], v: [f32; 3]) -> [f32; 3] {
    matrix.map(|row| row.iter().zip(v).map(|(m, c)| m * c).sum())
}
