//! Design colours as Bevy colours.

use bevy::prelude::*;
use figcraft_bevy_schema::{
    is_ink, linear_icon_tint, srgb_luma, veil_alpha_for_linear, veil_linear_rgba,
};

/// Brightness of a light ground, where the density of dark letters or of a dark group on it is exact.
pub(crate) const LIGHT: f32 = 0.6;
/// As `LIGHT`, of the dark plates that hold light letters.
const DARK: f32 = 0.2;

pub(crate) fn color([r, g, b, a]: [f32; 4], opacity: f32) -> Color {
    Color::srgba(r, g, b, a * opacity)
}

/// Ink over a picture, as near to what FigCraft shows as one colour gets. Neither its colour nor its
/// alpha is that of the design.
pub(crate) fn veil([r, g, b, a]: [f32; 4], opacity: f32) -> Color {
    let [red, green, blue, alpha] = veil_linear_rgba([r, g, b], a * opacity);
    Color::linear_rgba(red, green, blue, alpha)
}

/// The colour of a text, as dense in linear light as FigCraft shows it.
pub(crate) fn text_ink(srgb: [f32; 4], opacity: f32) -> Color {
    let [r, g, b, a] = srgb;
    let alpha = veil_alpha_for_linear(srgb_luma([r, g, b]), a * opacity, ground_of(srgb));
    Color::srgba(r, g, b, alpha)
}

/// Brightness of what a text of this colour stands on: letters stand out from their ground.
pub(crate) fn ground_of([r, g, b, _]: [f32; 4]) -> f32 {
    if is_ink([r, g, b]) { LIGHT } else { DARK }
}

/// `ImageNode::color` that shows an icon drawn in `source_srgb` in `target_srgb`.
pub fn icon_tint(source_srgb: [f32; 3], target_srgb: [f32; 4]) -> Color {
    let [r, g, b, alpha] = target_srgb;
    let [red, green, blue] = linear_icon_tint(source_srgb, [r, g, b]);
    Color::linear_rgba(red, green, blue, alpha)
}
