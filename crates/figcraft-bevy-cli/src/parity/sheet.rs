//! The proof picture: design, game and difference side by side.

use std::path::Path;

use anyhow::{Result, ensure};
use image::codecs::webp::WebPEncoder;
use image::imageops::{self, FilterType};
use image::{ExtendedColorType, Rgb, RgbImage};

use super::{Parity, Region};
use crate::files::write;

/// How much brighter than the difference the third panel of a sheet is.
const DIFF_GAIN: u8 = 4;
const PAPER: Rgb<u8> = Rgb([24, 24, 28]);
const INK: Rgb<u8> = Rgb([255, 255, 255]);
const MARK: Rgb<u8> = Rgb([255, 0, 200]);

const LETTERS: &str = "0123456789.ABCDEFGIMRSTVXY";
/// A digit for each row of dots, from the top.
const SHAPES: [u16; LETTERS.len()] = [
    0o75557, 0o26227, 0o71747, 0o71717, 0o55711, 0o74717, 0o74757, 0o71122, 0o75757, 0o75717,
    0o00002, 0o25755, 0o65656, 0o34443, 0o65556, 0o74647, 0o74644, 0o34553, 0o72227, 0o57755,
    0o65655, 0o34216, 0o72222, 0o55552, 0o55255, 0o55222,
];

/// Design, game and difference side by side, each region of `zooms` twice as large below them. A
/// frame marks the bad tiles of `min_ssim`.
pub fn sheet(
    [design, game]: [&RgbImage; 2],
    parity: &Parity,
    min_ssim: f64,
    zooms: &[Region],
) -> Result<RgbImage> {
    let (width, height) = design.dimensions();
    let mut diff = RgbImage::from_fn(width, height, |x, y| {
        let (a, b) = (design.get_pixel(x, y).0, game.get_pixel(x, y).0);
        Rgb(std::array::from_fn(|i| {
            a[i].abs_diff(b[i]).saturating_mul(DIFF_GAIN)
        }))
    });
    for tile in parity.bad_tiles(min_ssim) {
        frame(&mut diff, tile.region);
    }
    for zoom in zooms {
        ensure!(
            zoom.x + zoom.width <= width
                && zoom.y + zoom.height <= height
                && 2 * zoom.width <= width,
            "the region {zoom:?} does not fit: at most half of {width} x {height} wide"
        );
    }

    let dot = (width / 90).clamp(1, 8);
    let (gap, head) = (2 * dot, 9 * dot);
    let strips: u32 = zooms.iter().map(|zoom| gap + 2 * zoom.height).sum();
    let mut sheet = RgbImage::from_pixel(3 * width + 2 * gap, head + height + strips, PAPER);
    let titles = [
        "FIGCRAFT".to_string(),
        "BEVY".to_string(),
        format!("DIFF X{DIFF_GAIN} SSIM {:.4}", parity.ssim),
    ];
    for (i, (panel, title)) in [design, game, &diff].into_iter().zip(titles).enumerate() {
        let left = i as u32 * (width + gap);
        print(&mut sheet, &title, left + gap, 2 * dot, dot);
        imageops::replace(&mut sheet, panel, left.into(), head.into());
        let mut top = head + height + gap;
        for zoom in zooms {
            let part = imageops::crop_imm(panel, zoom.x, zoom.y, zoom.width, zoom.height);
            let (w, h) = (2 * zoom.width, 2 * zoom.height);
            let part = imageops::resize(&part.to_image(), w, h, FilterType::Nearest);
            imageops::replace(&mut sheet, &part, left.into(), top.into());
            top += h + gap;
        }
    }
    Ok(sheet)
}

fn frame(picture: &mut RgbImage, region: Region) {
    let (right, bottom) = (region.x + region.width - 1, region.y + region.height - 1);
    for x in region.x..=right {
        picture.put_pixel(x, region.y, MARK);
        picture.put_pixel(x, bottom, MARK);
    }
    for y in region.y..=bottom {
        picture.put_pixel(region.x, y, MARK);
        picture.put_pixel(right, y, MARK);
    }
}

/// Letters of 3 x 5 dots with a dot between them.
fn print(sheet: &mut RgbImage, words: &str, left: u32, top: u32, dot: u32) {
    for (at, letter) in words.chars().enumerate() {
        let Some(shape) = LETTERS.find(letter).map(|i| SHAPES[i]) else {
            continue;
        };
        for bit in (0..15).filter(|bit| shape >> (14 - bit) & 1 == 1) {
            let x = left + (4 * at as u32 + bit % 3) * dot;
            let y = top + bit / 3 * dot;
            let ink = RgbImage::from_pixel(dot, dot, INK);
            imageops::replace(sheet, &ink, x.into(), y.into());
        }
    }
}

/// Proof pictures are WebP, without loss.
pub fn write_webp(path: &Path, picture: &RgbImage) -> Result<()> {
    let extension = path.extension().and_then(|it| it.to_str());
    ensure!(extension == Some("webp"), "{} is no .webp", path.display());
    let mut bytes = Vec::new();
    let (width, height) = picture.dimensions();
    WebPEncoder::new_lossless(&mut bytes).encode(
        picture,
        width,
        height,
        ExtendedColorType::Rgb8,
    )?;
    write(path, &bytes)
}
