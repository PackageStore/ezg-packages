//! Plates in a box that is smaller than their picture. Bevy shrinks the corners of such a picture, also when they would
//! fit, so its middle is squeezed here until the picture is no larger than the box.

use image::{Rgba, RgbaImage};

use super::{Plate, PlatePicture};

/// A box that misses a whole pixel by less than this has it: the rest is noise of the numbers.
const NOISE: f64 = 0.01;

/// Pixels of a side with the part of each that counts.
type Span = Vec<(u32, f64)>;

impl Plate {
    /// The plate in a box of `size` design units. Corners that do not fit in it get smaller, all by the same factor.
    pub fn fitted(self, size: [f64; 2]) -> Self {
        let [left, top, right, bottom] = self.border;
        let corners = [left + right, top + bottom];
        let largest = |axis: usize| size[axis] / f64::from(corners[axis]);
        let corner_scale = self.corner_scale.min(largest(0)).min(largest(1));
        if corner_scale <= 0.0 {
            return self;
        }
        let side = |axis: usize| {
            let room = (size[axis] / corner_scale + NOISE).floor() as u32;
            room.clamp(corners[axis], self.size[axis])
        };
        let squeezed = [side(0), side(1)];
        if squeezed == self.size {
            return self;
        }
        // The slicer of Bevy divides zero by zero in a middle without pixels: the last corners lend it one.
        let lent = |axis: usize| u32::from(squeezed[axis] == corners[axis]);
        Self {
            size: squeezed,
            border: [left, top, right - lent(0), bottom - lent(1)],
            corner_scale,
            picture: PlatePicture::Squeezed(Box::new(self)),
        }
    }
}

/// Only what lies between the borders gets smaller. The corners stay as they are, pixel for pixel.
pub(super) fn squeeze(pixels: &RgbaImage, border: [u32; 4], size: [u32; 2]) -> RgbaImage {
    let [left, top, right, bottom] = border;
    let columns = spans(pixels.width(), [left, right], size[0]);
    let rows = spans(pixels.height(), [top, bottom], size[1]);
    RgbaImage::from_fn(size[0], size[1], |x, y| {
        average(pixels, &columns[x as usize], &rows[y as usize])
    })
}

/// What each pixel of a side of `squeezed` pixels shows of the `whole` side.
fn spans(whole: u32, [first, last]: [u32; 2], squeezed: u32) -> Vec<Span> {
    let step = f64::from(whole - first - last) / f64::from((squeezed - first - last).max(1));
    let middle = |at: u32| {
        let start = f64::from(first) + f64::from(at - first) * step;
        span(start, start + step)
    };
    (0..squeezed)
        .map(|at| match at {
            at if at < first => vec![(at, 1.0)],
            at if at >= squeezed - last => vec![(whole - squeezed + at, 1.0)],
            at => middle(at),
        })
        .collect()
}

fn span(start: f64, end: f64) -> Span {
    (start.floor() as u32..end.ceil() as u32)
        .map(|at| {
            let part = end.min(f64::from(at) + 1.0) - start.max(f64::from(at));
            (at, part)
        })
        .filter(|(_, part)| *part > NOISE)
        .collect()
}

/// Clear pixels give no colour to those that show.
fn average(pixels: &RgbaImage, columns: &Span, rows: &Span) -> Rgba<u8> {
    let parts = rows.iter().flat_map(|(y, high)| {
        let row = columns.iter();
        row.map(move |(x, wide)| (pixels.get_pixel(*x, *y).0.map(f64::from), wide * high))
    });
    let (mut plain, mut shown, mut area) = ([0.0; 3], [0.0; 3], 0.0);
    let mut alpha = 0.0;
    for ([red, green, blue, opacity], part) in parts {
        area += part;
        alpha += part * opacity;
        for (channel, value) in [red, green, blue].into_iter().enumerate() {
            plain[channel] += part * value;
            shown[channel] += part * opacity * value;
        }
    }
    let [red, green, blue] = if alpha > 0.0 {
        shown.map(|sum| sum / alpha)
    } else {
        plain.map(|sum| sum / area)
    };
    Rgba([red, green, blue, alpha / area].map(|value| value.round() as u8))
}
