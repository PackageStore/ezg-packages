//! The rounded edges of a shape made of art, measured in its pixels: the silhouette and the painted window of a plate.

use std::f64::consts::PI;

use image::{RgbaImage, imageops};

use crate::geometry::Bounds;

/// Pixels per design unit a picture is measured at, unless that makes it larger than `MAX_SIDE`.
const SCALE: f64 = 4.0;
const MAX_SIDE: f64 = 1024.0;
/// How far two colours of one painted window lie apart, summed over the channels.
const WINDOW_SPREAD: i32 = 40;
/// Mean distance, in design units, of an edge from the arc it is read as. Studs and spikes lie further off.
const ARC_MISS: f64 = 1.1;
/// Radii of one box differ by at most this many design units, or this part of the largest.
const RADIUS_SPREAD: f64 = 3.0;
const RADIUS_SPREAD_PART: f64 = 0.12;
/// Smaller than this, in design units, nothing is a box.
const MIN_SIDE: f64 = 2.0;
/// What an arc of radius 1 leaves empty in its corner.
const ARC_GAP: f64 = 1.0 - PI / 4.0;

/// Radii in the order top left, top right, bottom right, bottom left.
#[derive(Debug, Clone, PartialEq)]
pub struct Contour {
    pub bounds: Bounds,
    pub radii: [f64; 4],
}

/// A contour as measured: insets (left, top, right, bottom) from the edges of the picture, and its radii.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Measured {
    pub insets: [f64; 4],
    pub radii: [f64; 4],
}

impl Measured {
    pub fn placed_in(&self, bounds: &Bounds) -> Contour {
        Contour {
            bounds: bounds.inset(self.insets),
            radii: self.radii,
        }
    }
}

/// A picture at the size it is drawn, ready to measure.
pub struct Render {
    pixels: RgbaImage,
    scale: f64,
}

impl Render {
    pub fn new(picture: &RgbaImage, [width, height]: [f64; 2]) -> Self {
        let scale = SCALE.min(MAX_SIDE / width.max(height));
        let side = |units: f64| (units * scale).round().max(1.0) as u32;
        let pixels = imageops::resize(
            picture,
            side(width),
            side(height),
            imageops::FilterType::Triangle,
        );
        Self { pixels, scale }
    }

    /// The edge of what is not transparent, inside a box with these corners. `None` when it is no rounded box.
    pub fn silhouette(&self, corners: [f64; 4]) -> Option<Measured> {
        let half = self.pixels.pixels().map(|pixel| pixel.0[3]).max()? / 2;
        let (width, height) = self.pixels.dimensions();
        let corners = corners.map(|radius| radius * self.scale);
        let mask = Mask::new(width, height, |x, y| {
            self.pixels.get_pixel(x, y).0[3] > half
                && is_in_rounded_box(x, y, [width, height], corners)
        });
        mask.measure(self.scale)
    }

    /// The area of one colour around the centre: what a plate frames. The frame is equally wide on all sides;
    /// what stands in further is a painted shade.
    pub fn window(&self) -> Option<Measured> {
        let mut found = self.flood_from_centre().measure(self.scale)?;
        found.insets.sort_by(f64::total_cmp);
        let median = (found.insets[1] + found.insets[2]) / 2.0;
        Some(Measured {
            insets: [median; 4],
            radii: found.radii,
        })
    }

    fn flood_from_centre(&self) -> Mask {
        let (width, height) = self.pixels.dimensions();
        let start = (width / 2, height / 2);
        let [r, g, b, _] = self.pixels.get_pixel(start.0, start.1).0.map(i32::from);
        let is_near = |x: u32, y: u32| {
            let [pr, pg, pb, _] = self.pixels.get_pixel(x, y).0.map(i32::from);
            (pr - r).abs() + (pg - g).abs() + (pb - b).abs() <= WINDOW_SPREAD
        };
        let mut mask = Mask::new(width, height, |_, _| false);
        let mut open = vec![start];
        while let Some((x, y)) = open.pop() {
            if mask.at(x, y) || !is_near(x, y) {
                continue;
            }
            mask.set(x, y);
            let beside = [
                (x.wrapping_sub(1), y),
                (x + 1, y),
                (x, y.wrapping_sub(1)),
                (x, y + 1),
            ];
            open.extend(
                beside
                    .into_iter()
                    .filter(|(x, y)| *x < width && *y < height),
            );
        }
        mask
    }
}

