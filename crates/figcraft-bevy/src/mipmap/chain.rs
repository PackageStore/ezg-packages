//! The smaller copies of a picture, each half as large as the one before. As FigCraft shrinks its
//! pictures: it averages the values of the file as they are, not as light, and weighs them by alpha.

use std::iter::successors;

use bevy::math::{UVec2, Vec4};

const TEXEL: usize = 4;

/// Premultiplied values of 0 to 255, row by row.
struct Level {
    size: UVec2,
    texels: Vec<Vec4>,
}

/// Bytes of a level of `size`.
pub(super) fn bytes(size: UVec2) -> usize {
    size.element_product() as usize * TEXEL
}

/// How many levels there are down to 1 × 1, `size` itself included.
pub(super) fn count(size: UVec2) -> u32 {
    size.max_element().ilog2() + 1
}

/// Adds the levels below the one of `size` that `data` holds, the largest first.
pub(super) fn extend(data: &mut Vec<u8>, size: UVec2) {
    let first = halved(size, |x, y| texel(data, index(size, x, y)));
    let next = |above: &Level| {
        let texel = |x, y| above.texels[index(above.size, x, y)];
        (above.size != UVec2::ONE).then(|| halved(above.size, texel))
    };
    for level in successors(Some(first), next) {
        level.write(data);
    }
}

fn index(size: UVec2, x: u32, y: u32) -> usize {
    (y * size.x + x) as usize
}

fn texel(data: &[u8], at: usize) -> Vec4 {
    let [r, g, b, a] = [0, 1, 2, 3].map(|channel| f32::from(data[at * TEXEL + channel]));
    let share = a / 255.0;
    Vec4::new(r * share, g * share, b * share, a)
}

fn halved(from: UVec2, texel: impl Fn(u32, u32) -> Vec4) -> Level {
    let size = (from / 2).max(UVec2::ONE);
    let columns = spans(from.x, size.x);
    let mean = |row: &[(u32, f32)], column: &[(u32, f32)]| -> Vec4 {
        let line = |y| -> Vec4 { column.iter().map(|&(x, share)| texel(x, y) * share).sum() };
        row.iter().map(|&(y, share)| line(y) * share).sum()
    };
    let mut texels = Vec::with_capacity(size.element_product() as usize);
    for row in spans(from.y, size.y) {
        texels.extend(columns.iter().map(|column| mean(&row, column)));
    }
    Level { size, texels }
}

/// The texels that each one of the smaller level covers, and how much of it each fills. Three where
/// `from` is odd, so that the last one counts too.
fn spans(from: u32, to: u32) -> Vec<Vec<(u32, f32)>> {
    // In steps of which a texel of `from` is `to` wide, and one of `to` is `from` wide.
    let span = |i: u32| {
        let (start, end) = (i * from, (i + 1) * from);
        let share = |x: u32| end.min((x + 1) * to) - start.max(x * to);
        let covered = start / to..end.div_ceil(to);
        covered
            .map(|x| (x, share(x) as f32 / from as f32))
            .collect()
    };
    (0..to).map(span).collect()
}

impl Level {
    fn write(&self, data: &mut Vec<u8>) {
        for (at, texel) in self.texels.iter().enumerate() {
            let paint = if texel.w > 0.0 {
                *texel
            } else {
                self.around(at)
            };
            let color = paint * (255.0 / paint.w.max(1.0e-6));
            let bytes = color.with_w(texel.w).round().to_array();
            data.extend(bytes.map(|value| value as u8));
        }
    }

    /// What the texels next to a transparent one hold. The sampler mixes the colours of neighbours
    /// whatever their alpha, so black there would be a dark edge.
    fn around(&self, at: usize) -> Vec4 {
        let at = UVec2::new(at as u32 % self.size.x, at as u32 / self.size.x);
        let end = (at + 2).min(self.size);
        let from = at.saturating_sub(UVec2::ONE);
        let rows = from.y..end.y;
        rows.flat_map(|y| (from.x..end.x).map(move |x| (x, y)))
            .map(|(x, y)| self.texels[index(self.size, x, y)])
            .sum()
    }
}
#[test]
#[ignore]
fn tmp_time() {
    for (w, h) in [
        (236, 296),
        (255, 231),
        (512, 512),
        (1080, 2400),
        (1241, 2447),
    ] {
        let base = vec![130u8; w * h * 4];
        let t = std::time::Instant::now();
        let n = 5;
        for _ in 0..n {
            let mut d = base.clone();
            extend(&mut d, UVec2::new(w as u32, h as u32));
            std::hint::black_box(d.len());
        }
        eprintln!(
            "{w}x{h} {:.2} ms",
            t.elapsed().as_secs_f64() * 1e3 / n as f64
        );
    }
}
