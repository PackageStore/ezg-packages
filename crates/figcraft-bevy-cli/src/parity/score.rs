//! SSIM as Wang et al. (2004) define it: a Gaussian window of 11 pixels over the luma.

use anyhow::{Result, ensure};
use image::{Rgb, RgbImage};

use super::{Parity, Region, Tile, ensure_same_size};

const SIGMA: f32 = 1.5;
const REACH: usize = 5;
const C1: f32 = (0.01 * 255.0) * (0.01 * 255.0);
const C2: f32 = (0.03 * 255.0) * (0.03 * 255.0);

/// Both pictures have to be of one size. `tile` is the side of a tile.
pub fn compare(design: &RgbImage, game: &RgbImage, tile: u32) -> Result<Parity> {
    compare_where(design, game, tile, |_| true)
}

/// Compares only the tiles that `is_scored`. One without any is an error, or it would pass.
pub fn compare_where(
    design: &RgbImage,
    game: &RgbImage,
    tile: u32,
    is_scored: impl Fn(&Region) -> bool,
) -> Result<Parity> {
    let (width, height) = design.dimensions();
    ensure_same_size((width, height), game.dimensions())?;
    ensure!(tile > 0 && width > 0 && height > 0, "nothing to compare");
    let (regions, unscored): (Vec<_>, Vec<_>) =
        regions_of(width, height, tile).partition(is_scored);
    ensure!(
        !regions.is_empty(),
        "nothing to compare: the design shows nothing there"
    );

    // The window of a pixel reaches over the edge of its tile, and what is there has no score.
    let mut design = design.clone();
    for (x, y) in unscored.iter().flat_map(pixels_of) {
        design.put_pixel(x, y, *game.get_pixel(x, y));
    }
    let scores = ssim_map(&design, game);
    let score = |(x, y)| f64::from(scores[(y * width + x) as usize]);
    let tiles = regions.iter().map(|region| Tile {
        region: *region,
        ssim: pixels_of(region).map(score).sum::<f64>() / region.area(),
    });
    let tiles: Vec<Tile> = tiles.collect();
    let area: f64 = regions.iter().map(Region::area).sum();
    let total: f64 = tiles.iter().map(|it| it.ssim * it.region.area()).sum();

    let deltas = || {
        regions.iter().flat_map(pixels_of).flat_map(|(x, y)| {
            let (a, b) = (design.get_pixel(x, y).0, game.get_pixel(x, y).0);
            std::array::from_fn::<u8, 3, _>(|i| a[i].abs_diff(b[i]))
        })
    };
    Ok(Parity {
        ssim: total / area,
        tiles,
        mean_delta: deltas().map(f64::from).sum::<f64>() / (3.0 * area),
        max_delta: deltas().max().unwrap_or_default(),
    })
}

/// The tiles of a picture, row by row. Those at its right and lower edge may be smaller.
fn regions_of(width: u32, height: u32, tile: u32) -> impl Iterator<Item = Region> {
    let row = move |y| {
        (0..width).step_by(tile as usize).map(move |x| Region {
            x,
            y,
            width: tile.min(width - x),
            height: tile.min(height - y),
        })
    };
    (0..height).step_by(tile as usize).flat_map(row)
}

fn pixels_of(region: &Region) -> impl Iterator<Item = (u32, u32)> + use<> {
    let Region {
        x,
        y,
        width,
        height,
    } = *region;
    (y..y + height).flat_map(move |y| (x..x + width).map(move |x| (x, y)))
}

fn ssim_map(a: &RgbImage, b: &RgbImage) -> Vec<f32> {
    let width = a.width() as usize;
    let [a, b] = [a, b].map(luma);
    let mean_of = |x: &[f32], y: &[f32]| {
        blur(
            &x.iter().zip(y).map(|(x, y)| x * y).collect::<Vec<_>>(),
            width,
        )
    };
    let (mean_a, mean_b) = (blur(&a, width), blur(&b, width));
    let (aa, bb, ab) = (mean_of(&a, &a), mean_of(&b, &b), mean_of(&a, &b));
    (0..a.len())
        .map(|i| {
            let (ma, mb) = (mean_a[i], mean_b[i]);
            let spread = aa[i] - ma * ma + bb[i] - mb * mb;
            let shared = ab[i] - ma * mb;
            (2.0 * ma * mb + C1) * (2.0 * shared + C2) / ((ma * ma + mb * mb + C1) * (spread + C2))
        })
        .collect()
}

fn luma(picture: &RgbImage) -> Vec<f32> {
    let weigh = |it: &Rgb<u8>| {
        let [r, g, b] = it.0.map(f32::from);
        0.299 * r + 0.587 * g + 0.114 * b
    };
    picture.pixels().map(weigh).collect()
}

/// The edge pixels go on outside the picture.
fn blur(plane: &[f32], width: usize) -> Vec<f32> {
    let weights: [f32; 2 * REACH + 1] = std::array::from_fn(|i| {
        let distance = i as f32 - REACH as f32;
        (-distance * distance / (2.0 * SIGMA * SIGMA)).exp()
    });
    let total: f32 = weights.iter().sum();
    let weights = weights.map(|weight| weight / total);
    let near = |at: usize, step: usize, end: usize| (at + step).saturating_sub(REACH).min(end - 1);

    let mut across = vec![0.0; plane.len()];
    for (row, out) in plane.chunks(width).zip(across.chunks_mut(width)) {
        for (x, out) in out.iter_mut().enumerate() {
            let near = weights
                .iter()
                .enumerate()
                .map(|(i, w)| w * row[near(x, i, width)]);
            *out = near.sum();
        }
    }
    let height = plane.len() / width;
    let mut down = vec![0.0; plane.len()];
    for (y, out) in down.chunks_mut(width).enumerate() {
        for (i, weight) in weights.iter().enumerate() {
            let from = near(y, i, height) * width;
            let row = &across[from..from + width];
            out.iter_mut()
                .zip(row)
                .for_each(|(out, it)| *out += weight * it);
        }
    }
    down
}
