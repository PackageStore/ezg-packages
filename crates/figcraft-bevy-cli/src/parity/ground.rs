//! What stands behind a design that is not opaque.

use anyhow::Result;
use figcraft_bevy_schema::{linear_to_srgb, srgb_to_linear};
use image::{Rgb, RgbImage, Rgba, RgbaImage};

use super::{Region, ensure_same_size};

/// The design over one colour.
pub fn flatten(design: &RgbaImage, background: [u8; 3]) -> RgbImage {
    RgbImage::from_fn(design.width(), design.height(), |x, y| {
        Rgb(mix(design.get_pixel(x, y), background))
    })
}

/// The design over the ground that brings each pixel closest to `game`. A capture does not tell the ground: the UI is
/// on it already. So an open pixel is that of the game, an opaque one is that of the design, and one between them only
/// differs where no ground at all gives the colour of the game.
pub fn over_game(design: &RgbaImage, game: &RgbImage) -> Result<RgbImage> {
    over_nearest(design, game, |pixel| mix(pixel, [255; 3]))
}

/// As `over_game`, for a game that mixes in linear light, as Bevy does. That is never darker than in sRGB, so what lies
/// between sRGB over black and linear light over white holds the colours of both.
pub fn over_linear_game(design: &RgbaImage, game: &RgbImage) -> Result<RgbImage> {
    over_nearest(design, game, linear_over_white)
}

fn over_nearest(
    design: &RgbaImage,
    game: &RgbImage,
    over_white: impl Fn(&Rgba<u8>) -> [u8; 3],
) -> Result<RgbImage> {
    ensure_same_size(design.dimensions(), game.dimensions())?;
    Ok(RgbImage::from_fn(game.width(), game.height(), |x, y| {
        let pixel = design.get_pixel(x, y);
        let (darkest, brightest) = (mix(pixel, [0; 3]), over_white(pixel));
        let seen = game.get_pixel(x, y).0;
        Rgb(std::array::from_fn(|i| {
            seen[i].clamp(darkest[i], brightest[i])
        }))
    }))
}

/// Whether the design draws anything in `region`.
pub fn is_covered(design: &RgbaImage, region: &Region) -> bool {
    let mut rows = region.y..region.y + region.height;
    rows.any(|y| (region.x..region.x + region.width).any(|x| design.get_pixel(x, y).0[3] > 0))
}

/// As FigCraft mixes: in sRGB.
fn mix(design: &Rgba<u8>, ground: [u8; 3]) -> [u8; 3] {
    let [colour @ .., alpha] = design.0;
    let part = f32::from(alpha) / 255.0;
    std::array::from_fn(|i| {
        let mixed = f32::from(colour[i]) * part + f32::from(ground[i]) * (1.0 - part);
        mixed.round() as u8
    })
}

fn linear_over_white(design: &Rgba<u8>) -> [u8; 3] {
    let [colour @ .., alpha] = design.0;
    let part = f32::from(alpha) / 255.0;
    colour.map(|it| {
        let mixed = srgb_to_linear(f32::from(it) / 255.0) * part + 1.0 - part;
        (linear_to_srgb(mixed) * 255.0).round() as u8
    })
}