fn is_in_rounded_box(x: u32, y: u32, size: [u32; 2], [tl, tr, br, bl]: [f64; 4]) -> bool {
    let (x, y) = (f64::from(x) + 0.5, f64::from(y) + 0.5);
    let (width, height) = (f64::from(size[0]), f64::from(size[1]));
    let corners = [
        (tl, x, y),
        (tr, width - x, y),
        (br, width - x, height - y),
        (bl, x, height - y),
    ];
    corners.iter().all(|&(radius, dx, dy)| {
        dx >= radius || dy >= radius || (radius - dx).hypot(radius - dy) <= radius
    })
}

struct Mask {
    width: u32,
    height: u32,
    cells: Vec<bool>,
}

impl Mask {
    fn new(width: u32, height: u32, is_set: impl Fn(u32, u32) -> bool) -> Self {
        let cells = (0..height)
            .flat_map(|y| (0..width).map(move |x| (x, y)))
            .map(|(x, y)| is_set(x, y))
            .collect();
        Self {
            width,
            height,
            cells,
        }
    }

    fn at(&self, x: u32, y: u32) -> bool {
        self.cells[(y * self.width + x) as usize]
    }

    fn set(&mut self, x: u32, y: u32) {
        self.cells[(y * self.width + x) as usize] = true;
    }

    /// Insets and radius in design units, `None` when the mask is no rounded box.
    fn measure(&self, scale: f64) -> Option<Measured> {
        let is_column_set = |x: &u32| (0..self.height).any(|y| self.at(*x, y));
        let is_row_set = |y: &u32| (0..self.width).any(|x| self.at(x, *y));
        let (left, right) = (
            (0..self.width).find(is_column_set)?,
            (0..self.width).rfind(is_column_set)? + 1,
        );
        let (top, bottom) = (
            (0..self.height).find(is_row_set)?,
            (0..self.height).rfind(is_row_set)? + 1,
        );
        if f64::from((right - left).min(bottom - top)) < MIN_SIDE * scale {
            return None;
        }
        let size = [right - left, bottom - top];
        let corners: [Box<dyn Fn(u32, u32) -> bool>; 4] = [
            Box::new(|x, y| self.at(left + x, top + y)),
            Box::new(|x, y| self.at(right - 1 - x, top + y)),
            Box::new(|x, y| self.at(right - 1 - x, bottom - 1 - y)),
            Box::new(|x, y| self.at(left + x, bottom - 1 - y)),
        ];
        let mut radii = [0.0; 4];
        for (radius, corner) in radii.iter_mut().zip(&corners) {
            *radius = corner_radius(corner, size, scale)?;
        }
        let largest = radii.into_iter().fold(0.0, f64::max);
        let smallest = radii.into_iter().fold(f64::INFINITY, f64::min);
        if largest - smallest > (RADIUS_SPREAD * scale).max(RADIUS_SPREAD_PART * largest) {
            return None;
        }
        let insets = [left, top, self.width - right, self.height - bottom]
            .map(|inset| f64::from(inset) / scale);
        Some(Measured {
            insets,
            radii: [radii.iter().sum::<f64>() / 4.0 / scale; 4],
        })
    }
}

/// Radius in pixels of the arc in a corner of a mask, `None` when it is no arc. `is_set` counts from the corner.
fn corner_radius(
    is_set: impl Fn(u32, u32) -> bool,
    [width, height]: [u32; 2],
    scale: f64,
) -> Option<f64> {
    let half = width / 2;
    let leads: Vec<f64> = (0..height / 2)
        .map(|y| f64::from((0..half).find(|x| is_set(*x, y)).unwrap_or(half)))
        .collect();
    let radius = (leads.iter().sum::<f64>() / ARC_GAP).sqrt();
    let arc_lead = |row: usize| {
        let y = row as f64 + 0.5;
        if y >= radius {
            0.0
        } else {
            radius - (radius * radius - (radius - y).powi(2)).max(0.0).sqrt()
        }
    };
    let rows = 1..(radius as usize).max(2).min(leads.len());
    let count = rows.len().max(1) as f64;
    let miss = rows
        .map(|row| (leads[row] - arc_lead(row)).abs())
        .sum::<f64>()
        / count;
    (miss <= ARC_MISS * scale).then_some(radius)
}
