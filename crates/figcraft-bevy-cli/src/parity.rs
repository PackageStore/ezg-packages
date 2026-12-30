//! Compares a picture of the game with the design it was exported from.

mod design;
mod ground;
mod score;
mod sheet;
mod unshown;

use std::str::FromStr;

use anyhow::{Result, bail, ensure};

pub use design::DesignLayer;
pub use ground::{flatten, is_covered, over_game, over_linear_game};
pub use score::{compare, compare_where};
pub use sheet::{sheet, write_webp};

/// How many of the bad tiles a report names.
const WORST_TILES: usize = 5;

/// A part of a picture, in pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Region {
    pub x: u32,
    pub y: u32,
    pub width: u32,
    pub height: u32,
}

impl Region {
    pub fn meets(&self, other: &Self) -> bool {
        self.x < other.x + other.width
            && other.x < self.x + self.width
            && self.y < other.y + other.height
            && other.y < self.y + self.height
    }

    fn area(&self) -> f64 {
        f64::from(self.width * self.height)
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Tile {
    pub region: Region,
    pub ssim: f64,
}

#[derive(Debug, Clone)]
pub struct Parity {
    /// Mean over the pixels of all `tiles`. 1 is the same picture.
    pub ssim: f64,
    /// Those that are scored, row by row.
    pub tiles: Vec<Tile>,
    /// Mean and largest difference of a channel in `tiles`, of 255.
    pub mean_delta: f64,
    pub max_delta: u8,
}

impl Parity {
    /// The tiles below `min_ssim`, the worst first.
    pub fn bad_tiles(&self, min_ssim: f64) -> Vec<Tile> {
        let mut tiles = self.tiles.clone();
        tiles.retain(|tile| tile.ssim < min_ssim);
        tiles.sort_by(|a, b| a.ssim.total_cmp(&b.ssim));
        tiles
    }

    /// The worst tiles, one a line, then the scores.
    pub fn report(&self, min_ssim: f64) -> String {
        let bad = self.bad_tiles(min_ssim);
        let line =
            |Tile { region, ssim }: &Tile| format!("  {ssim:.4} at {},{}\n", region.x, region.y);
        let worst: String = bad.iter().take(WORST_TILES).map(line).collect();
        format!(
            "{worst}SSIM {:.4}, {} of {} tiles below {min_ssim}, channels differ by {:.2} on average and {} at most",
            self.ssim,
            bad.len(),
            self.tiles.len(),
            self.mean_delta,
            self.max_delta,
        )
    }

    /// Whether the whole picture reaches `min_ssim` with at most `max_bad_tiles` below it, any number when `None`.
    pub fn passes(&self, min_ssim: f64, max_bad_tiles: Option<usize>) -> bool {
        self.ssim >= min_ssim
            && max_bad_tiles.is_none_or(|most| self.bad_tiles(min_ssim).len() <= most)
    }
}

fn ensure_same_size(design: (u32, u32), game: (u32, u32)) -> Result<()> {
    ensure!(
        design == game,
        "the design is {} x {} pixels, the game {} x {}",
        design.0,
        design.1,
        game.0,
        game.1
    );
    Ok(())
}

/// `X,Y,WIDTH,HEIGHT`
impl FromStr for Region {
    type Err = anyhow::Error;

    fn from_str(text: &str) -> Result<Self> {
        let numbers: Vec<u32> = text
            .split(',')
            .map(|it| it.trim().parse())
            .collect::<Result<_, _>>()?;
        let [x, y, width, height] = numbers[..] else {
            bail!("a region is X,Y,WIDTH,HEIGHT");
        };
        ensure!(width > 0 && height > 0, "the region is empty");
        Ok(Self {
            x,
            y,
            width,
            height,
        })
    }
}
